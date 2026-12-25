"""Public, unauthenticated job-board APIs: Greenhouse boards-api, Lever postings API and Ashby
posting-api. Each normalizer maps one ATS job into the same posting dict."""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone

from ..http import PoliteClient
from .hn import redact

BOARD_URL = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{t}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{t}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{t}?includeCompensation=true",
}


def strip_html(s: str) -> str:
    s = html.unescape(s or "")  # greenhouse content is entity-escaped HTML
    s = re.sub(r"</(p|div|li|h\d|ul|ol|br)\s*>|<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"<li[^>]*>", "- ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\xa0]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n", s).strip()


def fetch_board(client: PoliteClient, ats: str, token: str, use_cache: bool = True):
    status, data = client.get_json(BOARD_URL[ats].format(t=token), use_cache=use_cache)
    if data is None:
        return status, []
    if ats == "lever":
        return status, data if isinstance(data, list) else []
    return status, data.get("jobs", [])


def _wt(s: str | None) -> str | None:
    s = (s or "").lower().replace("-", "").replace("_", "")
    if s in ("remote",):
        return "remote"
    if s in ("hybrid",):
        return "hybrid"
    if s in ("onsite", "inoffice", "office"):
        return "onsite"
    return None


def norm_greenhouse(j: dict, token: str) -> dict:
    loc = (j.get("location") or {}).get("name") or ""
    offices = [o.get("name") for o in j.get("offices") or [] if o.get("name")]
    meta = {m.get("name"): m.get("value") for m in j.get("metadata") or [] if m.get("name")}
    wt = None
    for k, v in meta.items():
        if re.search(r"remote|workplace|location type|work type", k or "", re.I) and isinstance(v, str):
            wt = _wt(v) or ("remote" if re.search(r"remote", v, re.I) else wt)
    return {
        "id": f"greenhouse:{token}:{j['id']}",
        "source": "greenhouse",
        "board": token,
        "company": j.get("company_name") or token,
        "title": j.get("title") or "",
        "url": j.get("absolute_url"),
        "ats_location": loc,
        "ats_locations": [loc] + [o for o in offices if o != loc],
        "workplace_type": wt,
        "ats_country": None,
        "description": redact(strip_html(j.get("content") or "")),
        "posted_at": j.get("first_published"),
        "updated_at": j.get("updated_at"),
        "valid_through": j.get("application_deadline"),
        "jsonld": None,
        "salary": None,
    }


def norm_lever(j: dict, token: str) -> dict:
    cat = j.get("categories") or {}
    locs = cat.get("allLocations") or ([cat["location"]] if cat.get("location") else [])
    lists = "\n".join(f"{l.get('text', '')}\n{strip_html(l.get('content', ''))}" for l in j.get("lists") or [])
    desc = "\n".join(x for x in [j.get("descriptionPlain") or strip_html(j.get("description", "")),
                                 lists, j.get("additionalPlain") or ""] if x)
    created = j.get("createdAt")
    posted = datetime.fromtimestamp(created / 1000, tz=timezone.utc).isoformat() if created else None
    sr = j.get("salaryRange") or {}
    return {
        "id": f"lever:{token}:{j['id']}",
        "source": "lever",
        "board": token,
        "company": token,
        "title": j.get("text") or "",
        "url": j.get("hostedUrl"),
        "ats_location": cat.get("location") or "",
        "ats_locations": locs,
        "workplace_type": _wt(j.get("workplaceType")),
        "ats_country": j.get("country"),
        "description": redact(desc),
        "posted_at": posted,
        "updated_at": posted,
        "valid_through": None,
        "jsonld": None,
        "salary": f"{sr.get('currency', '')} {sr.get('min')}-{sr.get('max')} {sr.get('interval', '')}".strip() if sr else None,
    }


def norm_ashby(j: dict, token: str) -> dict:
    sec = j.get("secondaryLocations") or []
    locs = [j.get("location") or ""] + [s.get("location") for s in sec if s.get("location")]
    addr = ((j.get("address") or {}).get("postalAddress") or {})
    comp = (j.get("compensation") or {}).get("compensationTierSummary")
    wt = _wt(j.get("workplaceType")) or ("remote" if j.get("isRemote") else None)
    return {
        "id": f"ashby:{token}:{j['id']}",
        "source": "ashby",
        "board": token,
        "company": token,
        "title": j.get("title") or "",
        "url": j.get("jobUrl"),
        "ats_location": j.get("location") or "",
        "ats_locations": locs,
        "workplace_type": wt,
        "ats_country": addr.get("addressCountry"),
        "description": redact(j.get("descriptionPlain") or strip_html(j.get("descriptionHtml", ""))),
        "posted_at": j.get("publishedAt"),
        "updated_at": j.get("publishedAt"),
        "valid_through": None,
        "jsonld": None,
        "salary": comp,
        "is_listed": j.get("isListed", True),
    }


NORMALIZE = {"greenhouse": norm_greenhouse, "lever": norm_lever, "ashby": norm_ashby}
