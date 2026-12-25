"""Probe candidate board tokens (seed list + boards linked from the HN thread) and keep the ones
that answer with at least one job. Writes data/boards.json. One thread per ATS host, 1 req/s each."""
import json, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from remote_truth.http import PoliteClient
from remote_truth.sources.ats import fetch_board

REMOTE = re.compile(r"remote|anywhere|worldwide|distributed", re.I)
cands = []
for line in Path("scripts/seed_candidates.txt").read_text().splitlines():
    if line.strip() and not line.startswith("#") and len(line.split()) == 2:
        cands.append(tuple(line.split()))
hn_links = Path("data/hn_ats_links.json")
if hn_links.exists():
    for kind, tok in json.loads(hn_links.read_text()):
        cands.append((kind, tok, "hn"))
seen, by_host = set(), {"greenhouse": [], "lever": [], "ashby": []}
for c in cands:
    key = (c[0], c[1].lower())
    if key in seen:
        continue
    seen.add(key)
    by_host[c[0]].append(c)

def run(ats):
    client = PoliteClient(cache_dir=Path("data/raw"), min_interval_s=1.0)
    out = []
    for c in by_host[ats]:
        status, jobs = fetch_board(client, ats, c[1])
        if jobs:
            n_remote = 0
            for j in jobs:
                blob = json.dumps({k: j.get(k) for k in ("location", "categories", "workplaceType", "isRemote", "title", "secondaryLocations", "offices")})
                n_remote += bool(REMOTE.search(blob))
            out.append({"ats": ats, "token": c[1], "jobs": len(jobs), "remote_ish": n_remote,
                        "found_via": c[2] if len(c) > 2 else "seed"})
            print(ats, c[1], len(jobs), n_remote, flush=True)
    return out

with ThreadPoolExecutor(3) as ex:
    res = [b for part in ex.map(run, by_host) for b in part]
json.dump(res, open("data/boards.json", "w"), indent=1)
print("boards", len(res), "remote_ish", sum(b["remote_ish"] for b in res))
