"""Append hand labels from compact lines on stdin to data/eval/labels.jsonl.
Line format (tab or ' | ' separated):
  index | mode r/h/o | scope w/r/u | countries (comma ISO2 or -) | regions (comma or -) | tz (comma or -) | visa n/s/u | contractor y/n | conflict y/n | note
"""
import json, sys
from pathlib import Path

ps = [json.loads(l) for l in Path("data/eval/postings.jsonl").read_text().splitlines()]
out = Path("data/eval/labels.jsonl")
have = {json.loads(l)["id"] for l in out.read_text().splitlines()} if out.exists() else set()
M = {"r": "remote", "h": "hybrid", "o": "onsite"}
S = {"w": "worldwide", "r": "restricted", "u": "unspecified"}
V = {"n": "no_sponsorship", "s": "sponsors", "u": "unspecified"}
lst = lambda x: [] if x.strip() in ("-", "") else sorted(t.strip() for t in x.split(","))
n = 0
with out.open("a") as f:
    for line in sys.stdin:
        if not line.strip() or line.startswith("#"):
            continue
        parts = [x.strip() for x in line.rstrip("\n").split("|")]
        i, mode, scope, cs, rs, tz, visa, con, conf = parts[:9]
        note = parts[9] if len(parts) > 9 else ""
        p = ps[int(i)]
        if p["id"] in have:
            continue
        rec = {"id": p["id"], "work_mode": M[mode], "scope": S[scope], "countries": lst(cs), "regions": lst(rs),
               "tz_bands": lst(tz), "visa": V[visa], "contractor_or_eor": con == "y", "conflict": conf == "y",
               "note": note}
        f.write(json.dumps(rec) + "\n")
        n += 1
print("added", n)
