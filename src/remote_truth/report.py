"""reports/REPORT.md: crawl numbers, what the corpus says, the conflicts and stale postings found,
the eval (rules-only next to rules + LLM) and every eval miss."""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import geo


def _load(p: Path):
    return json.loads(p.read_text()) if p.exists() else None


def _pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "-"


def _f(x):
    return "-" if x is None else f"{x:.2f}"


def restricting_sentence(r: dict) -> str | None:
    """The sentence that best shows the restriction: one that names a kept place and reads like a
    rule ("must be located in", "only hire in"), not one about HQ, pay or benefits."""
    from .extract import NOT_ELIGIBILITY
    from .rules import RESTRICT_CTX
    want_c, want_r = set(r["countries"]), set(r["regions"])
    names = [s for s in r["evidence"] if geo.find_countries(s) & want_c or geo.find_regions(s) & want_r]
    rule_like = re.compile(r"candidates?|applicants?|must|requir|only|eligib|authori[sz]", re.I)
    for pick in ([s for s in names if rule_like.search(s) and not NOT_ELIGIBILITY.search(s)],
                 [s for s in names if RESTRICT_CTX.search(s) and not NOT_ELIGIBILITY.search(s)],
                 [s for s in names if not NOT_ELIGIBILITY.search(s)]):
        if pick:
            return pick[0]
    return None


def write_report(snapshot: Path, reports: Path) -> str:
    stats = _load(snapshot / "stats.json")
    summ = _load(snapshot / "summary.json")
    rech = _load(snapshot / "recheck.json")
    ev_r = _load(reports / "eval_rules.json")
    ev_l = _load(reports / "eval_llm.json")
    rows = [json.loads(l) for l in (snapshot / "extracted.jsonl").read_text().splitlines()]
    L = ["# remote-truth report", ""]
    L += ["## Crawl", "",
          f"- Crawled {stats['crawled_at']}: {stats['boards_answering']} public job boards answered "
          f"(Greenhouse, Lever, Ashby), {stats['jobs_seen_on_boards']:,} jobs listed on them.",
          f"- Kept the remote-ish ones, at most {stats['per_board_cap']} per board, plus "
          f"{stats['hn_thread']['remote_ish']} of the {stats['hn_thread']['posts']} top-level posts in "
          f"\"{stats['hn_thread']['title']}\" that mention remote work.",
          f"- Corpus: **{stats['postings_in_corpus']:,} postings** ({', '.join(f'{k} {v}' for k, v in stats['by_source'].items())}).",
          f"- JSON-LD JobPosting found on {stats['jsonld_found']} Lever job pages. None of them had "
          f"`applicantLocationRequirements` or `jobLocationType`; the conflict detector uses them when present.",
          ""]
    if summ:
        n = summ["postings"]
        remote = summ["work_mode"].get("remote", 0)
        sc = summ["scope_of_remote"]
        L += ["## What the postings say", "",
              f"- {summ['unique_postings']:,} unique after folding {summ['duplicates']} same-title repeats "
              f"on one board (one job posted in several locations). {summ['hn_posts_linking_crawled_board']} HN "
              f"posts link to a board that is also in the crawl.",
              f"- Work mode: {', '.join(f'{k} {v}' for k, v in summ['work_mode'].items())}.",
              f"- Of the {remote:,} remote roles: {sc.get('restricted', 0):,} are limited to named countries or regions "
              f"({_pct(sc.get('restricted', 0), remote)}), {sc.get('worldwide', 0)} are open worldwide "
              f"({_pct(sc.get('worldwide', 0), remote)}), {sc.get('unspecified', 0)} never say where from.",
              f"- {summ['remote_us_only']:,} remote roles are US-only ({_pct(summ['remote_us_only'], remote)} of remote).",
              f"- {summ['tz_required']} ask for hours in a time-zone band; {summ['contractor_or_eor']} mention contract "
              f"or EOR hiring; visa: {', '.join(f'{k} {v}' for k, v in summ['visa'].items())}.",
              ""]
        conf = [r for r in rows if r["conflict"]]
        kinds = summ["conflict_kinds"]
        L += ["## Conflicts: says remote, is not", "",
              f"{len(conf)} postings ({_pct(len(conf), n)}) have a headline that says open remote while the posting "
              f"itself restricts it: {kinds.get('says_open_but_region_locked', 0)} are region-locked, "
              f"{kinds.get('says_remote_but_office', 0)} need regular office days.", "",
              "| company | title | headline says | actually | why |", "|---|---|---|---|---|"]
        shown = 0
        seen = set()
        for r in sorted(conf, key=lambda r: (r["source"] != "hn", r["company"])):
            if "says_open_but_region_locked" not in r["conflict_kinds"] or r["company"] in seen:
                continue
            sent = restricting_sentence(r)
            if not sent:
                continue
            seen.add(r["company"])
            where = ", ".join(r["countries"] + r["regions"])
            head = r["ats_location"] or "(HN header)"
            L.append(f"| {r['company'][:28]} | [{r['title'][:50] or 'see post'}]({r['url']}) | {head[:40]} | {where} | "
                     f"\"{sent[:140].replace('|', '/')}\" |")
            shown += 1
            if shown >= 12:
                break
        L.append("")
        sf = summ["stale_flags"]
        L += ["## Stale and closed", "",
              f"- Posted more than 60 days ago: {sf.get('posted_over_60_days_ago', 0)}. "
              f"Deadline or validThrough already passed: {sf.get('valid_through_passed', 0)}. "
              f"HN posts that now say closed: {sf.get('hn_post_says_closed', 0)}."]
        if rech:
            L.append(f"- Recheck at {rech['rechecked_at']} (crawl was {rech['snapshot_crawled_at']}): "
                     f"{rech['gone_from_board']} of {rech['ats_postings']:,} ATS postings were gone from their board; "
                     f"{rech['confirmed_closed_on_page']} of those confirmed closed on their own page "
                     f"(404, or Greenhouse's redirect to `?error=true`). HN posts deleted or marked closed since: "
                     f"{len(rech['hn_closed'])}.")
        else:
            L.append("- No recheck run yet.")
        L.append("")
    if ev_r and ev_l:
        mr, ml = ev_r["metrics"], ev_l["metrics"]
        L += ["## Eval: 200 hand-labeled postings", "",
              "Labels are hand-written (see docs/LABELING.md). \"Rules\" is the deterministic extractor alone; "
              "\"rules + LLM\" sends the location sentences of the postings that need it to a local "
              f"Qwen2.5-7B-Instruct (4-bit) and keeps structured ATS restrictions on top. "
              f"The LLM was called for {ml['extractor']['llm_needed']} of 200.", "",
              "| field | metric | rules | rules + LLM |", "|---|---|---|---|"]
        for f in ("work_mode", "scope", "visa"):
            L.append(f"| {f} | accuracy | {_f(mr[f]['accuracy'])} | {_f(ml[f]['accuracy'])} |")
        for f, c in (("scope", "worldwide"), ("scope", "restricted"), ("work_mode", "hybrid"), ("visa", "no_sponsorship")):
            a, b = mr[f]["per_class"][c], ml[f]["per_class"][c]
            L.append(f"| {f} = {c} (n={b['support']}) | P / R | {_f(a['precision'])} / {_f(a['recall'])} | "
                     f"{_f(b['precision'])} / {_f(b['recall'])} |")
        for f in ("countries", "regions", "tz_bands"):
            a, b = mr[f], ml[f]
            L.append(f"| {f} | P / R / F1 (micro) | {_f(a['precision'])} / {_f(a['recall'])} / {_f(a['f1'])} | "
                     f"{_f(b['precision'])} / {_f(b['recall'])} / {_f(b['f1'])} |")
        for f in ("contractor_or_eor", "conflict"):
            a, b = mr[f], ml[f]
            L.append(f"| {f} (n={b['support']}) | P / R / F1 | {_f(a['precision'])} / {_f(a['recall'])} / {_f(a['f1'])} | "
                     f"{_f(b['precision'])} / {_f(b['recall'])} / {_f(b['f1'])} |")
        L.append(f"| where-from (scope + countries + regions) | exact match | {_f(mr['eligibility_exact'])} | {_f(ml['eligibility_exact'])} |")
        rr, rl = mr["reclassified"], ml["reclassified"]
        L.append(f"| headline says plain Remote, labeled region-locked (n={rl['headline_open_but_locked']}) | "
                 f"flagged restricted / exact places right | {rr['flagged_restricted']} / {rr['correct_places']} | "
                 f"{rl['flagged_restricted']} / {rl['correct_places']} |")
        if "by_split" in ml:
            t, tr = ml["by_split"]["test"], mr["by_split"]["test"]
            L += ["", f"Test half only (n={t['n']}, never used for tuning): rules / rules + LLM: work_mode "
                  f"{_f(tr['work_mode']['accuracy'])} / {_f(t['work_mode']['accuracy'])}, scope {_f(tr['scope']['accuracy'])} / "
                  f"{_f(t['scope']['accuracy'])}, countries F1 {_f(tr['countries']['f1'])} / {_f(t['countries']['f1'])}, "
                  f"where-from exact {_f(tr['eligibility_exact'])} / {_f(t['eligibility_exact'])}."]
        L += ["", f"### Misses (rules + LLM): {len(ev_l['misses'])} of 200 postings have at least one field wrong", ""]
        for m in ev_l["misses"]:
            d = "; ".join(f"{k}: label {v['label']} / got {v['pred']}" for k, v in m["diff"].items())
            L.append(f"- [{m['title'][:60]}]({m['url']}) ({m['method']}): {d}" + (f". Note: {m['note']}" if m["note"] else ""))
        L.append("")
    if summ:
        c = summ["per_1k_postings"]
        e = summ["extractor"]
        cold = _load(snapshot / "cold_run.json")
        L += ["## Cost", "",
              f"- {summ['postings']:,} postings; the LLM was needed for {e['llm_needed']:,} of them "
              f"({e['answered']:,} answered, {e['llm_needed'] - e['answered']} fell back to rules)."]
        if cold:
            L.append(f"- Cold run: {cold['llm_called']:,} model calls in {cold['wall_seconds'] / 60:.0f} minutes wall clock "
                     f"({cold['llm_called'] / cold['wall_seconds']:.2f} calls/s, 3 in flight, on a local MLX server "
                     f"shared with other jobs).")
        L += [f"- Per 1,000 postings: {c['llm_calls']:.0f} LLM calls, about {c['prompt_tokens']:,} prompt + "
              f"{c['completion_tokens']:,} completion tokens. Dollar cost: $0, the model (Qwen2.5-7B-Instruct "
              f"4-bit) runs locally and nothing is hosted.", ""]
    text = "\n".join(L) + "\n"
    (reports / "REPORT.md").write_text(text)
    return str(reports / "REPORT.md")
