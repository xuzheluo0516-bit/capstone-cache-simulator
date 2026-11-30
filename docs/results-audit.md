# Formal experiment audit and archive boundary

Audit date: 2026-11-27. Source: committed `main` manifests, tables, and Python files. Run from the repository root:

```bash
python scripts/audit_results.py --results-dir data/results
```

The audit is read-only and exits nonzero on the first mismatch. It checks each formal seed manifest against the full workload × capacity × policy grid, `planned_runs`, `completed_runs`, per-run status, shared input hashes, code/dependency identifiers, fixed 5 ms hit latency, empty initial state, and `CUSTOM` half-life 20. It also audits `data/results/course/` (manifest status and run counts, SHA-256 of the committed inputs in `data/reference/`, core/experiment/course source hashes, the completeness of all seven course tables, task-level summary values, top-five rows independently derived from the audited distribution, client-derived run average response and fairness values, and every exploratory H-sensitivity result recomputed from the raw traces with an independent RW-CSF path). It checks tuning and drift counts, the tuning seed and selected H, aggregate table row keys, and the core/experiment source hashes against current Python files. A missing-run mutation was separately tested and rejected.

## Observed result

| Stage | Conditions checked | Result |
| --- | ---: | --- |
| Main: 5 seeds × 3 workloads × 5 capacities × 5 policies | 375 | PASS |
| Ablation: 5 seeds × 3 workloads × 5 capacities × 4 variants | 300 | PASS |
| H tuning: seed 31415 × 3 workloads × 5 capacities × 8 policies | 120 | PASS |
| Drift: 5 seeds × 5 capacities × 6 policies | 150 | PASS |
| Course traces: 3 workloads × 6 capacities × 5 policies (`data/results/course/`; added by PR #43) | 90 | PASS |

The committed aggregate grids contain 75 main rows, 75 mixed per-client rows, 25 fairness rows, 3 ablation overview rows, 45 ablation-by-capacity rows, 150 drift run rows, 30 drift aggregate rows, and 120 tuning summary rows. All were checked for duplicate or missing condition keys. All 13 manifests (12 synthetic-stage plus the course-trace manifest) report complete counts; the drift manifest reports zero failed runs. The five formal seeds are `20261111`–`20261115`; tuning uses only `31415`. The selected half-life is `H = 20`.

The audit's version-tuple check covers the 12 non-course manifests: five
main seed manifests, five ablation seed manifests, h-tuning, and drift.
They share the same current tuple
(`c362b71961266737d2e0a2fafe5e72cd14fa1b95`,
`986372a65580986f3aeac7b9d6667a46ba050119840b923a4167b4e57bb692fb`,
`0df175ee398d081dd5c3e9eb784f773333a7a3f4a2444329bf0a322d662439bb`).
The drift `code_version` is a manually backfilled historical annotation,
not a value written by `run_drift.py`; the h-tuning manifest's historical
`code_version` was likewise written during the post-hoc provenance update,
not captured by a fresh `run_suite()` run. The course manifest is audited separately
for its source, experiment, and course script hashes and tables; its
`code_version` is not part of the 12-manifest equality check. All 13
manifests record the same core `source_sha256`; that hash identifies the
archived core source content, not the runtime Git commit. Independently
recomputing the hashes of `src/cache_simulator/*.py` and
`d_experiments/*.py` from the audited tree matched the recorded values.
Within each formal seed and workload, all capacities and policies
reference the same resource and request SHA-256 values.

## Regeneration after the core metrics change and cross-platform reproducibility

Adding the evictions / oversized-requests / average-utilization metrics to `src/cache_simulator/metrics.py` and the `--mode summary` option to `cli.py` changed the core source hash. During the provenance update, all 13 manifests were updated; the synthetic-stage and course pipeline entry points are `python d_experiments/run_all.py` and `python d_experiments/course/run_course.py`. The drift `code_version` was not written by `run_drift.py`; it was manually backfilled, so not every drift-manifest field came from the pipeline. The updated `source_sha256`, `experiment_source_sha256`, `code_version`, `dependency_versions` (Python 3.13.18, package 0.1.0) and the course manifest's `course_source_sha256` therefore differ from the earlier manifests.

A saved local complete-pipeline run record (the `run_all.json` and companion regeneration log; not committed) includes the drift stage at 150 runs, and its generated `drift_runs.csv` and `drift_table.csv` are byte-identical to the committed drift CSVs. That saved run's generated drift manifest has no `code_version` and records `source_sha256 = 6cb92733c908c7c88525d394ed86953263daa0b20640a0c11bffc8fafb8ca328` and `experiment_source_sha256 = b004ddd3086751a7b5864351e73c2487f2d184e3d59647d32aa362abad5a9308`; it is not the same provenance set as the final c362 manifest. No corresponding run log or output directory for a final c362 drift run was found in the saved artifacts inspected. The evidence therefore establishes at least one completed 150-run drift execution; it does not establish that the final c362 manifest was directly produced by a specific verified c362 drift run.

What was compared, and where:

- **Course tables (the seven CSVs in `data/results/course/`):** regenerating them with the metrics now computed in the core gave files byte-for-byte identical to the earlier ones (Linux, Python 3.13.18). Their values are also checked against an independent simulator (`tests/test_course_traces.py`) and by `scripts/audit_results.py`.
- **Other committed tables:** compared byte-for-byte after regeneration on Linux with Python 3.13.18 (the earlier files were generated with Python 3.14.6). All were identical except the single cell described next.
- **Cross-platform (Windows) reruns by two team members** found two differences that were *not* caused by a change in the simulation: (1) two standard-deviation cells of `main/main_table.csv` (`repeated / CUSTOM`, 32 KiB `request_hit_rate_std` and 512 KiB `average_response_ms_std`) differed in the last digit, and (2) `h-tuning/summary.csv` contained backslashes in `events_file` on Windows. Both were traced to code, not to the simulation: (1) the standard deviation was computed with `(v - centre) ** 2`, and float `**` calls the platform's C `pow()`, which is not exact in the last bit and is inexact at *different* values on Linux and Windows (the per-seed inputs were verified identical on both systems; on Windows `d**2 != d*d` for one seed of the 32 KiB cell, on Linux for one seed of the 512 KiB cell). (2) the relative paths were written with `str(Path)`.
- **Fix:** `common.stdev` and `analyze_fairness.jain` now use plain multiplication, and `experiments.py` writes relative paths with `as_posix()`. After the fix the only committed table that changed is `main_table.csv`, in one cell: `repeated / 512 KiB / CUSTOM / average_response_ms_std` changed from `0.9753457265326141` to `0.975345726532614` (the value obtained by exact arithmetic on the same per-seed inputs). The 32 KiB cell keeps its committed value. Means, hit rates, response times and every other cell are unchanged.
- **Not claimed:** byte-identical output on every platform or every Python version is only claimed for the operations verified above and the Python 3.13.18 local regeneration described below. The RW-CSF decay uses `2.0 ** x` with a fractional exponent, which also goes through the platform C library; no difference was observed in any reruns on Linux and on two Windows machines, but this is an observation, not a proof. Numerical equivalence and byte-level identity are different properties; the audit script checks structure, provenance and recomputed values exactly as before and has not been relaxed.

### Python-version scope and evidence level

The only recorded byte-for-byte regeneration evidence in the current repository/project materials is a local Linux regeneration on Python 3.13.18. Under that run, the seven course CSVs were byte-for-byte identical to the committed files, and the other committed tables were byte-for-byte identical except for the single `main_table.csv` cell described above. This is author-local verification, not a committed, independently runnable byte-comparison test; the raw regeneration output and diff are not committed. The byte-for-byte claim is therefore limited to Python 3.13.18 and the comparison objects above. It is not a claim that Python 3.12, Python 3.14+, or every platform has been verified for byte-for-byte reproduction.

CI runs unit tests, the reference validator, and compile checks on Python 3.11, 3.12, and 3.13. CI success means those checks passed; it does not mean any committed CSV was regenerated and compared byte-for-byte. No Python 3.12 byte-for-byte regeneration evidence was found in the current repository/project materials, so this document does not claim one. Python 3.14+ has not been verified.

A Python 3.11 rerun was reported by the author to produce last-digit differences in 190 numeric cells, with an observed maximum relative difference of about 1.3e-12. The corresponding rerun output and diff were not committed; this observation cannot be independently verified from the current repository. It does not show that Python 3.11 is an unreliable experimental environment, it is not evidence that the experimental results are wrong, and the observed last-digit differences do not affect the experimental conclusions. The numbers 190 and 1.3e-12 are author-reported local observations, not a committed or independently reproducible repository test result.

The test suite does not use one project-wide cross-version tolerance. Different tests use different comparison methods:

- `tests/test_main_pipeline.py:51-52` uses `assertAlmostEqual(..., places=15)` for two sample-standard-deviation values; lines 56 and 76 still use exact `assertEqual` for formula-level checks.
- `tests/test_course_traces.py:122` and `:134` use `assertAlmostEqual(..., places=9)` for floating course metrics; integer fields in the same test use exact `assertEqual` (e.g. lines 119 and 131).
- `tests/test_drift.py:98` and `:105` use `places=6`.
- Other tests use the default `assertAlmostEqual` tolerance, for example `tests/test_ablation_tables.py:34-37`, `tests/test_reference_validation.py:33-35`, and `tests/test_metrics_output.py:62,89-91`; exact `assertEqual` remains in use for many numeric, count, and string checks (for example `tests/test_metrics_output.py:142` and `tests/test_main_pipeline.py:56,76`).

These evidence levels are distinct:

- **byte-for-byte comparison:** only the Python 3.13.18 local regeneration and the comparison objects above; it is not a committed repository test.
- **numerical tolerance comparison:** the test-specific assertions above; passing them does not assert byte identity.
- **CI test pass:** unit tests, reference validation, and compile checks on Python 3.11, 3.12, and 3.13; it does not regenerate or byte-compare CSVs.
- **results audit pass:** structural, provenance, and recomputed aggregate checks; it is not a raw-event replay and does not assert byte-for-byte equality across Python versions.

### Provenance branch for the manifest code version

All 13 manifests record `code_version` as the historical commit `c362b71961266737d2e0a2fafe5e72cd14fa1b95`. That commit remains traceable through the retained branch `provenance/core-metrics-c362b71`. The branch exists solely to preserve the historical provenance commit's reachability; it is not a feature-development branch and must not be deleted. It does not remove or resolve the known limitations described below: the drift and h-tuning `code_version` values were still written manually after the fact, and the final c362 drift manifest's direct generation is still not independently verified from the surviving logs.

## What this does not establish

The committed archive contains aggregate CSVs and manifests, while per-run `summary.csv`, `clients.csv`, `events/`, and generated inputs remain in ignored scratch output. Therefore this audit cannot read those absent files, recompute every numerical aggregate from raw events, or verify recorded input hashes against the original bytes. Reproduction through `python d_experiments/run_all.py` and comparison with the committed tables is the separate numerical check.

`code_version` records a Git revision only when the generator captured it:
current `run_suite()` does so for main, ablation, and h-tuning runs, and the
course runner has its own capture. This describes current generator behavior,
not the provenance of the committed historical h-tuning manifest: its c362
`code_version` was written during the post-hoc provenance update, not captured
by a fresh `run_suite()` run. The committed drift value is likewise a manual
historical annotation, not a runtime capture. `source_sha256` verifies the
content of the archived simulator source, not the Git commit used for a
historical run; the audit does not compare `code_version` with a Git
object.

A future drift rerun is outside the current provenance and audit contract.
`run_drift.py` does not record `code_version`; `scripts/audit_results.py`
directly reads that field for drift, so a regenerated drift manifest would
fail the current audit. Adding automatic capture would also change
`experiment_source_sha256`, because `run_drift.py` is part of
`d_experiments/`; the 12-manifest global version-tuple check would need a
separate historical/future provenance design. Future drift reruns therefore
require that separate migration before they can be accepted. This PR documents
and accepts this limitation for the currently committed historical results; it
does not fix the future generation path.

The base-version drift manifest remains available in Git history at
`e8d8018104a903ee5002ad8b884dbb5feb05f31f`. This PR changes four provenance
fields in the current `data/results/drift/manifest.json`: `code_version`,
`dependency_versions.python`, `experiment_source_sha256`, and
`source_sha256`. The drift `drift_runs.csv` and `drift_table.csv` are
byte-identical between base and head. Unchanged CSVs do not demonstrate that
no drift rerun occurred: a saved full-pipeline run records the drift stage at
150 runs, and its generated drift CSVs have the same SHA-256 as the committed
files. The saved run's generated manifest lacks `code_version` and uses older
source/experiment hashes; no corresponding final c362 run record was found.
The exact run that produced the final c362 manifest is therefore not
independently verified from the surviving logs.

## Archive convention for the final ZIP

Preserve `data/reference/`, the committed `data/generated/` examples, `data/tuning/`, the complete `data/results/` tree (13 manifests, CSV tables, `h_choice.json`, and twelve PNG figures), `src/`, `d_experiments/`, `tests/`, `docs/`, `README.md`, `HOWTO.md`, `pyproject.toml`, `requirements.txt`, `Makefile`, and `make.ps1`. Keep relative paths unchanged. Exclude local `.venv/`, caches, and `data/experiments/` scratch runs. The latter can be regenerated and may contain machine-specific absolute paths.

Before submission, inspect the actual ZIP listing and extract it in a clean directory. Confirm that all twelve figures and all 13 manifests are present, run the audit command above, then run the test, reference-validation, and experiment commands in `HOWTO.md`. This document records the E-side archive rule and audit; final ZIP creation and Brightspace submission belong to the team's final packaging step.
