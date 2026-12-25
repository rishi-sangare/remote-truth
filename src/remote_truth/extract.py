"""Rules first, LLM only where the posting's own sentences say something about location that rules
cannot settle. Structured ATS restrictions are always kept on top of whatever the LLM says."""
from __future__ import annotations

import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import geo, rules
from .evidence import location_evidence
from .llm import Cache, Client, LLMError, prompt_text

LOC_SIGNAL = re.compile("|".join(p.pattern for p in (rules.RESTRICT_CTX, rules.WORLDWIDE, rules.HYBRID_TEXT,
                                                       rules.ONSITE_TEXT, rules.TZ_CTX)), re.I)


def needs_llm(evidence: list[str]) -> bool:
    return any(LOC_SIGNAL.search(s) for s in evidence)


def llm_input(p: dict, evidence: list[str]) -> str:
    jl = p.get("jsonld") or {}
    req = jl.get("applicantLocationRequirements")
    lines = [f"Title: {p.get('title', '')}",
             f"ATS location: {' ; '.join(l for l in p.get('ats_locations') or [] if l) or '(none)'}",
             f"ATS workplace type: {p.get('workplace_type') or '(none)'}"]
    if jl:
        lines.append(f"JSON-LD jobLocationType: {jl.get('jobLocationType') or '(none)'}; "
                     f"applicantLocationRequirements: {json.dumps(req) if req else '(none)'}")
    lines.append("Sentences:")
    lines += [f"- {s}" for s in evidence] or ["- (none)"]
    return "\n".join(lines)


def _clean_llm(d: dict) -> dict:
    mode = str(d.get("work_mode", "")).lower().replace("-", "").replace(" ", "")
    mode = {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite", "office": "onsite"}.get(mode, "remote")
    scope = str(d.get("scope", "")).lower()
    scope = scope if scope in ("worldwide", "restricted", "unspecified") else "unspecified"
    countries = set()
    for c in d.get("countries") or []:
        c = str(c).strip()
        if len(c) == 2 and c.isalpha():
            countries.add("GB" if c.upper() == "UK" else c.upper())
        else:
            countries |= geo.find_countries(c)
    regions = {str(r).upper().replace(" ", "_") for r in d.get("regions") or []} & set(geo.REGIONS)
    tz = {str(t).upper() for t in d.get("tz_bands") or []} & set(geo.TZ_BANDS)
    return {"work_mode": mode, "scope": scope, "countries": countries, "regions": regions, "tz_bands": tz}


class Extractor:
    def __init__(self, use_llm: bool = True, cache: Cache | None = None, client: Client | None = None,
                 offline: bool = False):
        self.use_llm = use_llm
        self.cache = cache or Cache()
        self.client = client or Client()
        self.offline = offline  # cache only, never call the model
        self.system = prompt_text()
        self.stats = {"postings": 0, "llm_needed": 0, "llm_cached": 0, "llm_called": 0, "llm_failed": 0,
                      "llm_ms": 0, "prompt_tokens": 0, "completion_tokens": 0,
                      # every answer used in this run, fresh or from cache: what a cold run would cost
                      "answered": 0, "answer_ms": 0, "answer_prompt_tokens": 0, "answer_completion_tokens": 0}
        self._fresh: set[str] = set()  # inputs answered by warm() in this run, so not counted as cached
        self._lock = threading.Lock()

    def _call(self, p: dict, user: str, fresh: bool = False):
        try:
            r = self.client.complete_json(self.system, user)
        except LLMError:
            with self._lock:
                self.stats["llm_failed"] += 1
            return None
        res = {"data": r["data"], "ms": r["ms"], "prompt_tokens": r["prompt_tokens"],
               "completion_tokens": r["completion_tokens"], "posting": p["id"]}
        with self._lock:
            self.stats["llm_called"] += 1
            self.stats["llm_ms"] += r["ms"]
            self.stats["prompt_tokens"] += r["prompt_tokens"]
            self.stats["completion_tokens"] += r["completion_tokens"]
            self.cache.put(user, res)
            if fresh:
                self._fresh.add(user)
        return res

    def warm(self, postings: list[dict], workers: int = int(os.environ.get("LLM_WORKERS", "3")), log=None) -> None:
        """Fill the LLM cache for postings that need it, a few requests at a time.
        The local server batches concurrent requests, so 3 in flight is about 3x faster than one."""
        if not self.use_llm or self.offline:
            return
        todo, seen = [], set()
        for p in postings:
            ev = location_evidence(p.get("description", ""))
            if needs_llm(ev):
                user = llm_input(p, ev)
                if user not in seen and not self.cache.get(user):
                    seen.add(user)
                    todo.append((p, user))
        if log:
            log(f"warm: {len(todo)} uncached LLM inputs, {workers} in flight")
        t0 = time.time()
        with ThreadPoolExecutor(workers) as ex:
            for i, _ in enumerate(ex.map(lambda pu: self._call(*pu, fresh=True), todo)):
                if log and (i + 1) % 25 == 0:
                    log(f"warm {i + 1}/{len(todo)} failed={self.stats['llm_failed']} {time.time() - t0:.0f}s")

    def run(self, p: dict) -> dict:
        self.stats["postings"] += 1
        ev = location_evidence(p.get("description", ""))
        cl = rules.claims(p, ev)
        base = rules.rules_answer(p, cl)
        out = dict(base, method="rules", evidence=ev)
        if self.use_llm and needs_llm(ev):
            self.stats["llm_needed"] += 1
            user = llm_input(p, ev)
            hit = self.cache.get(user)
            res = None
            if hit:
                if user in self._fresh:
                    self._fresh.discard(user)  # first use of a warm() answer: already counted as called
                else:
                    self.stats["llm_cached"] += 1
                res = hit
            elif not self.offline:
                res = self._call(p, user)
            if res:
                self.stats["answered"] += 1
                self.stats["answer_ms"] += res.get("ms", 0)
                self.stats["answer_prompt_tokens"] += res.get("prompt_tokens", 0)
                self.stats["answer_completion_tokens"] += res.get("completion_tokens", 0)
                out.update(merge(base, _clean_llm(res["data"]), cl, p, ev), method="rules+llm")
        out["claims"] = summarize_claims(cl)
        return out


NOT_ELIGIBILITY = re.compile(
    r"benefit|401\(?k|pension|health ?care|insurance|salary|pay (?:range|zone|band)|compensation|vacation|"
    r"holidays|offices? (?:in|across|around)|headquarter|\bhq\b|founded|customers|clients|investors|"
    r"team (?:is |members )?(?:in|across|spread|distributed)|spans?\b|colleagues|employees (?:in|across)|"
    r"offsites?|summits?|past offsites|backed by|-based (?:employees|team)\b|that includes:|"
    r"we support you", re.I)
TZ_WORDS = re.compile(r"time ?zones?|overlap|working hours|business hours|core hours|\bhours\b|\bUTC|\bGMT|"
                      r"\b[ECMP][SD]?T\b|\bCET\b|\bBST\b|\bIST\b|\bAEST\b|\bSGT\b|\bJST\b", re.I)
HIERARCHY_SEP = re.compile(r"/|\bor\b|\band\b|&", re.I)


def grounded_places(p: dict, evidence: list[str], cl: dict) -> tuple[set[str], set[str]]:
    """Countries and regions the posting itself names somewhere that could be about eligibility:
    the title, the ATS location strings, JSON-LD, and evidence sentences that are not about
    benefits, pay, offices, HQ or where the team is."""
    countries, regions = set(), set()
    for l in cl["locations"] + ([cl["title"]] if cl["title"] else []):
        countries |= l["countries"]
        # "Remote, Texas, United States, AMER" or "Asia | South Korea": the region is just the
        # parent of the country, not an allowance. "REMOTE (US/EU)" is a list, so EU counts.
        if l["regions"] and l["countries"] and not HIERARCHY_SEP.search(l["raw"]):
            continue
        regions |= l["regions"]
    if cl["jsonld"]:
        countries |= cl["jsonld"]["req_countries"] | cl["jsonld"]["job_countries"]
        regions |= cl["jsonld"]["req_regions"]
    for s in evidence:
        if NOT_ELIGIBILITY.search(s):
            continue
        countries |= geo.find_countries(s)
        regions |= geo.find_regions(s)
    return countries, regions


def merge(base: dict, llm: dict, cl: dict, p: dict | None = None, evidence: list[str] | None = None) -> dict:
    """LLM answer for the text, checked against the posting: places and time zones the posting
    never names are dropped, a remote option in the ATS is not overruled by a vague hybrid line,
    and any restriction stated in structured ATS / JSON-LD fields is kept."""
    evidence = evidence or []
    g_c, g_r = grounded_places(p or {}, evidence, cl) if p is not None else (set(llm["countries"]), set(llm["regions"]))
    scope = llm["scope"]
    countries, regions = set(llm["countries"]) & g_c, set(llm["regions"]) & g_r
    if scope == "worldwide":
        countries, regions = set(), set()
    # On a board whose workplace type is "remote", a plain "London" or "Americas" location is where
    # the remote hire can be, not an office.
    remote_locs = [l for l in cl["locations"] if l["mode"] == "remote" or
                   (l.get("mode_implied") and cl["workplace_type"] == "remote")]
    anywhere = any(l["worldwide"] and not l["countries"] and not l["regions"] for l in remote_locs)
    for l in remote_locs + ([cl["title"]] if cl["title"] else []):
        if anywhere and not l["countries"]:
            continue
        countries |= l["countries"]
        regions |= l["regions"]
    if cl["jsonld"]:
        countries |= cl["jsonld"]["req_countries"]
        regions |= cl["jsonld"]["req_regions"]
    # A region the model adds that only contains the countries already listed ("Germany" ->
    # EUROPE, "Boston" -> NORTH_AMERICA) is the parent, not a second allowance.
    structured_regions = {r for l in remote_locs + ([cl["title"]] if cl["title"] else []) for r in l["regions"]}
    if countries:
        regions = {r for r in regions if r in structured_regions or not countries <= geo.REGION_MEMBERS.get(r, set())}
    mode = llm["work_mode"]
    ats_remote = bool(remote_locs) or cl["workplace_type"] == "remote" or (cl["title"] or {}).get("mode") == "remote"
    office_locs = [l for l in cl["locations"] if l["mode"] in ("hybrid", "onsite") and l not in remote_locs]
    placed_remote = [l for l in remote_locs if l["countries"] or l["regions"]]
    if mode != "remote" and ats_remote and (cl["text"]["mode"] not in ("hybrid", "onsite") or
                                            (placed_remote and office_locs)):
        mode = "remote"  # the ATS offers remote, and no sentence says this whole job needs office days
    if mode != "remote" and not [l for l in cl["locations"] if l["mode"] == "remote"]:
        for l in cl["locations"]:
            countries |= l["countries"]
    tz = set(llm["tz_bands"]) if any(TZ_WORDS.search(s) for s in evidence) else set()
    open_claim = anywhere or cl["text"]["worldwide"] or any(l["worldwide"] for l in cl["locations"])
    if countries or regions:
        scope = "restricted"
    elif open_claim and mode == "remote":
        # worldwide needs the posting to say so about this job ("work from anywhere", a "Global"
        # location); "our team spans the globe" or "users around the world" is not enough
        scope = "worldwide"
    else:
        scope = "unspecified"  # "restricted" with no place named is not usable
    if mode != "remote" and (countries or regions):
        scope = "restricted"
    return {"work_mode": mode, "scope": scope, "countries": sorted(countries), "regions": sorted(regions),
            "tz_bands": sorted(tz)}


def summarize_claims(cl: dict) -> dict:
    """The "this is open/unrestricted" signals, by source, for the conflict detector."""
    out = []
    for l in cl["locations"]:
        if l["bare_remote"]:
            out.append(("ats_location", f"location field says '{l['raw']}' with no place"))
        elif l["worldwide"]:
            out.append(("ats_location", f"location field says '{l['raw']}'"))
    if cl["title"] and (cl["title"]["bare_remote"] or cl["title"]["worldwide"]):
        out.append(("title", "title says remote with no place"))
    if cl["text"]["worldwide"]:
        out.append(("text", "text says anywhere / worldwide"))
    jl = cl["jsonld"]
    if jl and jl["remote"] and not jl["req_countries"] and not jl["req_regions"]:
        out.append(("jsonld", "JSON-LD TELECOMMUTE with no applicantLocationRequirements"))
    restrict = []
    for l in cl["locations"]:
        if l["mode"] == "remote" and (l["countries"] or l["regions"]):
            restrict.append(("ats_location", l["raw"]))
    if jl and (jl["req_countries"] or jl["req_regions"]):
        restrict.append(("jsonld", "; ".join(jl["req_raw"])))
    return {"open": out, "restrict": restrict,
            "ats_modes": sorted({l["mode"] for l in cl["locations"] if l["mode"]} |
                                ({cl["workplace_type"]} if cl["workplace_type"] else set()))}
