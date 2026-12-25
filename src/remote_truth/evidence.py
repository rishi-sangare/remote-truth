"""Pick out the sentences of a posting that talk about where, when or under what terms the job can
be done. The extractor (rules and LLM) only ever sees these, which keeps LLM prompts short."""
from __future__ import annotations

import re

ELIG = re.compile(
    r"remote|anywhere|world ?wide|globally|\bglobal\b|based (?:in|out of|anywhere)|located in|location|"
    r"\breside|residing|resident|\blive in|living in|work from|time ?zones?|\boverlap|working hours|"
    r"business hours|\bUTC|\bGMT|\b[ECMP][SD]T\b|\bCET\b|eligib|authori[sz]ed to work|work authori[sz]ation|"
    r"right to work|sponsor|\bvisa|relocat|\bEOR\b|employer of record|contractor|\bcontract\b|\bB2B\b|"
    r"hybrid|on-?site|in[- ]office|in the office|days (?:a|per) week|countries|\bcountry\b|citizen|"
    r"\bonly\b.{0,30}(?:US|USA|UK|EU|Canada|Europe)|-based\b",
    re.I)
# boilerplate that matches the net but never says anything about eligibility
NOISE = re.compile(
    r"equal (?:employment )?opportunity|without regard to|reasonable accommodation|e-?verify|"
    r"privacy (?:policy|notice)|recruitment fraud|scam|we will never ask|"
    r"applicants with disabilities|protected veteran|pay transparency|gender identity", re.I)
MAX_SENTENCES = 14
MAX_CHARS = 2200


def sentences(text: str) -> list[str]:
    out = []
    for line in (text or "").split("\n"):
        line = line.strip(" -*•\t")
        if not line:
            continue
        # split long lines into sentences, keep short lines (headers, bullets) whole
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z(])", line) if len(line) > 220 else [line]
        out.extend(p.strip() for p in parts if p.strip())
    return out


STRONG = re.compile(
    r"based in|located in|\breside|residing|resident|live in|living in|work from|eligib|authori[sz]ed to work|"
    r"right to work|sponsor|\bvisa|time ?zone|overlap|\bUTC|\bGMT|anywhere|world ?wide|\bonly\b|hybrid|"
    r"on-?site|in[- ]office|days (?:a|per) week|\bEOR\b|employer of record|contractor|\bB2B\b|"
    r"remote (?:in|within|from|across|\(|-|–)|-based\b|countries", re.I)


def location_evidence(text: str, max_sentences: int = MAX_SENTENCES) -> list[str]:
    """Sentences matching the keyword net, strongest first when there are too many, returned in
    their original order."""
    cands, seen = [], set()
    for i, s in enumerate(sentences(text)):
        if len(s) < 6 or not ELIG.search(s):
            continue
        if NOISE.search(s) and not re.search(r"sponsor|visa|authori[sz]ed to work|based in|reside", s, re.I):
            continue
        key = s.lower()[:120]
        if key in seen:
            continue
        seen.add(key)
        cands.append((0 if STRONG.search(s) else 1, i, s[:400]))
    picked, total = [], 0
    for pri, i, s in sorted(cands):
        if total + len(s) > MAX_CHARS or len(picked) >= max_sentences:
            continue
        picked.append((i, s))
        total += len(s)
    return [s for _, s in sorted(picked)]
