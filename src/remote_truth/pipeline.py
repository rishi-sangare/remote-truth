"""Full-corpus run: extract every posting, detect conflicts, flag stale ones, dedupe, and write
extracted.jsonl plus a summary used by the report and the digest."""
from __future__ import annotations

import json
import re
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .conflicts import detect
from .extract import Extractor
from .sources import hn
from .stale import age_days, static_flags


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def dedupe(postings: list[dict]) -> dict[str, str]:
    """Map posting id -> canonical id. Same company + same title on the same board is one job
    posted in several locations (n8n and others say so in the text); an HN post that links an ATS
    board we crawled points at that board."""
    canon: dict[str, str] = {}
    seen: dict[tuple, str] = {}
    for p in postings:
        if p["source"] == "hn":
            continue
        key = (p["source"], p["board"], norm(p["title"]))
        canon[p["id"]] = seen.setdefault(key, p["id"])
    return canon


def run(snapshot: Path, extractor: Extractor, now: datetime | None = None, log=print) -> dict:
    now = now or datetime.now(timezone.utc)
    postings = [json.loads(l) for l in (snapshot / "postings.jsonl").read_text().splitlines()]
    canon = dedupe(postings)
    boards = {(p["source"], p["board"].lower()) for p in postings if p["source"] != "hn"}
    t0 = time.time()
    extractor.warm(postings, log=log)
    out = []
    for i, p in enumerate(postings):
        e = extractor.run(p)
        c = detect(p, e)
        hn_links = [f"{k}:{t}" for k, t in hn.ats_links(p["description"]) if (k, t.lower()) in boards] \
            if p["source"] == "hn" else []
        rec = {"id": p["id"], "source": p["source"], "board": p["board"], "company": p["company"],
               "title": p["title"], "url": p["url"], "ats_location": p["ats_location"],
               "ats_locations": p["ats_locations"], "workplace_type": p["workplace_type"],
               "posted_at": p.get("posted_at"), "age_days": age_days(p, now),
               "work_mode": e["work_mode"], "scope": e["scope"], "countries": e["countries"],
               "regions": e["regions"], "tz_bands": e["tz_bands"], "visa": e["visa"],
               "contractor_or_eor": e["contractor_or_eor"], "method": e["method"],
               "conflict": c["conflict"], "conflict_kinds": c["kinds"], "open_claims": c["open_claims"],
               "evidence": e["evidence"], "stale_flags": static_flags(p, now),
               "duplicate_of": canon.get(p["id"]) if canon.get(p["id"], p["id"]) != p["id"] else None,
               "hn_links_crawled_board": hn_links}
        out.append(rec)
        if (i + 1) % 100 == 0:
            s = extractor.stats
            log(f"{i + 1}/{len(postings)} llm called={s['llm_called']} cached={s['llm_cached']} "
                f"failed={s['llm_failed']} {time.time() - t0:.0f}s")
    with (snapshot / "extracted.jsonl").open("w") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    s = extractor.stats
    remote = [r for r in out if r["work_mode"] == "remote"]
    summary = {
        "run_at": now.isoformat(timespec="seconds"),
        "postings": len(out),
        "unique_postings": sum(1 for r in out if not r["duplicate_of"]),
        "duplicates": sum(1 for r in out if r["duplicate_of"]),
        "hn_posts_linking_crawled_board": sum(1 for r in out if r["hn_links_crawled_board"]),
        "work_mode": dict(Counter(r["work_mode"] for r in out)),
        "scope_of_remote": dict(Counter(r["scope"] for r in remote)),
        "remote_us_only": sum(1 for r in remote if r["countries"] == ["US"] and not r["regions"]),
        "conflicts": sum(r["conflict"] for r in out),
        "conflict_kinds": dict(Counter(k for r in out for k in r["conflict_kinds"])),
        "stale_flags": dict(Counter(f for r in out for f in r["stale_flags"])),
        "visa": dict(Counter(r["visa"] for r in out)),
        "contractor_or_eor": sum(r["contractor_or_eor"] for r in out),
        "tz_required": sum(bool(r["tz_bands"]) for r in out),
        "extractor": s,
        "seconds": round(time.time() - t0, 1),
    }
    n = max(1, s["postings"])
    a = max(1, s["answered"])
    summary["per_1k_postings"] = {
        # from every LLM answer this run used (cached or fresh), scaled to 1,000 postings
        "llm_calls": round(1000 * s["llm_needed"] / n, 1),
        "prompt_tokens": round(1000 * s["answer_prompt_tokens"] / a * s["llm_needed"] / n),
        "completion_tokens": round(1000 * s["answer_completion_tokens"] / a * s["llm_needed"] / n),
        "model_seconds_one_at_a_time": round(s["answer_ms"] / 1000 / a * 1000 * s["llm_needed"] / n),
        "usd": 0.0,  # local model, no API
    }
    (snapshot / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary
