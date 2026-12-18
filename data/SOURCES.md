# Dataset sources – Finance & Market Analysis (Group 113)

All files are public investor-relations documents for the quarter ended 30 September 2026
(one is the quarter ended 30 June 2026). They are kept in `data/sample/`.
Rule in the code: a PDF with 15 or more pages is ingested as a long PDF; fewer is a short PDF.

| File | Type in the app | Pages / size | Company and document | Where to download |
|---|---|---|---|---|
| GOOG-10-Q-Q3-2026.pdf | Long PDF | 70 pages, 716 KB | Alphabet, Form 10-Q for Q3 2026 | https://s206.q4cdn.com/479360582/files/doc_financials/2026/q3/GOOG-10-Q-Q3-2026.pdf (Alphabet Investor Relations, abc.xyz/investor) |
| Earnings-Presentation-Q3-2026.pdf | Long PDF | 18 pages, 240 KB | Meta, Q3 2026 earnings presentation | Meta Investor Relations, investor.atmeta.com (Q3 2026 results, 21 Oct 2026) |
| Webslides_Q326.pdf | Long PDF | 15 pages, 144 KB | Amazon, Q3 2026 conference call slides | Amazon Investor Relations, ir.aboutamazon.com (quarterly results, Q3 2026) |
| AMZN-Q3-2026-Earnings-Release.pdf | Short PDF | 14 pages, 532 KB | Amazon, Q3 2026 earnings release (Exhibit 99.1), 29 Oct 2026 | Amazon Investor Relations, ir.aboutamazon.com; same release: https://aboutamazon.com/news/company-news/amazon-earnings-q3-2026-report |
| Meta-09-30-2026-Exhibit-99-1_FINAL.pdf | Short PDF | 10 pages, 184 KB | Meta, Q3 2026 earnings release (Exhibit 99.1), 21 Oct 2026 | https://investor.atmeta.com/investor-news/press-release-details/2026/Meta-Reports-Third-Quarter-2026-Results/ |
| GOOG-10-Q-Q2-2026.txt | Plain text | 2,947 lines, 204 KB | Alphabet, Form 10-Q for Q2 2026, converted from the SEC HTML filing | Made from `goog-20260630.html` (below) with `python scripts/html_to_txt.py data/sample/goog-20260630.html data/sample/GOOG-10-Q-Q2-2026.txt`. PDF of the same filing: https://s206.q4cdn.com/479360582/files/doc_financials/2026/q2/GOOG-10-Q-Q2-2026.pdf |
| Infosys_Earnings.jpg | Image (OCR) | 296 KB | Infosys, Q2 FY27 press release (IFRS, INR), page 1, 23 Oct 2026 | Screenshot of page 1 of the press release, Infosys Investors site, infosys.com/investors (quarterly results, Q2 FY27) |
| tcs_earnings.jpg | Image (OCR) | 144 KB | TCS, consolidated interim balance sheet as at 30 Sep 2026 (Ind AS) | Screenshot of the balance-sheet page of https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2026-27/q2/IND%20AS/Consolidated.pdf |
| goog-20260630.html | Not ingested (source for the .txt) | 2.4 MB | Alphabet, Form 10-Q for Q2 2026, SEC filing (inline XBRL HTML) | SEC EDGAR, Alphabet Inc. (CIK 1652044) filings, Form 10-Q for the period ended 30 Jun 2026 |

## Recreate the dataset

1. Download each file above into `data/sample/` with the file name shown.
2. For the two images, open the source document and save a screenshot of the page named above as a .jpg.
3. Create the text file with the `html_to_txt.py` command above.
