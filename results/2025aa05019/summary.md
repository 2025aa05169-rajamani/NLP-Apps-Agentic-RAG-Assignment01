# Lab test results - 2025aa05019

| Test | Purpose | Tools used | Expected tool used | Heuristic fallback | Limit hit | Citations | Seconds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Q01 | Retriever with citations | vector_search > web_search > web_search > calculator | yes | no | no | [GOOG-10-Q-Q2-2026.txt:None] [GOOG-10-Q-Q3-2026.pdf:11] [GOOG-10-Q-Q3-2026.pdf:6] | 142.2 |
| Q02 | File-type filter: image | vector_search > decompose_query > vector_search > web_search > web_search > calculator > web_search | yes | no | yes | [Infosys_Earnings.jpg:None] [tcs_earnings.jpg:None] | 117.3 |
| Q03 | File-type filter: txt | decompose_query > vector_search > web_search > web_search > web_search > vector_search > web_search | yes | no | yes | [GOOG-10-Q-Q2-2026.txt:None] | 154.8 |
| Q04 | Calculator tool | calculator > calculator > calculator > calculator > calculator > calculator > calculator | yes | no | yes | - | 140.4 |
| Q05 | Query decomposer | decompose_query > vector_search > web_search > vector_search > vector_search > web_search > calculator | yes | no | yes | [AMZN-Q3-2026-Earnings-Release.pdf:1] [AMZN-Q3-2026-Earnings-Release.pdf:4] [AMZN-Q3-2026-Earnings-Release.pdf:9] [Meta-09-30-2026-Exhibit-99-1_FINAL.pdf:1] | 158.6 |
| Q06 | Web fallback | web_search > web_search > vector_search > vector_search > web_search > web_search > web_search | yes | no | yes | [GOOG-10-Q-Q2-2026.txt:None] [GOOG-10-Q-Q3-2026.pdf:16] [Infosys_Earnings.jpg:None] [Webslides_Q326.pdf:4] | 159.2 |
| Q07 | Max-iteration limit (limit = 1) | decompose_query > vector_search | - | no | yes | - | 36.2 |

Full answers and every step: traces/<test>.json and .csv
