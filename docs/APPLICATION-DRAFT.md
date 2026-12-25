# Application draft: Matcha.fm, founding full-stack engineer

Draft for Rishi to edit and send himself (matcha.fm/apply/fse). Nothing here has been sent or
submitted. Every number is from the 2026-12-25 run in this repo (README, reports/REPORT.md).

## Hook (one line, for the first sentence or a subject)

I built a remote-eligibility checker over 1,560 live Ashby, Greenhouse, Lever and HN postings that
flags "Remote" roles that are really region-locked or closed, with a 200-posting labeled eval you
can rerun, and I'd love to show you the misses it caught.

## Note

Hi,

I saw your HN post and the line "fully remote anywhere in the world", and it made me curious how
many "remote" jobs actually mean that. So I built a small checker, with Claude Code doing a lot of
the typing: github.com/rishi-sangare/remote-truth

It pulls live postings from 209 public Greenhouse, Lever and Ashby boards plus the December Who's
Hiring thread (1,560 postings), reads where each one can really be done from, and flags the ones
whose headline says remote while the text says otherwise. Of 1,513 remote roles, 646 only hire in
the US. Sourcegraph's "Remote" role says it hires almost anywhere in the world and then requires
the US. Rules go first and a local 7B model only reads the postings rules can't settle, so it's $0
per 1,000 postings and about 745 model calls.

The part I care about most is the eval. 200 hand-labeled postings, split in half, tuned on one half
only. On the other half: countries F1 0.95, scope accuracy 0.91. Conflict detection is the weak
spot, about half its flags are right, and the README says so. CI reruns the eval on a frozen
snapshot and goes red when a prompt edit pushes a field under its floor (there's a PR showing that).
Fun detail: the first version got your own HN post wrong. "REMOTE (Worldwide: US / Canada / Europe
/ UK / LATAM)" came out US-only because I split on slashes inside the parentheses. Fixed now.

Why me for this: at my current job I've built LLM candidate-job matching over a large recruiting
database. Elasticsearch with a Japanese analyzer for retrieval, an LLM reranker on top, and cost
tracked per search (about $0.008). When I tested the reranker I first got +30% recall, didn't
believe it, and the holdout said +12.9%. That's the habit I'd bring to matching people to jobs.
I also built a Chrome extension for recruiters that has 400+ installs, so I've shipped to real
users who complain when the data is wrong.

Would love 20 minutes to walk through the misses it caught.

Rishi

## Notes for Rishi (delete before sending)

- The README credits Claude for the code and the hand labels. The note above says "with Claude Code
  doing a lot of the typing" so the two match. Change the wording if you want, but keep them
  consistent.
- The numbers are from one crawl. If you re-run `uv run remote-truth crawl` and `run` before
  sending, update them from `reports/REPORT.md`.
- No client or employer names are used. "A large recruiting database" and "a Chrome extension
  for recruiters" stand in for them.
