"""HN "Who is hiring?" thread via the public Firebase API. Each top-level comment is one posting.

The first line of a post is usually `Company | Role | Location | ...`, so the location claim comes
from that header and the eligibility details from the rest of the text."""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone

from ..http import PoliteClient

API = "https://hacker-news.firebaseio.com/v0"
ATS_LINK = re.compile(
    r"https?://(?:boards\.greenhouse\.io|job-boards\.greenhouse\.io|boards-api\.greenhouse\.io/v1/boards)/([A-Za-z0-9_-]+)"
    r"|https?://jobs\.lever\.co/([A-Za-z0-9_.-]+)"
    r"|https?://jobs\.ashbyhq\.com/([A-Za-z0-9_.%-]+)", re.I)


def html_to_text(s: str) -> str:
    s = re.sub(r"<p>", "\n\n", s or "")
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r'<a href="([^"]+)"[^>]*>.*?</a>', r"\1", s)
    s = re.sub(r"<[^>]+>", "", s)
    return html.unescape(s).strip()


def latest_thread_id(client: PoliteClient) -> int:
    _, user = client.get_json(f"{API}/user/whoishiring.json", use_cache=False)
    for sid in user["submitted"][:6]:
        _, item = client.get_json(f"{API}/item/{sid}.json")
        if item and "who is hiring" in (item.get("title") or "").lower():
            return sid
    raise RuntimeError("no Who is hiring thread found")


def fetch_thread(client: PoliteClient, thread_id: int) -> tuple[dict, list[dict]]:
    _, story = client.get_json(f"{API}/item/{thread_id}.json", use_cache=False)
    posts = []
    for kid in story.get("kids", []):
        _, c = client.get_json(f"{API}/item/{kid}.json")
        if not c or c.get("deleted") or c.get("dead") or not c.get("text"):
            continue
        posts.append(c)
    return story, posts


def ats_links(text: str) -> list[tuple[str, str]]:
    out = []
    for gh, lever, ashby in ATS_LINK.findall(text or ""):
        if gh and gh.lower() not in ("embed", "jobs"):
            out.append(("greenhouse", gh))
        elif lever:
            out.append(("lever", lever))
        elif ashby:
            out.append(("ashby", ashby))
    return out


EMAIL_STRICT = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]*\w")


def redact(text: str) -> str:
    """HN posts often carry a person's contact email. The posts are public, but this repo does not
    need to republish them."""
    return EMAIL_STRICT.sub("[email]", text or "")


def normalize(c: dict, story: dict) -> dict:
    text = redact(html_to_text(c["text"]))
    header = text.split("\n", 1)[0]
    parts = [p.strip() for p in header.split("|")]
    company = parts[0][:80] if parts else ""
    posted = datetime.fromtimestamp(c["time"], tz=timezone.utc).isoformat()
    # the header field that mentions remote/onsite or a place, if any
    loc_fields = [p for p in parts[1:] if re.search(
        r"remote|onsite|on-site|hybrid|worldwide|anywhere|\b(us|usa|uk|eu)\b|[A-Z][a-z]+,", p, re.I)]
    title = next((p for p in parts[1:] if p not in loc_fields), "")[:120]
    return {
        "id": f"hn:{c['id']}",
        "source": "hn",
        "board": str(story["id"]),
        "company": company,
        "title": title,
        "url": f"https://news.ycombinator.com/item?id={c['id']}",
        "ats_location": " | ".join(loc_fields)[:300],
        "ats_locations": loc_fields,
        "workplace_type": None,
        "ats_country": None,
        "description": text,
        "posted_at": posted,
        "updated_at": posted,
        "valid_through": None,
        "jsonld": None,
        "salary": None,
        "thread_title": story.get("title"),
    }
