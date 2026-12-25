# 90-second demo

Screen recording, terminal on the left, browser on the right. Voice in plain words. Every number
below is from the 2026-12-25 run (README, reports/REPORT.md). Times are rough.

**0:00-0:10. The problem.**
Show a job board listing that says just "Remote" (Sourcegraph, Strategic Account Director).
Say: "If you're in Spain, 'Remote' on a job board doesn't tell you much. This one says remote. Scroll
down." Highlight: "we do require successful candidates to be located in the United States."

**0:10-0:25. What I built.**
Terminal: `uv run remote-truth crawl` (show the cached run finishing), then `cat data/snapshot/stats.json`.
Say: "It pulls live postings from the public Greenhouse, Lever and Ashby APIs plus the December HN
Who's Hiring thread. 209 boards, 1,560 remote-ish postings. Rules first, then a local 7B model only
for postings where the text says something rules can't settle. No API key, zero dollars."

**0:25-0:45. What it found.**
Open reports/REPORT.md, the "What the postings say" section.
Say: "Of 1,513 remote roles, 646 only hire in the US. That's 43 percent." Then the README table of five
catches: Sourcegraph, SpruceID, Oscilar, Turquoise Health, Checkly. "Each one says remote up top and
US-only in the text."

**0:45-1:00. Maria's digest.**
`cat reports/digest-maria-spain.txt`.
Say: "This is the email Maria in Spain would get. 63 engineering roles dropped because they're
US-only, five she can actually take, and each line says why. It's a file, nothing gets sent."

**1:00-1:20. Can you trust it.**
`uv run remote-truth eval --mode llm --offline` and show the table.
Say: "200 postings labeled by hand, split in half. I only tuned on one half. On the other half:
countries F1 0.95, scope 0.91. Conflict detection is the weak part, about half its flags are right,
and the report lists every miss." Optional: "It even got Matcha's own HN post wrong at first, the
slash-separated 'Worldwide: US / Canada / Europe' list. That's fixed and in the README."

**1:20-1:30. The gate.**
Show the PR with the bad prompt edit: red check. Then the revert commit: green.
Say: "CI reruns the eval on a frozen snapshot. A prompt edit that makes the model guess time zones
drops below the floor and the build goes red. Revert, green. That's it."

Things to have open before recording: the Sourcegraph posting, README, REPORT.md, the digest file,
the PR page with both runs.
