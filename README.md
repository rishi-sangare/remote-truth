# remote-truth

Where can a "remote" job really be done from, and is it still open?

`remote-truth` crawls live postings from the public Greenhouse, Lever and Ashby job-board APIs and
the latest HN "Who is hiring?" thread. For each posting it works out:

- work mode (remote / hybrid / onsite), and for remote roles where from: countries, regions,
  time-zone overlap, visa sponsorship, contractor/EOR hiring;
- **conflicts**: the headline says "Remote" or "anywhere", but the posting (its ATS location list,
  JSON-LD, or its own sentences) limits it to a country, a region or office days;
- **stale or closed** postings: past `validThrough`, posted more than 60 days ago, closed on HN, or
  gone from the board when re-checked.

Then it writes a report and one sample digest email (to a file, never sent) for a test persona:
Maria, a backend engineer in Spain who wants remote roles she can actually take.

Who did what: Claude (Anthropic's model) wrote this code and hand-labeled the eval set, working
for Rishi Sangare. "I" in this README is Claude.

Everything here comes from one run on 2026-12-25. Numbers below are copied from files in
`reports/` and `data/snapshot/`, produced by the commands at the end.

## Results

From the crawl on 2026-12-25 (17:11-17:15 UTC) and the run after it
([reports/REPORT.md](reports/REPORT.md) has the rest):

| | |
|---|---|
| Job boards that answered | 209 (Greenhouse, Lever, Ashby), listing 15,579 jobs |
| Postings in the corpus | **1,560**: 622 Greenhouse, 684 Ashby, 127 Lever, 127 from the HN December 2026 thread |
| Unique after dedupe | 1,477 (83 same-title repeats on one board) |
| Remote by the extractor | 1,513 (hybrid 44, onsite 3) |
| Remote roles limited to named countries or regions | 1,326 (88%) |
| Remote roles that are US-only | **646 (43%)** |
| Remote roles open worldwide | 73 (5%) |
| Remote roles that never say where from | 114 |
| Headline says open remote, posting restricts it | 128 flagged: 83 region-locked, 45 need office days (see the conflict precision below before trusting these) |
| Stale flags | 619 posted more than 60 days ago; 3 HN posts edited to say closed |
| Re-check of every board about 80 minutes after the crawl | 0 of 1,433 ATS postings gone (closed-page detection was checked on dead URLs: Ashby and Lever 404, Greenhouse 302 to `?error=true`) |
| LLM use | needed for 1,162 of 1,560 postings (745 per 1,000); 1 fell back to rules |
| Cost per 1,000 postings | about 677k prompt + 29k completion tokens, **$0** (local model); the cold run made 1,011 calls in 19 minutes with 3 in flight |

Five "says remote, actually US-only" catches, each checked by hand against the posting:

| company | role | location field | the posting says |
|---|---|---|---|
| Sourcegraph | Strategic Account Director - US | Remote | "While we are an all-remote company and hire almost anywhere in the world, we do require successful candidates to be located in the United States." |
| SpruceID | Senior/Staff Forward-Deployed Engineer (Mobile) | REMOTE | "This is a fully remote role open to candidates based in the United States." |
| Oscilar | Engineering Manager - AI Agents | Remote | "Oscilar is seeking a US-based Manager of AI Agents..." |
| Turquoise Health | Senior Design Engineer | Remote | "For this role, we are seeking US-based candidates." and "requires current authorization to work in the United States" |
| Checkly (HN) | Support Engineer | REMOTE (post header) | "Support Engineer (DevTools & AI Reliability) - remote US, Eastern time zone" |

Not everything it flags is right. I checked the 12 conflicts the report lists: 6 right, 2 right that
the job is restricted but with the wrong places, 4 wrong. The wrong ones are mostly "you'll work US
hours" read as "must live in the US", and a preference ("ideally Paris") read as a rule.

One miss worth telling: the first version marked Matcha's own HN post,
"REMOTE (Worldwide: US / Canada / Europe / UK / LATAM)", as US-only. The location splitter cut the
string at every " / ", even inside the parentheses, and kept only the first piece. It now keeps
parenthesised lists together and treats an explicit "Worldwide:" list as worldwide; that post now
comes out worldwide with US + EMEA hours overlap.

The sample digest for Maria (Spain) is [reports/digest-maria-spain.txt](reports/digest-maria-spain.txt):
5 roles she can take, and 63 engineering roles dropped because they only hire in the US.

## What is hand-labeled and what is LLM-extracted

- **Hand-labeled:** the 200 postings in `data/eval/labels.jsonl`. I (Claude, building this for
  Rishi) labeled them one by one from a view that showed the ATS fields and every sentence matching a
  wide keyword net, never the extractor's output. They are not full reads of every posting, and they
  were labeled by one annotator with no second pass, so treat them as careful but not gold. Method and
  field definitions: [docs/LABELING.md](docs/LABELING.md).
- **Rules:** ATS location strings, workplace-type fields, JSON-LD, and sentence patterns
  (`src/remote_truth/rules.py`, `geo.py`). Rules answer every posting.
- **LLM-extracted:** postings whose sentences say something about location that rules can't settle
  go to a local model (Qwen2.5-7B-Instruct, 4-bit, through MLX on a Mac; the same model through
  Ollama on the CI runner). No API keys, no paid service. The prompt is
  [prompts/extract.md](prompts/extract.md).
- **Checked after the LLM:** the model's answer goes through `merge()` in `extract.py`: places the
  posting never names are dropped, a region that is just the parent of a listed country is dropped,
  time zones are kept only if the text mentions hours or zones, a vague "we're a hybrid company" line
  doesn't overrule a remote ATS field, and structured ATS / JSON-LD restrictions are always kept.

## Eval

200 hand-labeled postings (65 Greenhouse, 65 Ashby, 35 Lever, 35 HN; at most 3 per board), frozen
in `data/eval/`. Run it with `uv run remote-truth eval --mode llm`.

How the numbers were made, honestly:

1. **v1** rules and prompt were written before any label existed. Their scores on all 200 are kept
   in `reports/eval_*_v1.json`.
2. I then split the 200 into fixed halves by hash (`split_of()` in `evaluate.py`): **dev** (84) and
   **test** (116). I read misses on the dev half only and changed rules, the prompt and the
   post-LLM checks to fix them. The test half was scored but its misses were not used.
3. **v2** is what's in the repo now. The test-half column is the one to trust; the all-200 column
   is mixed (dev was tuned on).

Scores on the test half (116 postings never used for tuning), plus v2 on all 200 for reference
(P = precision, R = recall):

| field | metric | v1 rules | v1 rules + LLM | v2 rules | **v2 rules + LLM** | v2 rules + LLM, all 200 |
|---|---|---|---|---|---|---|
| work mode | accuracy | 0.86 | 0.88 | 0.89 | **0.94** | 0.95 |
| scope (worldwide / restricted / unspecified) | accuracy | 0.86 | 0.87 | 0.86 | **0.91** | 0.93 |
| countries | F1 | 0.82 | 0.91 | 0.83 | **0.95** | 0.94 |
| regions | F1 | 0.79 | 0.28 | 0.79 | **0.83** | 0.88 |
| time-zone bands | F1 | 0.86 | 0.52 | 0.86 | **0.67** | 0.73 |
| contractor / EOR | F1 | 0.71 | 0.71 | 0.84 | **0.84** | 0.90 |
| conflict | P / R | 0.21 / 0.33 | 0.25 / 0.67 | 0.40 / 0.50 | **0.50 / 0.42** | 0.50 / 0.40 |
| where-from (scope + countries + regions all right) | exact | 0.75 | 0.48 | 0.75 | **0.83** | 0.85 |

The eval has 15 labeled conflicts (12 in the test half), so conflict numbers move a lot with one
posting. Per-class numbers, visa and the full miss list are in [reports/REPORT.md](reports/REPORT.md).

The brief asked for a count of "remote" roles correctly reclassified as region-locked. On the eval:
12 postings have a headline that says plain "Remote" (or "anywhere") with no place and are labeled
region-locked. v2 rules + LLM marks 6 of them restricted and gets the exact allowed places right for
4 (rules alone: 4 and 2). That is the weakest number here. I wrote this metric after the v2 freeze
and looked at those 12 (11 are test-half) once; I did not change code after that.

What this says:

- The LLM's real win is reading restrictions that only live in the text ("Remote" in the location
  field, "must be based in the US" in paragraph six): on all 200, countries recall goes from 0.79
  (rules only) to 0.94.
- v1 LLM output used straight was worse than rules on several fields (test half: regions F1 0.28,
  where-from exact 0.48): it listed parent regions, office countries and places nobody mentioned. Most of the
  v1 -> v2 gain came from the checks after the LLM, not from the prompt.
- Conflict detection is the weak spot: 15 labeled conflicts, and v2 finds 6 of them with half its
  flags right. Rules alone are about as good. The v1 LLM caught more (11 of 15 on all 200) but flagged more
  than three wrong ones for every right one.
- Time zones: rules alone beat rules + LLM (test F1 0.86 vs 0.67). The model adds bands the posting
  doesn't ask for (precision 0.59 on all 200). A product should take the rules answer for this
  field; I left it as is so v2 stays the version that was frozen.

Every miss, with the posting's sentences, is listed in [reports/REPORT.md](reports/REPORT.md) and
`reports/eval_llm.json`.

## CI gate

`.github/workflows/eval-gate.yml` runs the unit tests, then the eval on the frozen 200 postings,
and fails if any metric drops below [eval/floors.yaml](eval/floors.yaml).

LLM answers are cached in `data/llm_cache.jsonl`, keyed by model, prompt hash and input. If the
prompt is unchanged, CI replays the cached answers (fast, deterministic). If the prompt or the
evidence picker changed, the keys don't match, so CI starts Ollama with `qwen2.5:7b` on the runner
and recomputes those answers on CPU (slow: expect tens of minutes).

What I checked before relying on it: I tried four "bad" prompt edits on the local model against the
200 postings.

| edit | effect |
|---|---|
| "Treat a plain Remote location as worldwide." | nothing: the post-LLM checks restore the restriction from the ATS fields and text |
| "Take countries from the ATS location field only." | nothing: the 7B model kept reading the sentences anyway |
| "'based in' and 'eligible to work in' are preferences, not restrictions." | scope -0.005, countries F1 about the same |
| "Fill tz_bands with the band of every country you listed." | time-zone F1 0.73 -> 0.57, precision 0.59 -> 0.43: below the floors, red |

So the checks after the LLM make the gate deaf to edits on fields they own, which is good for
users and means the floors that matter are on what only the model decides (time zones, and the
text-only places). The demo PR uses the last edit:
[PR #1](https://github.com/rishi-sangare/remote-truth/pull/1).

- Commit 1 (the edit): CI recomputed all 143 answers on the runner's CPU with Ollama (about 55
  minutes) and went **red**: time-zone F1 0.642 under the 0.65 floor. Precision was 0.515, just
  over its 0.50 floor. So on Ollama the drop was smaller than on MLX locally, and the margin that
  caught it is thin. Every other field on the runner was close to the local numbers (work mode
  0.950, scope 0.930, countries F1 0.942), which is some evidence the two backends agree.
- Commit 2 (the revert): prompt hash matches the cache again, eval replays it, **green**.

## Run it

```bash
uv sync
uv run remote-truth crawl           # ~6 min with a cold cache: 1 request/s per host
uv run remote-truth run             # rules + LLM over the snapshot
uv run remote-truth recheck         # re-fetch boards, confirm closed postings
uv run remote-truth digest          # reports/digest-maria-spain.txt
uv run remote-truth report          # reports/REPORT.md
uv run remote-truth eval --mode llm --floors eval/floors.yaml
uv run pytest
```

The LLM client talks to any OpenAI-compatible endpoint: `LLM_BASE_URL` (default
`http://127.0.0.1:8100/v1`), `LLM_MODEL`. Locally that was
`uvx --from mlx-lm mlx_lm.server --model mlx-community/Qwen2.5-7B-Instruct-4bit --port 8100`.

The crawl uses only public, unauthenticated board APIs and the HN Firebase API, at one request per
second per host, with a User-Agent that says what it is. The raw responses are cached in `data/raw/`
(not committed). The snapshot that everything above was computed from is committed as
`data/snapshot/postings.jsonl.gz`. Email addresses in posting text are replaced with `[email]`.

## Limits

- The corpus is not a random sample of remote jobs. Boards were found by probing about 500 likely
  company slugs plus the boards linked from the HN thread, and at most 14 remote-ish jobs were kept
  per board.
- JSON-LD: only Lever job pages had JobPosting JSON-LD, and none had
  `applicantLocationRequirements` or `jobLocationType`. Ashby and Greenhouse pages render client
  side. So the "JSON-LD says otherwise" path is built and tested but found nothing in this run.
- Labels come from one annotator (an LLM, me) reading keyword-matched sentences, not whole postings.
- The eval oversamples HN and Lever compared to the corpus, so its numbers are not corpus-weighted.
- Dedupe is simple: same board and same normalized title. It does not catch one job posted on two
  different boards.
