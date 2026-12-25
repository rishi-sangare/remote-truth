"""Command line: crawl, extract, eval, recheck, digest, report."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="remote-truth")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("crawl", help="crawl boards + HN into a snapshot folder")
    c.add_argument("--out", default=str(DATA / "snapshot"))
    c.add_argument("--cap", type=int, default=14)
    c.add_argument("--no-cache", action="store_true")
    c.add_argument("--no-jsonld", action="store_true")
    e = sub.add_parser("eval", help="score the extractor on the hand-labeled eval set")
    e.add_argument("--mode", choices=["rules", "llm"], default="llm")
    e.add_argument("--offline", action="store_true", help="use cached LLM answers only, never call the model")
    e.add_argument("--floors", default=None, help="YAML of metric floors; exit 1 if any is missed")
    e.add_argument("--out", default=None)
    r = sub.add_parser("run", help="extract the whole snapshot (rules + LLM), conflicts, stale flags")
    r.add_argument("--snapshot", default=str(DATA / "snapshot"))
    r.add_argument("--no-llm", action="store_true")
    r.add_argument("--offline", action="store_true")
    rc = sub.add_parser("recheck", help="re-fetch boards and confirm which snapshot postings closed")
    rc.add_argument("--snapshot", default=str(DATA / "snapshot"))
    d = sub.add_parser("digest", help="write the sample digest email for the Spain persona")
    d.add_argument("--snapshot", default=str(DATA / "snapshot"))
    d.add_argument("--out", default=str(ROOT / "reports" / "digest-maria-spain.txt"))
    rp = sub.add_parser("report", help="write reports/REPORT.md from the run, recheck and eval outputs")
    rp.add_argument("--snapshot", default=str(DATA / "snapshot"))
    sub.add_parser("llm-misses", help="how many eval postings need an LLM answer that is not cached")
    a = ap.parse_args(argv)
    if a.cmd == "crawl":
        from .crawl import crawl
        stats = crawl(Path(a.out), DATA / "boards.json", DATA / "raw", per_board_cap=a.cap,
                      use_cache=not a.no_cache, jsonld=not a.no_jsonld)
        print(json.dumps(stats, indent=2))
    elif a.cmd == "eval":
        return run_eval(a)
    elif a.cmd == "llm-misses":
        from .evaluate import load_jsonl
        from .evidence import location_evidence
        from .extract import llm_input, needs_llm
        from .llm import Cache
        cache = Cache()
        n = 0
        for p in load_jsonl(DATA / "eval" / "postings.jsonl"):
            ev = location_evidence(p.get("description", ""))
            if needs_llm(ev) and not cache.get(llm_input(p, ev)):
                n += 1
        print(n)
    elif a.cmd == "run":
        from .extract import Extractor
        from .pipeline import run
        summary = run(Path(a.snapshot), Extractor(use_llm=not a.no_llm, offline=a.offline))
        print(json.dumps(summary, indent=2))
    elif a.cmd == "recheck":
        from .recheck import recheck
        res = recheck(Path(a.snapshot))
        print(json.dumps({k: v for k, v in res.items() if k not in ("gone", "hn_closed")}, indent=2))
    elif a.cmd == "digest":
        from .digest import build
        Path(a.out).parent.mkdir(exist_ok=True)
        print(json.dumps(build(Path(a.snapshot) / "extracted.jsonl", Path(a.out)), indent=2))
    elif a.cmd == "report":
        from .report import write_report
        print(write_report(Path(a.snapshot), ROOT / "reports"))


def fmt(x):
    return "  -  " if x is None else f"{x:.3f}"


def table(res: dict) -> str:
    from .evaluate import BOOLS, CATEGORICAL, SETS
    lines = ["| field | metric | value |", "|---|---|---|"]
    for f in CATEGORICAL:
        lines.append(f"| {f} | accuracy | {fmt(res[f]['accuracy'])} |")
        for c, m in res[f]["per_class"].items():
            lines.append(f"| {f} = {c} (n={m['support']}) | P / R | {fmt(m['precision'])} / {fmt(m['recall'])} |")
    for f in SETS:
        m = res[f]
        lines.append(f"| {f} (micro) | P / R / F1 | {fmt(m['precision'])} / {fmt(m['recall'])} / {fmt(m['f1'])} |")
        lines.append(f"| {f} | exact match | {fmt(m['exact_match'])} |")
    for f in BOOLS:
        m = res[f]
        lines.append(f"| {f} (n={m['support']}) | P / R / F1 | {fmt(m['precision'])} / {fmt(m['recall'])} / {fmt(m['f1'])} |")
    lines.append(f"| where-from (scope + countries + regions) | exact match | {fmt(res['eligibility_exact'])} |")
    lines.append(f"| says remote/open, actually region-locked | caught | {res['reclassified_region_locked']} of {res['conflict']['support']} labeled conflicts |")
    return "\n".join(lines)


def get_metric(res: dict, path: str):
    cur = res
    for k in path.split("."):
        cur = cur[k]
    return cur


def run_eval(a) -> int:
    import yaml
    from .evaluate import load_jsonl, misses, predict, score
    from .extract import Extractor
    postings = load_jsonl(DATA / "eval" / "postings.jsonl")
    labels = load_jsonl(DATA / "eval" / "labels.jsonl")
    ex = Extractor(use_llm=a.mode == "llm", offline=a.offline)
    if a.mode == "llm" and not a.offline and not ex.client.available():
        print(f"LLM endpoint {ex.client.base_url} is not answering", file=sys.stderr)
        return 2
    ex.warm(postings, log=lambda m: print(m, file=sys.stderr, flush=True))
    preds = predict(postings, ex)
    res = score(labels, preds)
    from .evaluate import split_of
    res["by_split"] = {h: score([l for l in labels if split_of(l["id"]) == h], preds) for h in ("dev", "test")}
    res["extractor"] = ex.stats
    from .llm import LOGICAL_MODEL, prompt_hash
    res["prompt_hash"], res["model"], res["mode"] = prompt_hash(), LOGICAL_MODEL, a.mode
    print(table(res))
    s = ex.stats
    print(f"\nLLM: needed {s['llm_needed']}/{s['postings']}, cached {s['llm_cached']}, called {s['llm_called']}, "
          f"failed {s['llm_failed']}, prompt hash {res['prompt_hash']}")
    for h, r in res["by_split"].items():
        print(f"{h} half (n={r['n']}): work_mode {fmt(r['work_mode']['accuracy'])}, scope {fmt(r['scope']['accuracy'])}, "
              f"countries F1 {fmt(r['countries']['f1'])}, regions F1 {fmt(r['regions']['f1'])}, "
              f"conflict P/R {fmt(r['conflict']['precision'])}/{fmt(r['conflict']['recall'])}, "
              f"where-from exact {fmt(r['eligibility_exact'])}")
    out = Path(a.out) if a.out else ROOT / "reports" / f"eval_{a.mode}.json"
    out.parent.mkdir(exist_ok=True)
    by_id = {p["id"]: p for p in postings}
    out.write_text(json.dumps({"metrics": res, "misses": misses(labels, preds, by_id),
                               "predictions": preds}, indent=1, ensure_ascii=False))
    if a.floors:
        floors = yaml.safe_load(Path(a.floors).read_text())
        failed = []
        for path, floor in floors.items():
            v = get_metric(res, path)
            ok = v is not None and v >= floor
            print(f"floor {path} >= {floor}: {fmt(v)} {'ok' if ok else 'FAIL'}")
            if not ok:
                failed.append(path)
        if s["llm_failed"]:
            print(f"{s['llm_failed']} LLM calls failed")
            failed.append("llm_failed")
        if failed:
            print("EVAL BELOW FLOOR: " + ", ".join(failed))
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
