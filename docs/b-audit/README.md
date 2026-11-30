# B independent CLI acceptance — 2026-11-30

## Provenance

- Simulator base: main `3e5e508d5796ec947a0950005eddff44437a4ba8`; synchronized into B branch at `dd2cfb80412d39fcfbc65209aabc74df7d0edd1a` without changing main.
- Manual predictions frozen before execution: [ca70a8f](https://github.com/xuzheluo0516-bit/capstone-cache-simulator/commit/ca70a8fe841d4604a31d3629e7baf4095b414ea7), [full workings](../B-manual-expected.md). No predictions changed after execution.
- Independent audit: [tools/b_verify.py](../../tools/b_verify.py), [unittest entry](../../tests/test_b_independent_cli.py).
- Executed revision: `57a436bf4c346e2b91d6fcaf9ae9d99533ed9ead`, [Actions run 46339999700](https://github.com/xuzheluo0516-bit/capstone-cache-simulator/actions/runs/46339999700). Python 3.11, 3.12, 3.13 jobs completed successfully. The detailed evidence below is extracted from [Python 3.11 job 141589153666](https://github.com/xuzheluo0516-bit/capstone-cache-simulator/actions/runs/46339999700/job/141589153666), not A/D verification output. Its full unit suite recorded 232 tests, OK.
- Local container could not resolve github.com, so execution was on the repository's existing CI, not locally. No production simulator source or official results changed.

## Reproduce and inspect

From repository root (Python >= 3.11):
```sh
python tools/b_verify.py --manual data/experiments/B-manual
python tools/b_verify.py --course data/experiments/B-course
```

Each course run invokes:
```sh
python -m cache_simulator --resources data/reference/resources.csv --requests data/reference/requests_mixed.csv --capacity 5242880 --hit-latency 5 --policy FIFO
```
Substitute the three trace names (mixed, repetitive, sequential) and five policy names (FIFO, LRU, LFU, GDSF, CUSTOM). No --mode or --format argument is passed for event output. CLI stdout is saved as CSV, stderr separately, and the process return code is checked. The script sets PYTHONPATH to src, so editable installation is optional.

The audit independently parses the input catalogue and stable timestamp-sorted requests, reconstructs first-appearance resource IDs and residency from each event's victim list, verifies cache contents and usage, checks cumulative hits/bytes, then recomputes:
- request hit rate = count(HIT)/N; byte hit rate = sum(requested sizes on HIT)/sum(all requested sizes)
- mean response = sum(event response_ms)/N
- evictions = sum(number of victim labels per event), not count of events containing victims
- oversized requests = count(resource size > 5,242,880 bytes), using input metadata
- average cache utilization = sum(post-request resident bytes)/(N*capacity), independently reconstructed and checked against event cache_used_KiB
- origin bytes = sum(resource sizes on MISS); hits, misses and requests also checked.

No import of the simulator's metrics, output, policy implementations or experiment aggregator is used in the replay. The official course_runs.csv is used only for expected comparison values. Integer fields use exact Decimal equality. Float fields use math.isclose(abs_tol=1e-12, rel_tol=1e-12), fractions rather than percentages; actual differences in all 150 checks were zero.

## Actual evidence

| Requirement | Result | Evidence |
|---|---|---|
| 3 course traces × 5 policies at 5 MiB | PASS | [course_totals.csv](course_totals.csv), 15 actual CLI runs, 3000 events per run |
| Five requested metrics and five additional fields | PASS | [course_comparisons.csv](course_comparisons.csv), 150/150 expected/actual/difference/status rows |
| Six manual traces, each <=8 requests | PASS | [frozen workings](../B-manual-expected.md), [manual_totals.csv](manual_totals.csv) |
| All ten per-event columns | PASS | 37 events, 370/370 exact checks (numeric spelling normalized) |
| Manual aggregate comparisons | PASS | 120/120 fields, 60 from replay and 60 from separate CLI JSON summary |
| Mismatches | none | log: manual step comparisons: 370; failed: 0; manual metric comparisons: 120; failed: 0 |
| Full CI | PASS on executed revision | all three Python jobs successful; 232 tests OK in 3.11 log |

The three CSVs in this directory were extracted verbatim from marked output blocks in the Python 3.11 job, with timestamp prefixes removed. To obtain raw event CSVs, manual fixture CSVs, exact expected/actual rows, and all field-level manual comparisons, rerun the commands above: the manual directory includes each case's actual_events.csv, expected_events.csv, actual_summary.json and manual_step_comparisons.csv / manual_metric_comparisons.csv; the course directory includes the 15 raw event files. CI used temporary directories so raw event files are not committed; reproducibility commands and the CI log provide evidence. The older generated-workload audit in B-independent-verification.md remains separate and is not claimed to have been executed by this task.

**Overall result for the requested November 30 course replay and six manual tests: PASS.** PR #41 remains draft and unmerged; human review is not claimed.
