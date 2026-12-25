"""A Matcha-style digest email for one persona, written to a file (never sent).

Persona: Maria, a backend / full-stack engineer in Spain who wants remote roles she can actually
take, with US-only "remote" roles filtered out. Ranking is a plain keyword score over the title
plus small boosts; the "why it fits" line is built from the extracted fields, so every claim in it
traces back to a sentence or ATS field of the posting."""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import geo

REGION_NAMES = {"EUROPE": "Europe", "EMEA": "EMEA"}

PERSONA = {
    "name": "Maria",
    "country": "ES",
    "regions_ok": {"EUROPE", "EMEA"},
    "tz_ok": {"EMEA"},
    "title_terms": {"backend": 3, "back-end": 3, "full stack": 3, "full-stack": 3, "fullstack": 3,
                    "software engineer": 3, "platform": 2, "product engineer": 2, "python": 2,
                    "typescript": 2, "node": 1, "infrastructure": 1, "ai engineer": 2, "data engineer": 1},
    "title_block": re.compile(r"manager|director|head of|vp|account executive|sales|recruit|marketing|"
                              r"designer|counsel|legal|intern|principal|staff\+|lead\b", re.I),
}


def eligible(r: dict, persona=PERSONA) -> tuple[bool, str]:
    if r["work_mode"] != "remote":
        if persona["country"] in r["countries"]:
            return True, f"{r['work_mode']} in {geo.country_name(persona['country'])}"
        return False, "not remote"
    if r["stale_flags"] or r.get("closed"):
        return False, "stale or closed"
    if r["scope"] == "worldwide":
        return True, "open worldwide"
    if persona["country"] in r["countries"]:
        return True, f"lists {geo.country_name(persona['country'])}"
    reg = set(r["regions"]) & persona["regions_ok"]
    if reg:
        return True, "open to " + " / ".join(REGION_NAMES.get(x, x) for x in sorted(reg))
    return False, "region-locked elsewhere" if r["scope"] == "restricted" else "no place stated"


def score(r: dict, persona=PERSONA) -> float:
    t = r["title"].lower()
    if persona["title_block"].search(t):
        return 0
    s = sum(w for term, w in persona["title_terms"].items() if term in t)
    if s == 0:
        return 0
    if r["tz_bands"] and not set(r["tz_bands"]) & persona["tz_ok"]:
        s -= 2  # asks for hours in a zone far from Spain
    if r["scope"] == "worldwide" or persona["country"] in r["countries"]:
        s += 1
    return s


def why(r: dict, reason: str) -> str:
    bits = [reason[0].upper() + reason[1:]]
    if r["tz_bands"]:
        from .extract import TZ_WORDS
        hours = next((x for x in r["evidence"] if TZ_WORDS.search(x) and re.search(r"\d|UTC|GMT|CET|time ?zone", x)), None)
        bits.append(f'hours: "{hours[:110].rstrip()}"' if hours else "asks for hours in " + " + ".join(r["tz_bands"]))
    if r["contractor_or_eor"]:
        bits.append("contract or EOR mentioned")
    if r["visa"] == "no_sponsorship":
        bits.append("needs existing right to work")
    return "; ".join(bits) + "."


def build(extracted: Path, out: Path, n: int = 5, persona=PERSONA) -> dict:
    rows = [json.loads(l) for l in extracted.read_text().splitlines()]
    rows = [r for r in rows if not r.get("duplicate_of")]
    rech = extracted.parent / "recheck.json"
    if rech.exists():  # drop what the recheck found closed
        rc = json.loads(rech.read_text())
        closed = {g["id"] for g in rc["gone"] if g["closed"]} | {h["id"] for h in rc["hn_closed"]}
        for r in rows:
            r["closed"] = r["id"] in closed
    cands, dropped_us_only = [], 0
    for r in rows:
        ok, reason = eligible(r, persona)
        if not ok:
            if r["work_mode"] == "remote" and r["countries"] == ["US"] and score(r, persona) > 0:
                dropped_us_only += 1
            continue
        s = score(r, persona)
        if s > 0:
            cands.append((s, r, reason))
    cands.sort(key=lambda x: (-x[0], x[1].get("age_days") or 999))
    picked, seen_co = [], set()
    for s, r, reason in cands:
        if r["company"].lower() in seen_co:
            continue
        seen_co.add(r["company"].lower())
        picked.append((r, reason))
        if len(picked) >= n:
            break
    lines = [f"Subject: {len(picked)} remote roles you can take from Spain",
             "To: maria@example.com", "", f"Hi {persona['name']},", "",
             f"I checked {len(rows):,} remote-ish postings today. {dropped_us_only} engineering roles said \"remote\" "
             f"but only hire in the US, so they're not here. These {len(picked)} you can actually take from Spain:", ""]
    for i, (r, reason) in enumerate(picked, 1):
        lines += [f"{i}. {r['title'].strip()} at {r['company']}",
                  f"   {why(r, reason)}",
                  f"   {r['url']}", ""]
    lines += ["Each line comes from the posting's own location fields and text. Reply \"more like 2\" "
              "and I'll tune the next one.", "", "(Sample digest built by remote-truth. Not sent to anyone.)"]
    out.write_text("\n".join(lines) + "\n")
    return {"candidates": len(cands), "picked": [r["id"] for r, _ in picked], "dropped_us_only": dropped_us_only}
