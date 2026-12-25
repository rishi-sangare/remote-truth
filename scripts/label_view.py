"""Print the labeling view for eval postings [start, end): ATS fields + wide-net sentences.
Never shows predictions."""
import json, re, sys
from pathlib import Path
from remote_truth.evidence import ELIG, sentences

NET = re.compile(ELIG.pattern + r"|\bUS\b|\bUSA\b|\bUK\b|\bEU\b|Europe|Canada|America|countr|state|"
                 r"office|hours|eligible|citizen|right to work|in-person|travel", re.I)
EEO = re.compile(r"equal (?:employment )?opportunity|without regard to|gender identity|protected veteran|"
                 r"reasonable accommodation|privacy (?:policy|notice)", re.I)
start, end = int(sys.argv[1]), int(sys.argv[2])
ps = [json.loads(l) for l in Path("data/eval/postings.jsonl").read_text().splitlines()]
for i, p in enumerate(ps[start:end], start):
    print(f"#{i} {p['id']}\n  TITLE: {p['title']}\n  ATS_LOC: {p['ats_locations']}  WT: {p['workplace_type']}  COUNTRY: {p.get('ats_country')}")
    if p.get("jsonld"):
        print("  JSONLD:", json.dumps({k: p['jsonld'].get(k) for k in ('jobLocationType', 'applicantLocationRequirements', 'jobLocation')})[:300])
    if p["source"] == "hn":
        print("  TEXT:", p["description"][:1600].replace("\n", " / "))
    else:
        n = 0
        for s in sentences(p["description"]):
            if NET.search(s) and not (EEO.search(s) and not re.search(r"sponsor|visa|authori", s, re.I)):
                print("   -", s[:240]); n += 1
                if n >= 20: break
    print()
