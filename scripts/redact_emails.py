"""One-off: replace email addresses in already-crawled posting text with [email].
New crawls do this in the normalizers (sources/hn.py, sources/ats.py)."""
import json
import sys
from pathlib import Path

from remote_truth.sources.hn import redact

for path in sys.argv[1:] or ["data/eval/postings.jsonl", "data/snapshot/postings.jsonl"]:
    p = Path(path)
    rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    n = 0
    for r in rows:
        for k in ("description", "company", "title", "ats_location"):
            if isinstance(r.get(k), str):
                new = redact(r[k])
                n += new != r[k]
                r[k] = new
        r["ats_locations"] = [redact(x) for x in r.get("ats_locations") or []]
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    print(f"{path}: {n} fields redacted")
