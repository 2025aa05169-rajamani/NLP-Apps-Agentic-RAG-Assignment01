# Lab test results - 2025aa05169

| Test | Purpose | Tools used | Expected tool used | Heuristic fallback | Limit hit | Citations | Seconds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Q01 | Retriever with citations | vector_search > calculator | yes | no | no | [GOOG-10-Q-Q2-2026.txt:None] [GOOG-10-Q-Q3-2026.pdf:11] [GOOG-10-Q-Q3-2026.pdf:6] | 27.2 |
| Q02 | File-type filter: image | vector_search > web_search | yes | no | no | [Infosys_Earnings.jpg:None] [tcs_earnings.jpg:None] | 17.2 |
| Q03 | File-type filter: txt | vector_search > calculator > web_search | yes | no | no | [GOOG-10-Q-Q2-2026.txt:None] | 27.6 |
| Q04 | Calculator tool | calculator | yes | no | no | - | 9.2 |
| Q05 | Query decomposer | decompose_query > vector_search | yes | no | no | [AMZN-Q3-2026-Earnings-Release.pdf:12] [AMZN-Q3-2026-Earnings-Release.pdf:1] [AMZN-Q3-2026-Earnings-Release.pdf:4] [Meta-09-30-2026-Exhibit-99-1_FINAL.pdf:1] | 21.1 |
| Q06 | Web fallback | web_search | yes | no | no | - | 12.9 |
| Q07 | Max-iteration limit (limit = 1) | decompose_query > vector_search | - | no | yes | - | 20.8 |

Full answers and every step: traces/<test>.json and .csv
