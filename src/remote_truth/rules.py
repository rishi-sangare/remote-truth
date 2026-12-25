"""Deterministic extraction: ATS location strings, title, JSON-LD and regex rules over the evidence
sentences. Produces the per-source "claims" the conflict detector compares, plus a full rules-only
answer used when the LLM is not needed (or not available)."""
from __future__ import annotations

import re

from . import geo

WORLDWIDE = re.compile(
    r"(?:work|working|remote(?:ly)?|based|live|living|located|apply|join us)\s+(?:\w+\s+){0,2}?from\s+anywhere(?! in (?:the )?(?!world)[A-Z])|"
    r"(?:hire|hiring|recruit)\w*\s+(?:\w+\s+){0,3}?(?:anywhere|worldwide|globally|around the world|from any country)(?! in (?:the )?(?!world)[A-Z])|"
    r"(?:remote|fully remote|100% remote)\s*[,(–—:-]?\s*(?:worldwide|anywhere)\b(?! culture)|"
    r"(?:worldwide|global|international)\s+remote\b(?! culture| company| team| organi[sz]ation| first)|"
    r"anywhere in the world|location[- ]independent|no location requirements?|regardless of (?:your )?location|"
    r"from any(?:where)? (?:country|time ?zone)|open to (?:candidates|applicants|people) (?:from |located )?(?:anywhere|worldwide|all over the world)",
    re.I)
WORLDWIDE_NEG = re.compile(r"not (?:\w+ )?anywhere|anywhere (?:in|within|across) (?:the )?(?!world)\w", re.I)
HYBRID_TEXT = re.compile(
    r"(?:this|the|it) (?:is an? |role is (?:an? )?|position is (?:an? )?|job is (?:an? )?)hybrid|"
    r"hybrid (?:role|position|schedule|setup|set-up|arrangement|work model)|in a hybrid|"
    r"(?:\d|two|three|four)(?:\s*(?:-|to)\s*\d)? (?:in-office )?days? (?:a|per|each) week (?:in|at|from) (?:the|our|an?) (?:\w+ )?(?:office|hq|hub)|"
    r"(?:\d|two|three|four) in-office days|in[- ]office (?:\d|two|three|four) days|"
    r"work(?:ing)? model:?\s*hybrid|days (?:a|per) week in (?:the )?office|"
    r"(?:requires?|required|expected) (?:to )?(?:work(?:ing)? )?(?:from|in|at) (?:the|our) office|"
    r"(?:require|requires|expect) (?:a minimum of )?(?:\d|two|three|four) (?:coordinated )?days",
    re.I)
# "For candidates in Berlin, this is a hybrid role": one option among others, not the whole job
HYBRID_CONDITIONAL = re.compile(
    r"^(?:for|if)\b|operates? (?:as )?a hybrid|hybrid (?:work(?:ing)?|workplace) (?:model|environment|culture|policy)|"
    r"hybrid workplace|hybrid role is responsible|(?:who are|employees|people) based in|based in those|"
    r"candidates (?:based|located|living) (?:in|near)|those (?:living|based)|within commuting|"
    r"near (?:one of )?our|(?:hybrid|onsite|on-site),? or (?:fully )?remote|or (?:fully )?remote|remote or hybrid|"
    r"onsite, hybrid|if you(?:'re| are)? (?:based|located|near)|local to|when (?:approved|working)", re.I)
ONSITE_TEXT = re.compile(
    r"\b(?:this (?:is an?|role is(?: an?)?|position is(?: an?)?) (?:fully )?(?:on-?site|in-?office|in-?person)|"
    r"\bmust (?:be able to )?(?:work|commute) (?:on-?site|in-?person|from (?:our|the) office)|"
    r"(?:fully|100%) (?:on-?site|in-?office|in-?person)|(?:role|position|job) is not (?:a )?remote|"
    r"not (?:a |eligible for )?remote (?:role|position|work)|no remote (?:work|option))\b", re.I)
RESTRICT_CTX = re.compile(
    r"(?:must|need to|needs to|should|required to|have to|will need to)\s+(?:currently\s+)?(?:be\s+)?"
    r"(?:based|located|living|residing|reside|live|work(?:ing)?(?: remotely)?)\s+(?:in|from|within)|"
    r"(?:open|available|limited|restricted)\s+(?:only\s+)?to\s+(?:candidates|applicants|people|those|residents)?"
    r"\s*(?:who are\s+)?(?:based|located|living|residing)?\s*(?:in|within|from)?|"
    r"(?:candidates|applicants)\s+(?:must\s+be\s+)?(?:based|located|living|residing)\s+(?:in|within)|"
    r"(?:we(?:'re| are)?\s+(?:can\s+)?(?:only\s+)?(?:hiring|hire|able to hire|employ|accepting applications from))"
    r"\s+(?:candidates\s+|people\s+|employees\s+)?(?:in|from|within)|"
    r"remote\s*(?:\(|-|–|—|,|:|\bin\b|\bwithin\b|\bfrom\b|\bacross\b|\bbased in\b)|"
    r"(?:eligible|authori[sz]ed|legally able|permitted) to work in|right to work in|"
    r"(?:residents?|citizens?) of|-based\b|\bbased in\b|\bonly\b|time ?zone|"
    r"(?:in|from|within)\s+(?:the\s+)?following\s+(?:countries|states|locations)",
    re.I)
HQ_NOISE = re.compile(
    r"headquarter|\bhq\b|offices? (?:in|around|across)|founded in|backed by|customers? (?:in|across|around)|"
    r"team(?:s)? (?:in|across|spread|spans?|of \d)|employees (?:in|across)|countries and|serv(?:e|ing) |"
    r"present in|operat(?:e|ing|ions) in|clients|investors|users in|partners in|across \d+ countries|"
    r"in over \d+|in \d+\+? countries", re.I)
TZ_CTX = re.compile(r"time ?zone|overlap|working hours|business hours|hours of|\bUTC|\bGMT|core hours|"
                    r"\b[ECMP][SD]?T\b|\bCET\b|\bBST\b|\bIST\b|\bAEST\b", re.I)
NO_SPONSOR = re.compile(
    r"(?:not|unable to|cannot|can't|can not|won't|will not|do not|don't|does not|doesn't|are not able to|is not able to)\s+"
    r"(?:\w+\s+){0,3}(?:sponsor|provide (?:visa |immigration )?sponsorship|offer (?:visa |immigration )?sponsorship|support (?:visa|immigration))|"
    r"\bno (?:visa |immigration |h-?1b )?sponsorship|not (?:be )?eligible for (?:new )?(?:visa |immigration )?sponsorship|"
    r"(?:legal )?authori[sz]ation to work in|\b(?:u\.?s\.?|us) citizens?(?:hip)? (?:only|required)|must be (?:a )?(?:u\.?s\.?|us) citizen|sponsorship (?:is )?not (?:available|offered|provided|possible)|"
    r"without (?:the )?(?:need for |requiring )?(?:current or future )?(?:visa |employer |immigration )?sponsorship|"
    r"(?:must|need to|required to) (?:already )?(?:be |have )?(?:legally )?(?:authori[sz]ed|eligible|the (?:legal )?right) to work",
    re.I)
SPONSORS = re.compile(
    r"(?:we|will|can|able to|happy to|do|does)\s+(?:\w+\s+){0,2}sponsor(?:s|ing)?\s+(?:\w+\s+){0,2}(?:visa|h-?1b|work permit)|"
    r"visa sponsorship (?:is |will be )?(?:available|offered|provided|possible)|"
    r"(?:offer|provide|including)s? (?:visa|immigration) (?:sponsorship|support)|"
    r"sponsorship (?:is )?available|relocation and visa|visa (?:support|assistance)", re.I)
CONTRACTOR = re.compile(
    r"independent contractors?|as an? (?:\w+ )?contractor|contractor (?:role|position|basis|agreement|relationship|status)|"
    r"\(contractor\)|contractor-based|contract (?:role|position|basis|engagement|opportunity)|"
    r"(?:short|fixed|long)[- ]term contract|part[- ]time contract|\bcontract,\s*(?:hourly|part[- ]time|full[- ]time)|"
    r"\|\s*contract\b|\bEOR\b|employer of record|B2B (?:contract|agreement|basis|arrangement|invoice|collaboration)|"
    r"(?:on|via) (?:a )?B2B|\b1099\b|commission[- ]only|"
    r"(?:via|through|using|with) (?:deel|remote\.com|oyster|rippling|velocity global|papaya)|contract-to-hire|"
    r"freelance|(?:\d+|six|twelve|three)[- ]month (?:\w+ )?contract|full-time contract|contractors (?:are )?welcome", re.I)
NO_SPONSOR_NOT = re.compile(r"export license", re.I)
CONTRACTOR_NOT = re.compile(r"not (?:a )?contract(?:or)? (?:role|position)|no (?:contractors|agencies)|"
                            r"federal contractor|smart contracts?|government contracts?", re.I)


def _places(text: str) -> tuple[set[str], set[str]]:
    return geo.find_countries(text), geo.find_regions(text)


def parse_location(s: str) -> dict:
    """One ATS location string such as "Remote - US", "Remote", "London, UK", "Hybrid (NYC)"."""
    s = (s or "").strip()
    low = s.lower()
    mode = None
    if re.search(r"\bremote\b|work from home|\bwfh\b|distributed|anywhere|worldwide|\bglobal\b|home[- ]based", low):
        mode = "remote"
    if re.search(r"\bhybrid\b", low) and mode != "remote":
        mode = "hybrid"  # "Hybrid/Remote" or "Remote or Hybrid UK" still offers remote
    if re.search(r"on-?site|in-?office|in office", low):
        mode = mode or "onsite"
    countries, regions = _places(re.sub(r"(?i)\bremote\b|\bhybrid\b", " ", s))
    if re.search(r"(?i)\b(?:west|east) coast\b|pacific northwest|midwest|" + "|".join(geo.US_STATES.values()), s):
        countries.add("US")
    worldwide = bool(re.search(r"anywhere|world ?wide|\bglobal(?:ly)?\b|international|\bany\b", low))
    if re.search(r"anywhere in the world|world ?wide\s*[:(]", low) and not re.search(r"\bexcept|excluding|\bnot\b", low):
        # "REMOTE (Worldwide: US / Canada / Europe / UK / LATAM)": the list illustrates a worldwide policy
        countries, regions = set(), set()
    elif worldwide and (countries or regions):
        # "Remote - Anywhere in the US", "Global (EMEA)": the place wins
        worldwide = bool(re.search(r"anywhere in the world|world ?wide", low)) and not countries
    implied = mode is None and bool(countries or regions)  # a bare place: an office unless the board says remote
    if implied:
        mode = "onsite"
    bare = mode == "remote" and not countries and not regions and not worldwide
    return {"raw": s, "mode": mode, "countries": countries, "regions": regions,
            "worldwide": worldwide, "bare_remote": bare, "mode_implied": implied}


def parse_jsonld(jl: dict | None) -> dict | None:
    """schema.org JobPosting: jobLocationType TELECOMMUTE, applicantLocationRequirements, jobLocation."""
    if not jl:
        return None
    remote = str(jl.get("jobLocationType", "")).upper() == "TELECOMMUTE"
    req = jl.get("applicantLocationRequirements") or []
    if isinstance(req, dict):
        req = [req]
    names = []
    for r in req:
        if isinstance(r, dict):
            names.append(str(r.get("name") or ""))
        else:
            names.append(str(r))
    countries, regions = _places(" ; ".join(names))
    locs = jl.get("jobLocation") or []
    if isinstance(locs, dict):
        locs = [locs]
    loc_text = []
    for l in locs:
        a = (l or {}).get("address") or {}
        if isinstance(a, dict):
            loc_text.append(", ".join(str(a.get(k)) for k in ("addressLocality", "addressRegion", "addressCountry") if a.get(k)))
    loc_c, loc_r = _places(" ; ".join(loc_text))
    return {"remote": remote, "req_countries": countries, "req_regions": regions, "req_raw": names,
            "job_countries": loc_c, "job_regions": loc_r, "valid_through": jl.get("validThrough"),
            "date_posted": jl.get("datePosted")}


def text_rules(evidence: list[str]) -> dict:
    countries, regions, tz = set(), set(), set()
    worldwide = False
    mode = None
    for s in evidence:
        if WORLDWIDE.search(s) and not WORLDWIDE_NEG.search(s) and not HQ_NOISE.search(s):
            worldwide = True
        if HYBRID_TEXT.search(s) and not HYBRID_CONDITIONAL.search(s):
            mode = "hybrid"
        elif ONSITE_TEXT.search(s) and mode is None:
            mode = "onsite"
        if TZ_CTX.search(s):
            tz |= geo.find_tz_bands(s)
        if RESTRICT_CTX.search(s) and not HQ_NOISE.search(s):
            # only the clause after the restriction cue, so "Our London HQ ... you must be in the US"
            # keeps US and drops GB
            m = RESTRICT_CTX.search(s)
            tail = s[m.start():m.start() + 160]
            c, r = _places(tail)
            if re.search(r"time ?zone", tail, re.I) and not re.search(r"based|located|reside|live|work(?:ing)? (?:in|from)", tail, re.I):
                c, r = set(), set()  # "US time zones" is a tz band, not an eligibility country
            countries |= c
            regions |= r
    visa = "unspecified"
    joined = " ".join(s for s in evidence if not NO_SPONSOR_NOT.search(s))
    if SPONSORS.search(joined) and not NO_SPONSOR.search(joined):
        visa = "sponsors"
    elif NO_SPONSOR.search(joined):
        visa = "no_sponsorship"
    contractor = any(CONTRACTOR.search(s) and not CONTRACTOR_NOT.search(s) for s in evidence)
    if countries or regions:
        worldwide = False if not re.search(r"anywhere in the world|world ?wide|any country", joined, re.I) else worldwide
    return {"mode": mode, "countries": countries, "regions": regions, "worldwide": worldwide,
            "tz_bands": tz, "visa": visa, "contractor_or_eor": contractor}


LOC_SPLIT = re.compile(r"\s*(?:;|\s\|\s|•|(?<!,)\s+or\s+|\s/\s)\s*", re.I)
MODE_PAIR = re.compile(r"^(?:remote|hybrid|on-?site)\s+or\s+(?:remote|hybrid|on-?site)\b", re.I)


def split_locations(raw: list[str]) -> list[str]:
    out = []
    for l in raw or []:
        parts = [l] if MODE_PAIR.search(l or "") else LOC_SPLIT.split(l or "")
        # never split inside parentheses: "REMOTE (Worldwide: US / Canada / Europe)" is one entry
        joined, depth = [], 0
        for part in parts:
            if depth > 0 and joined:
                joined[-1] += " / " + part
            else:
                joined.append(part)
            depth = max(0, depth + part.count("(") - part.count(")"))
        for part in joined:
            part = part.strip(" ,")
            if part and part not in out:
                out.append(part)
    return out


def claims(p: dict, evidence: list[str]) -> dict:
    """What each source says, before any judgement. Used by the conflict detector and the LLM input."""
    locs = [parse_location(l) for l in split_locations(p.get("ats_locations"))]
    title = parse_location(p.get("title", "")) if re.search(r"remote|hybrid|anywhere|world", p.get("title", ""), re.I) else None
    jl = parse_jsonld(p.get("jsonld"))
    return {"locations": locs, "title": title, "jsonld": jl, "workplace_type": p.get("workplace_type"),
            "text": text_rules(evidence)}


def rules_answer(p: dict, cl: dict) -> dict:
    """Rules-only final answer: restrictions from any source are unioned; a job-specific restriction
    beats a generic "remote" or "worldwide" claim."""
    t = cl["text"]
    locs = cl["locations"]
    modes = [l["mode"] for l in locs if l["mode"]]
    mode = cl["workplace_type"] or ("remote" if "remote" in modes else (modes[0] if modes else None))
    if cl["title"] and cl["title"]["mode"]:
        mode = mode or cl["title"]["mode"]
    if cl["jsonld"] and cl["jsonld"]["remote"]:
        mode = mode or "remote"
    explicit_office = [l for l in locs if l["mode"] in ("hybrid", "onsite")]
    explicit_remote = [l for l in locs if l["mode"] == "remote" and (l["countries"] or l["regions"])]
    if t["mode"] in ("hybrid", "onsite") and mode in (None, "remote") and not (explicit_office and explicit_remote):
        mode = t["mode"]
    if mode is None:
        mode = "remote" if p["source"] == "hn" and re.search(r"remote", p.get("ats_location", ""), re.I) else (mode or "onsite")
    countries, regions = set(), set()
    anywhere = any(l["worldwide"] and not l["countries"] and not l["regions"] for l in locs)
    for l in locs + ([cl["title"]] if cl["title"] else []):
        if mode == "remote" and l["mode"] not in ("remote", None) and any(x["mode"] == "remote" for x in locs):
            continue  # office locations listed next to a remote one are not restrictions on the remote role
        if anywhere and not l["countries"]:
            continue  # "Worldwide" next to "Americas" / "EMEA" entries: the role is open everywhere
        countries |= l["countries"]
        regions |= l["regions"]
    if cl["jsonld"]:
        countries |= cl["jsonld"]["req_countries"]
        regions |= cl["jsonld"]["req_regions"]
        if not cl["jsonld"]["remote"]:
            countries |= cl["jsonld"]["job_countries"]
    countries |= t["countries"]
    regions |= t["regions"]
    worldwide_claim = t["worldwide"] or any(l["worldwide"] for l in locs)
    if countries or regions:
        scope = "restricted"
    elif mode == "remote" and worldwide_claim:
        scope = "worldwide"
    elif mode == "remote":
        scope = "unspecified"
    else:
        scope = "restricted"
    return {"work_mode": mode, "scope": scope, "countries": sorted(countries), "regions": sorted(regions),
            "tz_bands": sorted(t["tz_bands"]), "visa": t["visa"], "contractor_or_eor": t["contractor_or_eor"]}
