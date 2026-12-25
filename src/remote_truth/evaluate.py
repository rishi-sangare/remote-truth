"""Score extractor output against the hand labels: per-class precision/recall for the categorical
fields, micro precision/recall for the set fields, and P/R for the two booleans."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from .conflicts import detect
from .extract import Extractor

CATEGORICAL = {"work_mode": ["remote", "hybrid", "onsite"],
               "scope": ["worldwide", "restricted", "unspecified"],
               "visa": ["no_sponsorship", "sponsors", "unspecified"]}
SETS = ["countries", "regions", "tz_bands"]
BOOLS = ["contractor_or_eor", "conflict"]


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f = 2 * p * r / (p + r) if p and r else (0.0 if p is not None and r is not None else None)
    return {"precision": p, "recall": r, "f1": f, "tp": tp, "fp": fp, "fn": fn}


def headline_open(p: dict) -> bool:
    """The first thing a job seeker reads (primary ATS location, or the HN header) says remote or
    anywhere and names no place."""
    from .rules import parse_location, split_locations
    parts = split_locations(p.get("ats_locations") or [])
    first = parts if p["source"] == "hn" else parts[:1]
    locs = [parse_location(x) for x in first]
    return bool(locs) and any(l["mode"] == "remote" for l in locs) and not any(l["countries"] or l["regions"] for l in locs)


def predict(postings: list[dict], extractor: Extractor) -> dict[str, dict]:
    preds = {}
    for p in postings:
        out = extractor.run(p)
        c = detect(p, out)
        preds[p["id"]] = {**{k: out[k] for k in ("work_mode", "scope", "countries", "regions", "tz_bands",
                                                 "visa", "contractor_or_eor", "method", "evidence")},
                          "conflict": c["conflict"], "conflict_kinds": c["kinds"], "open_claims": c["open_claims"],
                          "headline_open": headline_open(p)}
    return preds


def split_of(posting_id: str) -> str:
    """Fixed dev/test halves. Prompt and rule changes after v1 were chosen from dev misses only;
    test is the half that says how well that generalizes."""
    import hashlib
    return "dev" if int(hashlib.sha1(f"{posting_id}|split".encode()).hexdigest(), 16) % 2 == 0 else "test"


def score(labels: list[dict], preds: dict[str, dict]) -> dict:
    res: dict = {"n": len(labels)}
    for f, classes in CATEGORICAL.items():
        correct = sum(preds[l["id"]][f] == l[f] for l in labels)
        per = {}
        for c in classes:
            tp = sum(preds[l["id"]][f] == c and l[f] == c for l in labels)
            fp = sum(preds[l["id"]][f] == c and l[f] != c for l in labels)
            fn = sum(preds[l["id"]][f] != c and l[f] == c for l in labels)
            per[c] = {**_prf(tp, fp, fn), "support": sum(l[f] == c for l in labels)}
        res[f] = {"accuracy": correct / len(labels), "per_class": per,
                  "confusion": dict(Counter(f"{l[f]}->{preds[l['id']][f]}" for l in labels if preds[l["id"]][f] != l[f]))}
    for f in SETS:
        tp = fp = fn = exact = 0
        for l in labels:
            g, p = set(l[f]), set(preds[l["id"]][f])
            tp += len(g & p)
            fp += len(p - g)
            fn += len(g - p)
            exact += g == p
        res[f] = {**_prf(tp, fp, fn), "exact_match": exact / len(labels)}
    for f in BOOLS:
        tp = sum(preds[l["id"]][f] and l[f] for l in labels)
        fp = sum(preds[l["id"]][f] and not l[f] for l in labels)
        fn = sum(not preds[l["id"]][f] and l[f] for l in labels)
        res[f] = {**_prf(tp, fp, fn), "support": sum(l[f] for l in labels)}
    # the headline Matcha number: "remote" roles correctly reclassified as region-locked
    res["reclassified_region_locked"] = sum(
        1 for l in labels if l["conflict"] and "says_open_but_region_locked" in preds[l["id"]]["conflict_kinds"])
    # Postings whose headline (ATS location or title) says plain "Remote"/"anywhere" with no place,
    # labeled region-locked: how many come out restricted to exactly the labeled places.
    open_locked = [l for l in labels if preds[l["id"]].get("headline_open") and l["scope"] == "restricted"
                   and l["work_mode"] == "remote"]
    res["reclassified"] = {
        "headline_open_but_locked": len(open_locked),
        "correct_places": sum(1 for l in open_locked if preds[l["id"]]["scope"] == "restricted"
                              and set(preds[l["id"]]["countries"]) == set(l["countries"])
                              and set(preds[l["id"]]["regions"]) == set(l["regions"])),
        "flagged_restricted": sum(1 for l in open_locked if preds[l["id"]]["scope"] == "restricted"),
    }
    res["eligibility_exact"] = sum(
        1 for l in labels if preds[l["id"]]["scope"] == l["scope"] and set(preds[l["id"]]["countries"]) == set(l["countries"])
        and set(preds[l["id"]]["regions"]) == set(l["regions"])) / len(labels)
    return res


def misses(labels: list[dict], preds: dict[str, dict], postings: dict[str, dict]) -> list[dict]:
    out = []
    for l in labels:
        p = preds[l["id"]]
        diff = {}
        for f in list(CATEGORICAL) + BOOLS:
            if p[f] != l[f]:
                diff[f] = {"label": l[f], "pred": p[f]}
        for f in SETS:
            if set(p[f]) != set(l[f]):
                diff[f] = {"label": l[f], "pred": p[f]}
        if diff:
            post = postings[l["id"]]
            out.append({"id": l["id"], "title": post["title"], "ats_location": post["ats_locations"],
                        "url": post["url"], "method": p["method"], "diff": diff, "note": l.get("note", "")})
    return out


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
