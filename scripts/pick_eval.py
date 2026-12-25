"""Pick the 200-posting eval set from the snapshot: stratified by source, at most 3 per board so a
single company's template can't dominate, deterministic order (sha1 of the id)."""
import hashlib, json
from collections import Counter
from pathlib import Path

QUOTA = {"greenhouse": 65, "ashby": 65, "lever": 35, "hn": 35}
PER_BOARD = 3
ps = [json.loads(l) for l in Path("data/snapshot/postings.jsonl").read_text().splitlines()]
ps.sort(key=lambda p: hashlib.sha1((p["id"] + "|eval-v1").encode()).hexdigest())
picked, per_board, per_src = [], Counter(), Counter()
for p in ps:
    b = (p["source"], p["board"])
    if per_src[p["source"]] >= QUOTA[p["source"]] or (p["source"] != "hn" and per_board[b] >= PER_BOARD):
        continue
    picked.append(p)
    per_board[b] += 1
    per_src[p["source"]] += 1
Path("data/eval").mkdir(parents=True, exist_ok=True)
with open("data/eval/postings.jsonl", "w") as f:
    for p in picked:
        f.write(json.dumps(p, ensure_ascii=False) + "\n")
print(len(picked), dict(per_src), "boards", len(per_board))
