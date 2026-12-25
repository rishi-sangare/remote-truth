# How the eval set was labeled

The 200 postings in `data/eval/postings.jsonl` were picked by `scripts/pick_eval.py` from the
2026-12-25 snapshot: stratified by source (65 Greenhouse, 65 Ashby, 35 Lever, 35 HN), at most 3 per
board, in sha1 order. HN and Lever are oversampled compared with the corpus, so the eval numbers are
not corpus-weighted.

The labels in `data/eval/labels.jsonl` were written by hand (by Claude, working for Rishi, one
posting at a time) from `scripts/label_view.py`: the ATS fields plus every sentence of the posting
that matches a wide keyword net (remote, based in, reside, time zone, sponsor, visa, hybrid, office,
contractor, countries...). For HN posts the whole post was shown. The view never showed what the
extractor predicted. They are not full-text reads of every posting, so a restriction hidden in a
sentence the net does not catch would be missed by both the labels and the extractor.

## Fields

- `work_mode`: `remote` if the job can be done fully remote from at least one allowed place
  ("remote in the US or hybrid in NYC" is remote). `hybrid` if everyone must do regular office days.
  `onsite` if it is office-based.
- `scope`: `worldwide` only if the posting says anywhere / worldwide / any country and nothing
  restricts it. `restricted` if any country or region limit applies (always for hybrid and onsite).
  `unspecified` if it says remote and never says where from.
- `countries`: ISO codes where the candidate may live/work for this job. Cities and states map to
  their country. Never the HQ, office list, customer markets or "our team spans 30 countries". A
  preference ("we prefer candidates in X") is not a restriction. Location-based salary bands are not
  restrictions. For hybrid/onsite roles, the office countries.
- `regions`: only regions the posting names as allowed (EUROPE, EMEA, NORTH_AMERICA, LATAM,
  AMERICAS, APAC, AFRICA). Regions are not expanded into countries.
- `tz_bands`: AMERICAS / EMEA / APAC when working hours or overlap in a zone are asked for
  (US zones and UTC-3..-10 are AMERICAS, GMT/CET/UTC-1..+4 EMEA, IST/SGT/AEST/UTC+5..+13 APAC).
- `visa`: `no_sponsorship` (says it can't sponsor, or that you must already have the right to work),
  `sponsors`, or `unspecified`.
- `contractor_or_eor`: the posting says the role is a contract / independent contractor / B2B
  contract, or that hiring in some countries goes through an employer of record.
- `conflict`: what a job seeker sees first says the job is open remote with no place, while the
  posting restricts countries or regions. "What they see first" is the primary ATS location field
  together with the title (or the HN header): it counts when it reads "Remote", "Anywhere",
  "Worldwide" or "Global" and names no place anywhere in it. A sentence that says this job can be
  done from anywhere also counts. Company boilerplate ("we hire globally", "our team spans 40
  countries") does not. Also a conflict: the ATS fields or the header say remote, but everyone
  must do regular office days. The reverse case (fields say UK, text says "anywhere in the world")
  is not a conflict: the job is more open than it looks, not less.

Hard calls are written in the label's `note`.
