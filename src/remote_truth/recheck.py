"""Second look, some hours after the crawl: fetch every board again (no cache), list the snapshot
postings that are no longer on their board, then open each one's own URL to confirm it is closed
(404, or a redirect away from the job). HN posts are re-read for deletion or a "closed" edit."""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .http import PoliteClient
from .sources.ats import fetch_board
from .stale import HN_CLOSED

HN_API = "https://hacker-news.firebaseio.com/v0"


def recheck(snapshot: Path, log=print) -> dict:
    postings = [json.loads(l) for l in (snapshot / "postings.jsonl").read_text().splitlines()]
    index = json.loads((snapshot / "board_index.json").read_text())
    boards = sorted({(p["source"], p["board"]) for p in postings if p["source"] != "hn"})
    by_host: dict[str, list[str]] = {}
    for ats, tok in boards:
        by_host.setdefault(ats, []).append(tok)

    def run_host(ats):
        c = PoliteClient(min_interval_s=1.0)
        now_ids = {}
        for tok in by_host[ats]:
            status, jobs = fetch_board(c, ats, tok, use_cache=False)
            now_ids[f"{ats}:{tok}"] = {"status": status, "ids": {str(j.get("id")) for j in jobs}}
        return now_ids

    current = {}
    with ThreadPoolExecutor(len(by_host)) as ex:
        for part in ex.map(run_host, list(by_host)):
            current.update(part)
    gone = []
    for p in postings:
        if p["source"] == "hn":
            continue
        key = f"{p['source']}:{p['board']}"
        jid = p["id"].split(":", 2)[2]
        cur = current.get(key)
        if cur and cur["status"] == 200 and jid not in cur["ids"]:
            gone.append(p)
    log(f"{len(gone)} snapshot postings no longer on their board")
    # confirm each one on its own page
    vc = PoliteClient(min_interval_s=1.0)
    confirmed = []
    for p in gone:
        status, location = vc.head_status(p["url"])
        jid = p["id"].split(":", 2)[2]
        # Lever and Ashby answer 404 for a closed job; Greenhouse redirects to the board with ?error=true
        closed = status in (404, 410) or (300 <= status < 400 and ("error=true" in location or jid not in location))
        confirmed.append({"id": p["id"], "title": p["title"], "company": p["company"], "url": p["url"],
                          "page_status": status, "redirect": location, "closed": closed})
    # HN: deleted, dead, or edited to say closed
    hc = PoliteClient(min_interval_s=0.25)
    hn_closed = []
    for p in postings:
        if p["source"] != "hn":
            continue
        _, item = hc.get_json(f"{HN_API}/item/{p['id'].split(':')[1]}.json", use_cache=False)
        if not item or item.get("deleted") or item.get("dead"):
            hn_closed.append({"id": p["id"], "why": "deleted or dead"})
        elif HN_CLOSED.search((item.get("text") or "")[:200]):
            hn_closed.append({"id": p["id"], "why": "post says closed"})
    res = {"rechecked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "snapshot_crawled_at": json.loads((snapshot / "stats.json").read_text())["crawled_at"],
           "boards_rechecked": len(boards),
           "boards_answering": sum(1 for v in current.values() if v["status"] == 200),
           "ats_postings": sum(1 for p in postings if p["source"] != "hn"),
           "gone_from_board": len(gone),
           "confirmed_closed_on_page": sum(c["closed"] for c in confirmed),
           "gone": confirmed, "hn_closed": hn_closed}
    (snapshot / "recheck.json").write_text(json.dumps(res, indent=1))
    return res
