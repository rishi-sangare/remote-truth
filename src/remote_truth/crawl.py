"""Crawl the boards in data/boards.json plus the latest HN Who is hiring thread and build a corpus
of remote-ish postings. Writes a snapshot folder:

  postings.jsonl   one normalized posting per line (the corpus)
  board_index.json every job id seen on every board at crawl time (for "gone from the ATS" checks)
  stats.json       request counts, timings and corpus numbers
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .http import PoliteClient
from .sources import hn
from .sources.ats import NORMALIZE, fetch_board

REMOTE_HINT = re.compile(r"\bremote\b|anywhere|world ?wide|distributed|work from home", re.I)
JSONLD = re.compile(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', re.S | re.I)


def is_remote_ish(p: dict) -> bool:
    if p.get("workplace_type") == "remote":
        return True
    if any(REMOTE_HINT.search(l or "") for l in p.get("ats_locations") or []):
        return True
    return bool(re.search(r"\bremote\b|anywhere|world ?wide", p.get("title") or "", re.I))


def _rank(pid: str) -> str:
    return hashlib.sha1(pid.encode()).hexdigest()


def extract_jsonld(html_text: str) -> dict | None:
    for blob in JSONLD.findall(html_text or ""):
        try:
            d = json.loads(blob.strip())
        except json.JSONDecodeError:
            continue
        items = d if isinstance(d, list) else d.get("@graph", [d]) if isinstance(d, dict) else []
        for it in items:
            if isinstance(it, dict) and it.get("@type") == "JobPosting":
                it = dict(it)
                it.pop("description", None)  # same text the API already gave us
                return it
    return None


def crawl(out_dir: Path, boards_file: Path, raw_dir: Path, per_board_cap: int = 14,
          use_cache: bool = True, jsonld: bool = True, log=print) -> dict:
    t0 = time.time()
    boards = json.loads(boards_file.read_text())
    by_host: dict[str, list[dict]] = {}
    for b in boards:
        by_host.setdefault(b["ats"], []).append(b)

    def run_host(ats: str):
        client = PoliteClient(cache_dir=raw_dir, min_interval_s=1.0)
        found, index = [], {}
        for b in by_host[ats]:
            status, jobs = fetch_board(client, ats, b["token"], use_cache=use_cache)
            index[f"{ats}:{b['token']}"] = {"status": status, "ids": [str(j.get("id")) for j in jobs]}
            norm = []
            for j in jobs:
                p = NORMALIZE[ats](j, b["token"])
                if p.get("is_listed") is False:
                    continue
                if is_remote_ish(p):
                    norm.append(p)
            norm.sort(key=lambda p: _rank(p["id"]))
            found.extend(norm[:per_board_cap])
            log(f"{ats:10s} {b['token']:28s} jobs={len(jobs):4d} remote_ish={len(norm):4d} kept={min(len(norm), per_board_cap)}")
        return found, index, client.requests_made, client.cache_hits, client.fetch_times

    postings, index, reqs, hits, times = [], {}, 0, 0, []
    with ThreadPoolExecutor(len(by_host)) as ex:
        for found, idx, r, h, ts in ex.map(run_host, list(by_host)):
            postings.extend(found)
            index.update(idx)
            reqs += r
            hits += h
            times += [t for t in ts if t]

    # HN Who is hiring
    hc = PoliteClient(cache_dir=raw_dir, min_interval_s=0.25)
    tid = hn.latest_thread_id(hc)
    story, comments = hn.fetch_thread(hc, tid)
    hn_posts = [hn.normalize(c, story) for c in comments]
    hn_remote = [p for p in hn_posts if REMOTE_HINT.search(p["ats_location"] or "") or
                 REMOTE_HINT.search(p["description"][:600])]
    index[f"hn:{tid}"] = {"status": 200, "ids": [str(c["id"]) for c in comments]}
    postings.extend(hn_remote)
    reqs += hc.requests_made
    hits += hc.cache_hits
    log(f"hn         {tid} posts={len(hn_posts)} remote_ish={len(hn_remote)}")

    # JSON-LD from the hosted Lever job pages (Ashby and Greenhouse boards render client-side and
    # had no JobPosting JSON-LD when probed)
    n_jsonld = 0
    if jsonld:
        lc = PoliteClient(cache_dir=raw_dir, min_interval_s=1.0)
        for p in postings:
            if p["source"] == "lever" and p.get("url"):
                status, body = lc.get(p["url"], use_cache=use_cache)
                if status == 200:
                    p["jsonld"] = extract_jsonld(body)
                    n_jsonld += bool(p["jsonld"])
        reqs += lc.requests_made
        hits += lc.cache_hits

    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "postings.jsonl").open("w") as f:
        for p in postings:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    (out_dir / "board_index.json").write_text(json.dumps(index))
    by_src: dict[str, int] = {}
    for p in postings:
        by_src[p["source"]] = by_src.get(p["source"], 0) + 1
    stats = {
        "crawled_at": max(times) if times else time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "board_fetch_window": [min(times), max(times)] if times else None,
        "corpus_built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "boards_answering": sum(1 for k, v in index.items() if v["status"] == 200 and not k.startswith("hn:")),
        "jobs_seen_on_boards": sum(len(v["ids"]) for k, v in index.items() if not k.startswith("hn:")),
        "hn_thread": {"id": tid, "title": story.get("title"), "posts": len(hn_posts), "remote_ish": len(hn_remote)},
        "postings_in_corpus": len(postings),
        "by_source": by_src,
        "companies": len({(p["source"], p["board"]) for p in postings if p["source"] != "hn"}) + len(hn_remote),
        "jsonld_found": n_jsonld,
        "http_requests": reqs,
        "cache_hits": hits,
        "seconds": round(time.time() - t0, 1),
        "per_board_cap": per_board_cap,
    }
    (out_dir / "stats.json").write_text(json.dumps(stats, indent=2))
    return stats
