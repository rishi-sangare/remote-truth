import json, sys
from pathlib import Path
from collections import Counter
from remote_truth.http import PoliteClient
from remote_truth.sources import hn
c = PoliteClient(cache_dir=Path("data/raw"), min_interval_s=0.25)
tid = hn.latest_thread_id(c)
story, posts = hn.fetch_thread(c, tid)
links = Counter()
for p in posts:
    for kind, tok in hn.ats_links(hn.html_to_text(p["text"])):
        links[(kind, tok)] += 1
print(tid, story["title"], len(posts), "posts")
json.dump(sorted([list(k) for k in links]), open("data/hn_ats_links.json", "w"), indent=0)
print(len(links), "ats boards linked")
