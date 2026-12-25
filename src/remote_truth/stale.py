"""Stale and closed postings: gone from the ATS on a later crawl, a passed validThrough or
application deadline, an old posting date, or an HN post edited to say it is closed."""
from __future__ import annotations

import re
from datetime import datetime, timezone

OLD_DAYS = 60
HN_CLOSED = re.compile(r"\b(?:closed|filled|no longer hiring|position (?:has been )?filled|not hiring anymore)\b", re.I)


def _dt(s):
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        try:
            d = datetime.strptime(str(s)[:10], "%Y-%m-%d")
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def static_flags(p: dict, now: datetime) -> list[str]:
    flags = []
    vt = _dt(p.get("valid_through") or (p.get("jsonld") or {}).get("validThrough"))
    if vt and vt < now:
        flags.append("valid_through_passed")
    posted = _dt(p.get("posted_at") or (p.get("jsonld") or {}).get("datePosted"))
    if posted and (now - posted).days > OLD_DAYS:
        flags.append(f"posted_over_{OLD_DAYS}_days_ago")
    if p["source"] == "hn" and HN_CLOSED.search((p.get("description") or "")[:200]):
        flags.append("hn_post_says_closed")
    return flags


def age_days(p: dict, now: datetime) -> int | None:
    posted = _dt(p.get("posted_at") or (p.get("jsonld") or {}).get("datePosted"))
    return (now - posted).days if posted else None
