"""Conflict detector: a headline signal says the job is open to anyone remote, while the posting's
own fields or text restrict where it can be done from (or ask for office days)."""
from __future__ import annotations


def detect(p: dict, final: dict) -> dict:
    claims = final.get("claims") or {}
    from .rules import split_locations
    primary_parts = split_locations([p.get("ats_location") or ""])
    from .rules import parse_location
    def placeless(parts):
        return all(not (parse_location(x)["countries"] or parse_location(x)["regions"]) for x in parts)
    if p["source"] == "hn":
        primary_parts = split_locations(p.get("ats_locations") or [])  # the whole HN header is the headline
    primary_placeless = placeless(primary_parts) if (p["source"] == "hn" or len(primary_parts) <= 1) else False
    open_claims = []
    for src, msg in claims.get("open", []):
        if src == "title" and not primary_placeless:
            continue  # the location field next to the title already names the place
        # a bare "Remote" in a secondary location next to "Remote - US" is not what the listing shows;
        # it counts only when it is the whole primary location field
        if src == "ats_location" and p["source"] == "hn" and not primary_placeless:
            continue
        if src == "ats_location" and p["source"] != "hn" and not (len(primary_parts) == 1 and f"'{primary_parts[0]}'" in msg):
            continue
        open_claims.append((src, msg))
    restricted = final["scope"] == "restricted" and bool(final["countries"] or final["regions"])
    kinds = []
    if open_claims and final["work_mode"] == "remote" and restricted:
        kinds.append("says_open_but_region_locked")
    says_remote = "remote" in claims.get("ats_modes", []) or any(s in ("ats_location", "title") for s, _ in open_claims)
    if p["source"] == "hn" and "remote" in (p.get("ats_location") or "").lower():
        says_remote = True
    if says_remote and final["work_mode"] in ("hybrid", "onsite"):
        kinds.append("says_remote_but_office")
    where = sorted(final["countries"]) + sorted(final["regions"])
    return {"conflict": bool(kinds), "kinds": kinds, "open_claims": [m for _, m in open_claims],
            "actually": ", ".join(where) if where else None}
