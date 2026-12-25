# remote-truth report

## Crawl

- Crawled 2026-12-25T17:15:21Z: 209 public job boards answered (Greenhouse, Lever, Ashby), 15,579 jobs listed on them.
- Kept the remote-ish ones, at most 14 per board, plus 127 of the 224 top-level posts in "Ask HN: Who is hiring? (December 2026)" that mention remote work.
- Corpus: **1,560 postings** (greenhouse 622, lever 127, ashby 684, hn 127).
- JSON-LD JobPosting found on 127 Lever job pages. None of them had `applicantLocationRequirements` or `jobLocationType`; the conflict detector uses them when present.

## What the postings say

- 1,477 unique after folding 83 same-title repeats on one board (one job posted in several locations). 13 HN posts link to a board that is also in the crawl.
- Work mode: remote 1513, hybrid 44, onsite 3.
- Of the 1,513 remote roles: 1,326 are limited to named countries or regions (88%), 73 are open worldwide (5%), 114 never say where from.
- 646 remote roles are US-only (43% of remote).
- 136 ask for hours in a time-zone band; 147 mention contract or EOR hiring; visa: unspecified 1414, no_sponsorship 111, sponsors 35.

## Conflicts: says remote, is not

128 postings (8%) have a headline that says open remote while the posting itself restricts it: 83 are region-locked, 45 need regular office days.

| company | title | headline says | actually | why |
|---|---|---|---|---|
| Checkly | [https://www.checklyhq.com](https://news.ycombinator.com/item?id=50717885) | REMOTE | US | "Support Engineer (DevTools & AI Reliability) - remote US, Eastern time zone" |
| Springshare | [AI/ML Developer](https://news.ycombinator.com/item?id=50737649) | Remote | US | "Must overlap with US Eastern timezone for at least 6 hrs a day" |
| Canonical | [Engineering Manager - Web](https://job-boards.greenhouse.io/canonical/jobs/4754075) | Home based - Worldwide | EMEA | "Location : This role will be based remotely in the EMEA region." |
| Cloudflare | [Senior Customer Engineer - Montreal, QC](https://boards.greenhouse.io/cloudflare/jobs/8335624?gh_jid=8335624) | Distributed | CA | "Available Locations: Montreal, QC" |
| Mozilla | [Strategic Account Manager, Firefox Enterprise](https://job-boards.greenhouse.io/mozilla/jobs/8142161) | Remote | FR, US | "Must be willing and able to travel within France as needed for the role, with a preference for candidates located in the Paris metro area" |
| Sourcegraph | [Strategic Account Director - US [IC6]](https://job-boards.greenhouse.io/sourcegraph91/jobs/6237971004) | Remote | US | "🌎 While we are an all-remote company and hire almost anywhere in the world, we do require successful candidates to be located in the United " |
| Storyblok | [Senior Legal Counsel - Europe (m/w/d)](https://www.storyblok.com/job?gh_jid=4958157101) | Remote | EMEA | "The primary focus of this role is leading SaaS sales contract negotiations—drafting, redlining, and closing enterprise agreements that enabl" |
| Wikimedia Foundation | [Communications Lead, Wikimedia Enterprise (Contrac](https://job-boards.greenhouse.io/wikimedia/jobs/8248898) | Remote | BR, CA, CH, CO, DE, ES, FR, GB, GH, ID, IN, IT, KE, MA, MX, NL, PL, SG, ZA | "Countries: Brazil, Canada, Colombia, France, Germany, Ghana, India, Indonesia, Italy, Kenya*, Mexico, Morocco, Netherlands, Poland, Singapor" |
| coderabbit | [Head of Marketing Operations](https://jobs.ashbyhq.com/coderabbit/e37e07d3-5a1b-479e-8832-e2bab665e779) | Hybrid/Remote | US | "Location: Open to Remote USA, but San Francisco, CA is preferred (hybrid)" |
| elevenlabs | [Full-Stack Engineer - ElevenCreative Enterprise](https://jobs.ashbyhq.com/ElevenLabs/34dbe44c-9815-40b2-81f4-91c607fd84b2) | Remote | CH, GB, NL, EUROPE | "This role is remote-first, so it can be executed from anywhere between the US East Coast and Europe, with the ability to operate in European" |
| harvey | [CX Specialist](https://jobs.ashbyhq.com/harvey/baca08b9-a1e0-4123-b4c8-0009120b7bb4) | Remote | AU, GB, US | "Structured hybrid working arrangement: 3 days in office, 2 days working from home for SF, New York, Sydney and London hires" |
| kit | [Brand Marketing Manager](https://jobs.ashbyhq.com/kit/b7525bff-edb9-4f3e-b6cf-1919c0bcf8a6) | Remote | US | "We're looking for someone who can work US hours, ideally Eastern or Central, since most of our events, vendors, and creator partners are US-" |

## Stale and closed

- Posted more than 60 days ago: 619. Deadline or validThrough already passed: 0. HN posts that now say closed: 3.
- Recheck at 2026-12-25T18:36:23Z (crawl was 2026-12-25T17:15:21Z): 0 of 1,433 ATS postings were gone from their board; 0 of those confirmed closed on their own page (404, or Greenhouse's redirect to `?error=true`). HN posts deleted or marked closed since: 3.

## Eval: 200 hand-labeled postings

Labels are hand-written (see docs/LABELING.md). "Rules" is the deterministic extractor alone; "rules + LLM" sends the location sentences of the postings that need it to a local Qwen2.5-7B-Instruct (4-bit) and keeps structured ATS restrictions on top. The LLM was called for 143 of 200.

| field | metric | rules | rules + LLM |
|---|---|---|---|
| work_mode | accuracy | 0.91 | 0.95 |
| scope | accuracy | 0.89 | 0.93 |
| visa | accuracy | 0.94 | 0.94 |
| scope = worldwide (n=15) | P / R | 1.00 / 0.47 | 1.00 / 0.67 |
| scope = restricted (n=178) | P / R | 0.94 / 0.94 | 0.97 / 0.96 |
| work_mode = hybrid (n=8) | P / R | 0.27 / 0.38 | 0.50 / 0.38 |
| visa = no_sponsorship (n=27) | P / R | 0.89 / 0.59 | 0.89 / 0.59 |
| countries | P / R / F1 (micro) | 0.92 / 0.79 / 0.85 | 0.95 / 0.94 / 0.94 |
| regions | P / R / F1 (micro) | 0.75 / 0.96 / 0.84 | 0.86 / 0.89 / 0.88 |
| tz_bands | P / R / F1 (micro) | 0.88 / 0.70 / 0.78 | 0.59 / 0.95 / 0.73 |
| contractor_or_eor (n=20) | P / R / F1 | 0.90 / 0.90 / 0.90 | 0.90 / 0.90 / 0.90 |
| conflict (n=15) | P / R / F1 | 0.39 / 0.47 / 0.42 | 0.50 / 0.40 / 0.44 |
| where-from (scope + countries + regions) | exact match | 0.78 | 0.85 |
| headline says plain Remote, labeled region-locked (n=12) | flagged restricted / exact places right | 4 / 2 | 6 / 4 |

Test half only (n=116, never used for tuning): rules / rules + LLM: work_mode 0.89 / 0.94, scope 0.86 / 0.91, countries F1 0.83 / 0.95, where-from exact 0.75 / 0.83.

### Misses (rules + LLM): 57 of 200 postings have at least one field wrong

- [](https://news.ycombinator.com/item?id=50752398) (rules+llm): visa: label no_sponsorship / got unspecified; contractor_or_eor: label True / got False. Note: HN post with several roles; USA only, must have US work authorization; one 3-month engagement
- [Forward Deployed Engineer](https://jobs.ashbyhq.com/Neon/244b2337-7b43-4be7-9ef1-f7659ba7b0af) (rules): regions: label [] / got ['APAC']. Note: "Asia
- [Staff Machine Learning Engineer, Ads](https://job-boards.greenhouse.io/reddit/jobs/8477534) (rules+llm): contractor_or_eor: label False / got True
- [Manager, Technical Enablement](https://www.fivetran.com/careers/job?gh_jid=8214600003) (rules+llm): regions: label [] / got ['AMERICAS']. Note: AMER is the parent of Texas, not an allowance
- [Research Advisor - Human Frontier Collective](https://job-boards.greenhouse.io/scaleai/jobs/4693078005) (rules): scope: label restricted / got unspecified; countries: label ['US'] / got []. Note: part-time contract
- [Account Executive, Enterprise - Atlanta  ](https://jobs.ashbyhq.com/coderabbit/4fcfb7bd-6089-4335-8099-de493f607876) (rules): scope: label restricted / got unspecified; conflict: label True / got False; countries: label ['US'] / got []. Note: location says bare "remote", title says Atlanta territory
- [Director/VP of Product Marketing](https://jobs.ashbyhq.com/runway-ml/0de946b6-757b-48b1-a0a7-694db51c7eb1) (rules): scope: label worldwide / got unspecified. Note: prefers NYC/SF but "open to hiring around the world"
- [Senior Global Partner Specialist - USA ](https://www.storyblok.com/job?gh_jid=5043520101) (rules+llm): conflict: label False / got True. Note: title says USA
- [Trust & Safety Lead, Product and Community Practice ](https://job-boards.greenhouse.io/wikimedia/jobs/8473395) (rules+llm): visa: label no_sponsorship / got unspecified; countries: label ['BR', 'CA', 'CH', 'CO', 'DE', 'ES', 'FR', 'GB', 'GH', 'ID', 'IN', 'IT', 'KE', 'MA', 'MX', 'NL', 'PL', 'SG', 'US', 'ZA'] / got ['BR', 'CA', 'CH', 'CO', 'DE', 'ES', 'FR', 'GB', 'GH', 'ID', 'IN', 'IT', 'KE', 'MA', 'MX', 'NL', 'PL', 'SG', 'ZA']; tz_bands: label ['AMERICAS'] / got ['AMERICAS', 'APAC', 'EMEA']. Note: bare "Remote" but only listed US states and 19 countries; 9-12 PT overlap; non-US via EOR
- [Head of Applied AI, AI x LMIC governments](https://jobs.ashbyhq.com/GDI/9d3c297a-f042-4fb3-a4a4-c6fb0de40c18) (rules+llm): scope: label worldwide / got restricted; visa: label no_sponsorship / got unspecified; countries: label [] / got ['GB', 'US']. Note: "based anywhere in the world", prefers London; fields say UK but the job is open, not a hidden lock
- [Solutions Engineer, APAC](https://jobs.ashbyhq.com/linear/d8890a6d-ce76-4c3d-aacc-34c1ed150d91) (rules+llm): work_mode: label hybrid / got remote; conflict: label True / got False. Note: ATS workplace type remote; text says office 2-3 days a week
- [Threat Detection Analyst (Japanese Speaking Required)](https://www.fastly.com/about/jobs/apply?gh_jid=8284505) (rules+llm): tz_bands: label ['APAC'] / got ['APAC', 'EMEA']. Note: JPN business hours
- [Enterprise Account Executive - Existing Customers (US/Canada](https://jobs.ashbyhq.com/sanity/2a3c282b-21f0-475b-8115-525275a209a4) (rules+llm): countries: label ['CA', 'US'] / got ['US']. Note: title says US/Canada
- [AI Writing Specialist](https://news.ycombinator.com/item?id=50880351) (rules+llm): visa: label no_sponsorship / got unspecified. Note: US or Canadian citizens only
- [Senior Software Engineer, Edge Security](https://www.fastly.com/about/jobs/apply?gh_jid=8334023) (rules+llm): regions: label ['NORTH_AMERICA'] / got []. Note: open to North America; core US business hours
- [Full Stack Software Engineer - Enterprise](https://jobs.ashbyhq.com/substack/c03094d4-9164-4cec-98d2-04d3e22da07d) (rules): work_mode: label remote / got hybrid; scope: label unspecified / got restricted; conflict: label False / got True; countries: label [] / got ['US']. Note: ambiguous: Remote listed next to NY/SF but workplace type hybrid; no text
- [Evidence and Learning Lead, AI x LMIC governments](https://jobs.ashbyhq.com/GDI/50ee8742-77a5-43ad-92ed-bc33ce677c0c) (rules+llm): scope: label worldwide / got restricted; countries: label [] / got ['GB', 'US']. Note: anywhere in the world, prefers London
- [Legal Operations Lead ](https://jobs.ashbyhq.com/ElevenLabs/191bba6f-c66d-4ac0-8ddd-300b272046e0) (rules): scope: label restricted / got unspecified; conflict: label True / got False; countries: label ['US'] / got []. Note: primary location bare "Remote"; text says anywhere in the US
- [Founding Systems Engineers](https://news.ycombinator.com/item?id=50723179) (rules): work_mode: label onsite / got remote. Note: Sydney in-person, remote only for exceptional candidates
- [Senior Software Engineer - DevX](https://job-boards.greenhouse.io/reddit/jobs/7950520) (rules+llm): contractor_or_eor: label False / got True
- [Backend Engineer](https://jobs.ashbyhq.com/resend/df2fe05d-87ca-4e87-a66d-50bb2c9c4859) (rules+llm): regions: label ['AMERICAS', 'EUROPE'] / got ['AMERICAS']; tz_bands: label ['AMERICAS', 'EMEA'] / got ['AMERICAS', 'APAC', 'EMEA']. Note: Americas or European time zones, overlap with Americas hours
- [Forward Deployed Engineer](https://job-boards.greenhouse.io/turing/jobs/6301629004) (rules+llm): work_mode: label hybrid / got remote; conflict: label True / got False. Note: "Bengaluru - Remote" in the ATS, text says hybrid 3 days in Gurugram
- [Partner Account Executive, SMB, North America Region - India](https://jobs.lever.co/jumpcloud/01b5ce4e-c0ff-4875-8a70-3380b1570c06) (rules+llm): visa: label no_sponsorship / got unspecified
- [Developer Relations Engineer - USA ](https://www.storyblok.com/job?gh_jid=4988382101) (rules+llm): conflict: label False / got True
- [Committee Support Specialist, Affiliations Committee (Contra](https://job-boards.greenhouse.io/wikimedia/jobs/8501766) (rules+llm): visa: label no_sponsorship / got unspecified; countries: label ['BR', 'CA', 'CH', 'CO', 'DE', 'ES', 'FR', 'GB', 'GH', 'ID', 'IN', 'IT', 'KE', 'MA', 'MX', 'NL', 'PL', 'SG', 'US', 'ZA'] / got ['BR', 'CA', 'CH', 'CO', 'DE', 'ES', 'FR', 'GB', 'GH', 'ID', 'IN', 'IT', 'KE', 'MA', 'MX', 'NL', 'PL', 'SG', 'ZA']; tz_bands: label [] / got ['APAC', 'EMEA']. Note: bare "Remote", allowed-country list in the text; contract role
- [](https://news.ycombinator.com/item?id=50861456) (rules+llm): contractor_or_eor: label True / got False. Note: a freelancer's service ad, not a job; kept as-is
- [Support Specialist, Creative Enterprise Tier 3](https://jobs.ashbyhq.com/runway-ml/f6e8f3fa-0440-484e-92f7-6ae2e67f1d07) (rules+llm): scope: label restricted / got unspecified; conflict: label True / got False; countries: label ['US'] / got []. Note: bare "Remote"; text says west coast
- [Head of Global Enterprise Renewals (EMEA - Remote)](https://jobs.ashbyhq.com/n8n/3d7b16dc-f9c2-4d3e-bac5-83abc21d8b48) (rules+llm): countries: label ['AT', 'BA', 'BE', 'BG', 'CZ', 'DE', 'DK', 'EE', 'ES', 'FI', 'GB', 'GR', 'HR', 'HU', 'IE', 'LT', 'LV', 'NL', 'NO', 'PL', 'PT', 'RS', 'SI', 'SK', 'XK'] / got ['AT', 'BE', 'BG', 'CZ', 'DE', 'DK', 'EE', 'ES', 'FI', 'GB', 'GR', 'HR', 'HU', 'IE', 'LT', 'LV', 'NL', 'NO', 'PL', 'PT', 'RS', 'SI', 'SK', 'XK']. Note: title says "EMEA - Remote"; sponsors visas to Germany
- [Staff+ Application Security Engineer](https://job-boards.greenhouse.io/anthropic/jobs/4502508008) (rules+llm): work_mode: label hybrid / got remote; conflict: label True / got False. Note: "Remote-Friendly" in the location, but all staff in an office 25% of the time
- [Product Designer, Growth](https://job-boards.greenhouse.io/anthropic/jobs/5446776008) (rules+llm): work_mode: label hybrid / got remote; conflict: label True / got False. Note: same 25% office policy
- [Head of Engineering, AI x LMIC governments](https://jobs.ashbyhq.com/GDI/96aae89c-4214-46e6-b5c5-624ec67fdce2) (rules+llm): scope: label worldwide / got restricted; visa: label no_sponsorship / got unspecified; countries: label [] / got ['GB', 'US']. Note: anywhere in the world, prefers London
- [Senior Director, Product Security](https://jobs.lever.co/ro/ad268dbb-1307-4dbc-aede-e50ab252758f) (rules): work_mode: label remote / got hybrid; conflict: label False / got True. Note: NYC or remote with frequent travel to NYC HQ
- [Full Stack Engineer](https://jobs.ashbyhq.com/infisical/a7c8a660-ae2a-467c-91dd-db34cfce29e7) (rules+llm): countries: label ['BR', 'CA', 'GB', 'IN', 'US'] / got ['BR', 'CA', 'GB', 'US']; regions: label ['EUROPE'] / got ['AMERICAS', 'EUROPE']. Note: "Based in the Americas (US or Canada), Brazil, India, UK, or EU. Must work US hours."
- [Product Manager](https://jobs.ashbyhq.com/oneleet/6d865ca7-1b9a-404a-b974-7c8a408a92bd) (rules+llm): scope: label worldwide / got restricted; conflict: label False / got True; countries: label [] / got ['US']. Note: ATS says United States but text says they hire globally via EOR (job is wider than the field)
- [Editor, International](https://jobs.ashbyhq.com/substack/d7e0b676-7c18-4184-bddb-bd21aaf5c267) (rules+llm): tz_bands: label [] / got ['AMERICAS', 'APAC', 'EMEA']. Note: based in London, workplace type remote
- [Senior Account Executive - West ](https://jobs.ashbyhq.com/safe/50b8b7b3-c0b8-4d1f-bc4e-f756f16b976b) (rules+llm): countries: label ['US'] / got ['MX', 'US']
- [CX Specialist](https://jobs.ashbyhq.com/harvey/63e795a4-a2c5-44a9-b903-13938d23b048) (rules+llm): scope: label unspecified / got restricted; countries: label [] / got ['AU', 'GB', 'US']; tz_bands: label [] / got ['AMERICAS', 'EMEA']. Note: ambiguous: Remote listed with no place; office hires do 3 days
- [Sales Manager, EMEA](https://jobs.ashbyhq.com/sanity/bdbb58c9-5dab-4d74-b041-c47bec929964) (rules+llm): countries: label ['DE', 'GB'] / got ['DE']. Note: remote option in Germany
- [Staff Applied Scientist, Safety AI](https://www.samsara.com/company/careers/roles/8478589?gh_jid=8478589) (rules+llm): countries: label ['CA'] / got ['CA', 'US']. Note: text says open to candidates residing in Canada (the SF Bay Area entry looks like a template leftover)
- [Senior Pricing Enablement Manager](https://www.fivetran.com/careers/job?gh_jid=8210997003) (rules+llm): regions: label [] / got ['AMERICAS']
- [OT Security Engineer, Physical Security and Building Systems](https://job-boards.greenhouse.io/anthropic/jobs/5513121008) (rules+llm): work_mode: label hybrid / got remote; conflict: label True / got False. Note: remote-friendly US, but all staff in an office 25% of the time
- [Lead Strategic Engagement Manager, Mexico](https://careers.duolingo.com/jobs/8969846002?gh_jid=8969846002) (rules): visa: label no_sponsorship / got unspecified
- [Full-time](https://news.ycombinator.com/item?id=50723810) (rules+llm): tz_bands: label ['APAC'] / got []. Note: 9-6 IST
- [Senior Account Executive, Startups (Southeast)](https://boards.greenhouse.io/cloudflare/jobs/8411781?gh_jid=8411781) (rules): scope: label restricted / got unspecified; countries: label ['US'] / got []. Note: "Distributed" plus Jacksonville; title names the Southeast territory
- [Data Engineer + Database Management Administrator](https://news.ycombinator.com/item?id=50760453) (rules+llm): visa: label no_sponsorship / got unspecified. Note: US citizens, Eastern/Central time
- [Area Vice President, Client Success (R-20142)](https://jobs.lever.co/dnb/a061fa75-0455-43af-b7f7-bda55bcfc15c) (rules): work_mode: label remote / got hybrid; conflict: label False / got True
- [Product Engineer](https://news.ycombinator.com/item?id=50717068) (rules+llm): work_mode: label onsite / got remote; visa: label no_sponsorship / got unspecified. Note: onsite London, need right to work in the UK
- [Founding Product Engineer](https://news.ycombinator.com/item?id=50757835) (rules+llm): countries: label [] / got ['FR', 'LU', 'NL']
- [Sales Engineer - Singapore](https://jobs.lever.co/jumpcloud/4c522ac8-51e2-4fa0-82ba-6d2836a712dd) (rules+llm): visa: label no_sponsorship / got unspecified
- [http://livekit.io/](https://news.ycombinator.com/item?id=50798628) (rules): scope: label restricted / got unspecified; conflict: label True / got False; countries: label ['GB', 'US'] / got []; regions: label ['NORTH_AMERICA'] / got []. Note: header says bare "Remote"; every listed role is UK, North America or US
- [Consultant - Site Solutions](https://jobs.lever.co/veeva/a487874d-eddb-4124-82e1-b9848836da42) (rules+llm): tz_bands: label [] / got ['AMERICAS']. Note: Eastern/Central is a preference, not a requirement
- [Technical Account Manager (Technical Advisory)](https://jobs.lever.co/sonarsource/a8bf169c-254e-45a2-ad4e-e851f21e59a3) (rules): scope: label restricted / got unspecified; countries: label ['DE'] / got []. Note: "Remote DEU"
- [Full-time](https://news.ycombinator.com/item?id=50827860) (rules+llm): tz_bands: label [] / got ['EMEA']. Note: hybrid Berlin or remote Europe
- [Full-time](https://news.ycombinator.com/item?id=50718432) (rules): countries: label ['CH', 'DE', 'GB', 'US'] / got ['CH']
- [Senior AI/ML Engineer (GenAI, AWS)](https://jobs.lever.co/provectus/09a9f440-eecd-4c9a-b10b-6badc4b4fb81) (rules+llm): countries: label ['AM', 'ES', 'MK', 'PL', 'RS', 'UA'] / got ['ES', 'MK', 'PL', 'RS']. Note: B2B collaboration
- [Enterprise Sales Executive, Banking, Financial Services and ](https://jobs.lever.co/toptal/8c5cd7a4-7d7d-40eb-acd3-4b8d21ad5199) (rules+llm): visa: label unspecified / got no_sponsorship. Note: "Anywhere"/"Global Remote"; the US work-authorization line sits inside the US-applicants block
- [SVP, Product](https://jobs.lever.co/toptal/31ac2812-d120-4242-8688-df914ab1346d) (rules+llm): visa: label unspecified / got no_sponsorship

## Cost

- 1,560 postings; the LLM was needed for 1,162 of them (1,161 answered, 1 fell back to rules).
- Cold run: 1,011 model calls in 19 minutes wall clock (0.89 calls/s, 3 in flight, on a local MLX server shared with other jobs).
- Per 1,000 postings: 745 LLM calls, about 677,094 prompt + 28,809 completion tokens. Dollar cost: $0, the model (Qwen2.5-7B-Instruct 4-bit) runs locally and nothing is hosted.

