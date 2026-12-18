# Lab test results - 2025aa05019

| Test | Purpose | Tools used | Expected tool used | Heuristic fallback | Limit hit | Citations | Seconds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Q01 | Retriever with citations | vector_search > calculator | yes | no | no | [GOOG-10-Q-Q2-2026.txt:None] [GOOG-10-Q-Q3-2026.pdf:11] [GOOG-10-Q-Q3-2026.pdf:6] | 31.5 |
| Q02 | File-type filter: image | vector_search > web_search | yes | no | no | [Infosys_Earnings.jpg:None] [tcs_earnings.jpg:None] | 25.8 |
| Q03 | File-type filter: txt | vector_search > calculator > web_search > decompose_query > vector_search | yes | no | no | [GOOG-10-Q-Q2-2026.txt:None] | 45.1 |
| Q04 | Calculator tool | calculator | yes | no | no | - | 9.7 |
| Q05 | Query decomposer | decompose_query > vector_search | yes | no | no | [AMZN-Q3-2026-Earnings-Release.pdf:12] [AMZN-Q3-2026-Earnings-Release.pdf:1] [AMZN-Q3-2026-Earnings-Release.pdf:4] [Meta-09-30-2026-Exhibit-99-1_FINAL.pdf:1] | 22.3 |
| Q06 | Web fallback | web_search | yes | no | no | - | 14.3 |
| Q07 | Max-iteration limit (limit = 1) | decompose_query > vector_search | - | no | yes | - | 22.2 |

Full answers and every step: traces/<test>.json and .csv
