# B3/B4 — Independent verification and fairness review

## Scope and status (2026-11-27)
The committed formal results are from PR #32, accepted in #33. The initial review independently recalculated relationships in the published tables and inspected the fairness implementation. Original events and generated inputs are reproducible scratch files, not committed. On 2026-11-30, B independently executed the existing raw-event audit on PR #41; see the scoped execution evidence below.

## B3 — Cross-table check
The published mixed workload has 1,440 requests per seed. A candidate fixed client-count vector (browser 483, media 486, random 471) was inferred using CUSTOM 32 and 256 KiB global hit rates and the total count. These are calibration rows, not independent validation. Recomputing the weighted global hit rates and latencies across all 25 mixed cells gives maximum absolute differences of 1.12e-16 and 4.27e-14 ms respectively. The 23 remaining cells are holdout consistency checks, conditional on these counts. The candidate fixed counts themselves were not separately reported or explicitly checked against each seed's client counts by this replay; that narrower claim remains UNVERIFIED.

| Policy | KiB | Weighted hit rate | Weighted mean latency (ms) |
|---|---:|---:|---:|
| CUSTOM | 32 | 17.125000% | 122.086806 |
| CUSTOM | 128 | 17.944444% | 119.301111 |
| CUSTOM | 256 | 56.902778% | 87.783472 |
| CUSTOM | 512 | 64.236111% | 73.966389 |
| CUSTOM | 1024 | 98.125000% | 21.460417 |
| FIFO | 32 | 16.166667% | 122.229028 |

Example: CUSTOM 512 KiB request hit rate = (483*0.9730848861283643 + 486*0.4082304526748971 + 471*0.5447983014861996)/1440 = 0.6423611111. Latency = (483*7.540786749482402 + 486*148.3724279835391 + 471*65.30870488322718)/1440 = 73.9663888889 ms. Byte hit rate cannot generally be derived from averaged origin traffic because per-seed denominators may differ.

All five committed manifests have 75 planned, 75 completed, 75 unique condition keys and 75 complete run statuses (375 total). Each records the same `code_version` as the other non-course manifests; the current SHA and its post-hoc provenance are documented in `docs/results-audit.md`. This verifies the recorded counts, not actual execution.

## Raw replay (PASS within the requested scope, 2026-11-30)
From repository root, use a fresh scratch directory:
```sh
python -m pip install -e .
python d_experiments/run_main.py --output-dir data/experiments/B-audit --half-life 20
python tools/b_verify.py --generated data/experiments/B-audit
```
The audit independently reads resources, requests and events, compares input hashes with committed manifests, checks event identity, counters, latency and capacity, then recomputes all four metrics (mean and sample SD) for six conditions (three workloads x CUSTOM/LRU at 512 KiB) and all mixed cells. It also checks all fairness and per-client rows. It does not independently implement replacement strategies. The actual terminal output is recorded below. The six separate hand-calculated miniature traces were previously frozen and verified in [B-manual-expected.md](B-manual-expected.md) and [course/manual acceptance](b-audit/README.md). Never replace committed results with scratch outputs.

## B4 — Fairness
Source-level methodology agrees with the data dictionary: Jain index is calculated over each seed's client request hit rates and then averaged; all-zero rates are undefined. Worst latency is the mean of per-seed maxima; the most frequent worst client is reported, with alphabetical tie conventions documented. Client delta = policy latency minus same-client LRU latency. All 75 published delta values match subtraction exactly; media is the worst client in all 25 mixed cells. The requested per-seed mixed fairness replay passed on 2026-11-30; see the execution evidence below.

| Mixed, 512 KiB | CUSTOM | LRU |
|---|---:|---:|
| Request hit rate | 64.24% | 42.31% |
| Byte hit rate | 9.84% | 11.79% |
| Mean latency (ms) | 73.97 | 81.78 |
| Mean origin bytes | 792459673.6 | 775317094.4 |
| Jain index | 0.8766 | 0.9507 |
| Worst-client latency (ms) | 148.37 | 127.06 |

Browser improves by 28.89 ms and random by 16.25 ms, while media worsens by 21.32 ms. The custom policy improves aggregate request hits and latency versus LRU, but increases origin traffic and reduces hit-rate equality. Jain measures equality, not latency or satisfaction. Results are descriptive, not significance tests. At 1024 KiB all five policies tie on mixed metrics. CUSTOM is not the overall latency winner at mixed 512 KiB (GDSF is).

## 2026-11-30 — Independent synthetic workload replay evidence

- Executed revision: `fda57de72c685544fba341bcddee28d47578e839` on PR #41 (`feature/b-final-verification`), based on main `3e5e508`.
- Execution environment: existing GitHub Actions Python 3.12 job; [run 46351750623](https://github.com/xuzheluo0516-bit/capstone-cache-simulator/actions/runs/46351750623), [job 141626650650](https://github.com/xuzheluo0516-bit/capstone-cache-simulator/actions/runs/46351750623/job/141626650650). This is a fresh B-initiated execution, not the team lead's cross-check.
- The CI test entry runs both requested commands sequentially in a fresh temporary directory and records combined stdout/stderr and return codes. The audit script itself is unchanged (blob `8d38b678fcec77bbeeda7617df5c7a2ac8682973`).
- Configuration: default large scale, five seeds 20261111–20261115, H=20, hit latency 5 ms. The generator produces 75 aggregate cells; the independent raw-event audit covers exactly the six specified 512 KiB CUSTOM/LRU cells plus all 25 mixed cells, with two overlapping cells, for 29 distinct cells (145 seed-level event files, 1,440 requests each). The remaining 46 aggregate metric cells are outside the independent raw replay scope; their metrics are UNVERIFIED by B.
- Four global metrics per covered cell: response time, request hit rate, byte hit rate and origin bytes, comparing both mean and sample SD. Fairness checks include Jain mean/SD, worst-client mean latency and modal worst-client identity; client checks include hit-rate mean, mean latency and delta versus LRU. The existing generated-mode comparison uses `math.isclose(rel_tol=1e-9, abs_tol=1e-8)` (not the separate course audit's tighter tolerance), and verifies counts, statuses, input hashes and cumulative counters as implemented. It does not independently reimplement victim selection or validate synthetic metrics outside the requested scope.
- Both commands exited 0; all six requested cells, 29 unique metric cells, 25 fairness cells and 75 per-client rows passed. No mismatch was reported within the existing tolerances. This does not imply bitwise equality. Python 3.12 unit suite also recorded `Ran 233 tests in 48.547s` and `OK`.

### Complete output of the two commands

Extracted from the job log with timestamp prefixes removed; the temporary path was allocated by CI. No RAW values or PASS lines were altered.

```text
B_GENERATED_COMMAND: python d_experiments/run_main.py --output-dir /tmp/b-generated-vkbu8jwr --half-life 20
B_GENERATED_OUTPUT_BEGIN
H=20.0  seeds=[20261111, 20261112, 20261113, 20261114, 20261115]  scale=large  cells=75  -> /tmp/b-generated-vkbu8jwr/main_table.csv
B_GENERATED_OUTPUT_END
B_GENERATED_EXIT: 0
B_GENERATED_COMMAND: python tools/b_verify.py --generated /tmp/b-generated-vkbu8jwr
B_GENERATED_OUTPUT_BEGIN
RAW 20261111 ('repeated', 512, 'LRU'): {'average_response_ms': 10.990277777777777, 'request_hit_rate': 0.9493055555555555, 'byte_hit_rate': 0.7655296727676095, 'origin_bytes': 6926336}
RAW 20261111 ('repeated', 512, 'CUSTOM'): {'average_response_ms': 10.213194444444444, 'request_hit_rate': 0.9604166666666667, 'byte_hit_rate': 0.7770382695507487, 'origin_bytes': 6586368}
RAW 20261111 ('sequential', 512, 'LRU'): {'average_response_ms': 160.11388888888888, 'request_hit_rate': 0.002777777777777778, 'byte_hit_rate': 0.0040416047548291235, 'origin_bytes': 137273344}
RAW 20261111 ('sequential', 512, 'CUSTOM'): {'average_response_ms': 159.5326388888889, 'request_hit_rate': 0.005555555555555556, 'byte_hit_rate': 0.002139673105497771, 'origin_bytes': 137535488}
RAW 20261111 ('mixed', 512, 'LRU'): {'average_response_ms': 79.76597222222222, 'request_hit_rate': 0.4361111111111111, 'byte_hit_rate': 0.12055310127114291, 'origin_bytes': 771371008}
RAW 20261111 ('mixed', 512, 'CUSTOM'): {'average_response_ms': 71.32013888888889, 'request_hit_rate': 0.6583333333333333, 'byte_hit_rate': 0.10335858184908797, 'origin_bytes': 786452480}
RAW 20261112 ('repeated', 512, 'LRU'): {'average_response_ms': 10.5375, 'request_hit_rate': 0.9534722222222223, 'byte_hit_rate': 0.789308176100629, 'origin_bytes': 6586368}
RAW 20261112 ('repeated', 512, 'CUSTOM'): {'average_response_ms': 10.31875, 'request_hit_rate': 0.9597222222222223, 'byte_hit_rate': 0.769916142557652, 'origin_bytes': 7192576}
RAW 20261112 ('sequential', 512, 'LRU'): {'average_response_ms': 158.46666666666667, 'request_hit_rate': 0.0020833333333333333, 'byte_hit_rate': 0.002328830926874709, 'origin_bytes': 140378112}
RAW 20261112 ('sequential', 512, 'CUSTOM'): {'average_response_ms': 157.71944444444443, 'request_hit_rate': 0.005555555555555556, 'byte_hit_rate': 0.0030857009781089894, 'origin_bytes': 140271616}
RAW 20261112 ('mixed', 512, 'LRU'): {'average_response_ms': 80.19652777777777, 'request_hit_rate': 0.4354166666666667, 'byte_hit_rate': 0.12339582635866533, 'origin_bytes': 772202496}
RAW 20261112 ('mixed', 512, 'CUSTOM'): {'average_response_ms': 73.94305555555556, 'request_hit_rate': 0.64375, 'byte_hit_rate': 0.09895193988766135, 'origin_bytes': 793735168}
RAW 20261113 ('repeated', 512, 'LRU'): {'average_response_ms': 10.386805555555556, 'request_hit_rate': 0.9541666666666667, 'byte_hit_rate': 0.803293336737299, 'origin_bytes': 6311936}
RAW 20261113 ('repeated', 512, 'CUSTOM'): {'average_response_ms': 9.917361111111111, 'request_hit_rate': 0.9631944444444445, 'byte_hit_rate': 0.7985703344396221, 'origin_bytes': 6463488}
RAW 20261113 ('sequential', 512, 'LRU'): {'average_response_ms': 159.53194444444443, 'request_hit_rate': 0.001388888888888889, 'byte_hit_rate': 0.0011414873580275098, 'origin_bytes': 143368192}
RAW 20261113 ('sequential', 512, 'CUSTOM'): {'average_response_ms': 158.25277777777777, 'request_hit_rate': 0.006944444444444444, 'byte_hit_rate': 0.0030820158666742766, 'origin_bytes': 143089664}
RAW 20261113 ('mixed', 512, 'LRU'): {'average_response_ms': 80.53402777777778, 'request_hit_rate': 0.4340277777777778, 'byte_hit_rate': 0.12161722310053008, 'origin_bytes': 773754880}
RAW 20261113 ('mixed', 512, 'CUSTOM'): {'average_response_ms': 74.12708333333333, 'request_hit_rate': 0.6423611111111112, 'byte_hit_rate': 0.09833534827490002, 'origin_bytes': 794263552}
RAW 20261114 ('repeated', 512, 'LRU'): {'average_response_ms': 13.397916666666667, 'request_hit_rate': 0.9305555555555556, 'byte_hit_rate': 0.6962368908081431, 'origin_bytes': 10084352}
RAW 20261114 ('repeated', 512, 'CUSTOM'): {'average_response_ms': 12.10138888888889, 'request_hit_rate': 0.9472222222222222, 'byte_hit_rate': 0.7137569401603948, 'origin_bytes': 9502720}
RAW 20261114 ('sequential', 512, 'LRU'): {'average_response_ms': 158.29305555555555, 'request_hit_rate': 0.005555555555555556, 'byte_hit_rate': 0.005682827206535251, 'origin_bytes': 137601024}
RAW 20261114 ('sequential', 512, 'CUSTOM'): {'average_response_ms': 157.5847222222222, 'request_hit_rate': 0.009027777777777777, 'byte_hit_rate': 0.0036109631208192743, 'origin_bytes': 137887744}
RAW 20261114 ('mixed', 512, 'LRU'): {'average_response_ms': 82.71597222222222, 'request_hit_rate': 0.4152777777777778, 'byte_hit_rate': 0.1175849330492151, 'origin_bytes': 776851456}
RAW 20261114 ('mixed', 512, 'CUSTOM'): {'average_response_ms': 75.41527777777777, 'request_hit_rate': 0.6326388888888889, 'byte_hit_rate': 0.09644821200926797, 'origin_bytes': 795459584}
RAW 20261115 ('repeated', 512, 'LRU'): {'average_response_ms': 12.32986111111111, 'request_hit_rate': 0.9388888888888889, 'byte_hit_rate': 0.7395287958115183, 'origin_bytes': 8966144}
RAW 20261115 ('repeated', 512, 'CUSTOM'): {'average_response_ms': 11.675694444444444, 'request_hit_rate': 0.9513888888888888, 'byte_hit_rate': 0.7089481199428843, 'origin_bytes': 10018816}
RAW 20261115 ('sequential', 512, 'LRU'): {'average_response_ms': 161.09166666666667, 'request_hit_rate': 0.0020833333333333333, 'byte_hit_rate': 0.003072922822361423, 'origin_bytes': 138199040}
RAW 20261115 ('sequential', 512, 'CUSTOM'): {'average_response_ms': 160.19305555555556, 'request_hit_rate': 0.00625, 'byte_hit_rate': 0.002481976125753457, 'origin_bytes': 138280960}
RAW 20261115 ('mixed', 512, 'LRU'): {'average_response_ms': 85.675, 'request_hit_rate': 0.39444444444444443, 'byte_hit_rate': 0.1061859529268635, 'origin_bytes': 782405632}
RAW 20261115 ('mixed', 512, 'CUSTOM'): {'average_response_ms': 75.02638888888889, 'request_hit_rate': 0.6347222222222222, 'byte_hit_rate': 0.09478264938468017, 'origin_bytes': 792387584}
PASS six-cell metrics: ('mixed', 512, 'CUSTOM')
PASS six-cell metrics: ('mixed', 512, 'LRU')
PASS six-cell metrics: ('repeated', 512, 'CUSTOM')
PASS six-cell metrics: ('repeated', 512, 'LRU')
PASS six-cell metrics: ('sequential', 512, 'CUSTOM')
PASS six-cell metrics: ('sequential', 512, 'LRU')
PASS: 29 metric cells; 25 fairness cells; 75 per-client rows.
B_GENERATED_OUTPUT_END
B_GENERATED_EXIT: 0
```

## Acceptance status
| Criterion | Status | Evidence |
|---|---|---|
| Published cross-table arithmetic | PASS (conditional counts) | main_table.csv, per_client.csv; calculations above |
| Recorded run completeness | PASS (manifest only) | five seed manifests |
| Six independent raw-event results | PASS | 30 seed-level rows; six cells checked for four metric means and sample SDs; execution log below |
| Fairness definitions and client deltas | PASS (source/table checks) | analyze_fairness.py, fairness.csv, per_client.csv |
| All mixed metric cells | PASS | 25 mixed cells included in the 29 unique replayed metric cells |
| Fairness per-seed numerical replay | PASS | 25 fairness cells and 75 per-client rows compared to committed tables; execution log below |
| Overall B3/B4 scoped numerical verification | PASS | independent execution and zero reported mismatches |
| Final PR human sign-off | PASS (D approval to merge) | D (Kaili Wang) approved inclusion and merge on 2026-12-01, conditional on this sign-off update ([approval comment](https://github.com/xuzheluo0516-bit/capstone-cache-simulator/pull/41#issuecomment-7306307531)); no additional independent verification claimed |

Sources: [main results](../data/results/main/), [fairness code](../d_experiments/analyze_fairness.py), [data dictionary](data_dictionary.md), [#33](https://github.com/xuzheluo0516-bit/capstone-cache-simulator/issues/33), [#15](https://github.com/xuzheluo0516-bit/capstone-cache-simulator/issues/15).
