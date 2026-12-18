# Lab results

Each team member runs the same tests in the BITS virtual lab and commits the output in a
folder named after their BITS ID, so no two people ever change the same file.

```
results/
  2025aa05019/            one folder per member
    environment.txt       Python, torch, GPU, package versions, settings, git commit
    pytest.txt            unit-test output (expect "5 passed")
    ingest_report.json    files ingested, chunks per file type, seconds per file
    summary.md            one line per test: tools used, citations, seconds
    summary.csv           the same, for the report's tables
    stats.json, stats.csv tool-usage counts and latency breakdown
    traces/Q01.json ...   full step-by-step trace of each test (also .csv)
```

Produced by `python scripts/run_lab_tests.py --id <BITS_ID>`. Screenshots are not committed;
they go into the Task A report.
