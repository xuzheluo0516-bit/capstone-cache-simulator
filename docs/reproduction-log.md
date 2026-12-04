# Clean-Environment Reproduction Record (#14 item 7, #17 item 3) — First Trial

This file records a run on a machine/fresh virtual environment that took no part in development, starting from a clean clone and following the [HOWTO](../HOWTO.md): installation, tests, reference reconciliation and one full batch run. **Status: first trial, kept as a historical record.** The HOWTO and Makefile were finalized in #14 (skeleton 11/20, final 11/28); after finalization the same procedure must be run again. The figures and statements in the problem entries below describe the situation at the time of the first trial; later states that have been verified are marked separately inside the entries.

## 1. What was reproduced

At the time of the first trial, `main` on the remote repository contained only documentation; reference reconciliation, workloads and policies were still on unmerged feature branches. This reproduction therefore used a local merge tree built in the team's merge order:

| Component | Branch / PR | commit |
| --- | --- | --- |
| Parser, engine, metrics, output, reference reconciliation | `feature/9-reference-acceptance` (PR #23) | `da796e1` |
| Custom policy registration | `feature/10-custom-policies` (PR #24) | `68bff1b` |
| New workloads, tuning inputs, batch framework | `feature/11-12-sequential-tuning` (PR #26) | `6395789` |

Local merge commit: `f73957a`. The merge had no conflicts, and `HOWTO.md` and `tests/test_reference_validation.py` merged automatically.

## 2. Environment

| Item | Value |
| --- | --- |
| Operating system | Microsoft Windows 11 Home (Chinese edition), build 22631, AMD64 |
| Python | 3.14.6 (`python -m venv .venv`, standard-library-only runtime dependencies) |
| pip | 26.3 (after upgrading inside the venv) |
| Git | git version 2.55.0.windows.1; `core.autocrlf=true` comes from the Git for Windows system configuration |
| Development dependency | `pytest 9.2.0` (after `pip install -e ".[dev]"`) |
| Network | No third-party packages are needed at run time; `pip install -e .` uses only the local setuptools build |

Only Python 3.14.x was installed on this machine, so the 3.11–3.13 versions covered by CI could not be reproduced locally; see problem P5.

## 3. Steps run according to the HOWTO, and results

| Step | Command | Result |
| --- | --- | --- |
| 1 | `git clone <repo> repo` | Succeeded |
| 2 | `python -m venv .venv` | Succeeded |
| 3 | `python -m pip install --upgrade pip` | Succeeded |
| 4 | `python -m pip install -e .` | Succeeded; `capstone-cache-simulator-0.1.0` installed in editable mode |
| 5 | `python -m unittest discover` (verbatim from HOWTO section 5) | **1 failure out of 138**: `test_generated_inputs_reproduce_committed_csv` reported CSV bytes that differ (`\n` versus `\r\n`) |
| 6 | After `git config core.autocrlf false` and a fresh checkout, the same command | All 138 passed, exit code 0 |
| 7 | `python -m cache_simulator.reference_validation` | FIFO / LRU / LFU three PASS lines, exit code 0 |
| 8 | `cache-sim-validate-reference` (the equivalent entry point registered in `pyproject.toml`) | Same, exit code 0 |
| 9 | `python -m cache_simulator --resources data/reference/resources.csv --requests data/reference/requests_reference.csv --capacity 102400 --hit-latency 5 --policy CUSTOM` | Exit code 0, printed 15 rows of the ten-column CSV |
| 10 | `cache-sim --policy GDSF ...` (console script) | Exit code 0 |
| 11 | `python -m cache_simulator.workloads --output-dir data/generated --seed 20261111` | Exit code 0, 9 input sets validated by the parser |
| 12 | `python -m cache_simulator.experiments --output-dir data/experiments/full --seed 20261111` | Exit code 0, **225/225 runs**, about 4 s; `summary.csv` has 226 lines (including the header) |
| 13 | `python -m pytest -q` (after the `.[dev]` install) | 138 passed, 755 subtests passed |
| 14 | `git status` after regenerating | 3 `data/generated/*_small_metadata.json` files modified; CSVs unchanged |

## 4. Problems found

### P1 (blocking, affects every Windows teammate) The tests fail under the Git for Windows default configuration

`test_committed_small_examples_match_current_generator` in `tests/test_workloads_experiments.py` compares the generated CSV byte by byte (`read_bytes()`) with the same-named CSV in the repository. The Git for Windows installer writes `core.autocrlf=true` into the system-level configuration (on this machine `C:/Program Files/Git/etc/gitconfig`), so checkout converts the LF CSVs in the repository to CRLF while the generator still writes LF, and the assertion necessarily fails. At that time the repository had no `.gitattributes`, so line endings could not be pinned.

- Impact: the #11 acceptance 2 requirement "the same configuration and seed generate the same metadata" shows up as a failure on Windows; any teammate with the default Git configuration will hit it and may mistake it for a code defect.
- Recommendation: add a `.gitattributes` that does not convert line endings for CSV and generated data (for example `*.csv -text`, taking care not to affect the files under `data/reference/` that must keep their original CRLF), or change the assertion to compare parsed rows/fields instead of raw bytes; and add a line-ending convention to the #2 specification.
- Handling: step 6 of this record worked around it with `core.autocrlf=false`, and it was confirmed that this was the only failing test.
- Final fix (2026-11-28): a `.gitattributes` was added that pins `.py` and `.csv` to LF at checkout, with `data/reference/** -text` preserving the instructor reference files' original CRLF; `test_committed_small_examples_match_current_generator` was changed to compare fields after CSV parsing. The full test suite, reference reconciliation and results audit were rerun in a Windows working tree with `core.autocrlf=true` and all passed, and the formal `data/results/` was not modified.

### P2 (documentation contradiction, exposed only after merging) HOWTO section 9 and section 4.1 contradict each other

After the merge, `HOWTO.md` said both "`--policy` can be `FIFO`/`LRU`/`LFU`/`GDSF`/`CUSTOM`" (section 4.1) and "the current feature branch has only FIFO, LRU and LFU" and "running the default command will fail explicitly with `policy not registered: CUSTOM`" (section 9). Following section 9 gives the opposite of what is actually observed.

- Recommendation (#14): when finalizing, rewrite section 9 to describe the five-policy state, and rephrase "an unregistered policy raises an error" as "error-handling behavior" rather than the current state.
- Later state (verified): the current `HOWTO.md` no longer contains these two contradictory statements.

### P3 (dangling reference, introduced by PR #24) HOWTO section 4.1 points to content that is not in the README

`HOWTO.md` says that the design rationale and parameters of the policies are in the README and are not covered in this guide, but the `README.md` at that time had no CUSTOM / RW-CSF / GDSF content. After the ZIP is submitted, readers would not find it.

- Recommendation: once the #10 design document (`docs/custom-policy-design.md`) lands, change the HOWTO to point to it, or add a "Custom policy" section to the README that links the design document, and check the link when finalizing.
- Later state (verified): the current `README.md` has an explanation of CUSTOM (RW-CSF) and GDSF.

### P4 (traceability) Regenerating makes 3 committed metadata JSON files dirty

The `generator_command` in `*_metadata.json` records verbatim the `--output-dir` string used at invocation (`data\generated` on this machine, `data/generated` in the repository), and the file's line endings also differ from the generator's output. As a result, "the same seed and the same command" leaves the working tree unclean after regeneration, and the metadata cannot be reproduced byte for byte.

- Impact: the #11 acceptance 2 requirement "resource metadata byte-identical" holds only for the CSVs and not for the metadata JSON; the traceability required by #12 acceptance 2 also drifts from machine to machine (item 6 of `#14` requires not depending on any one member's absolute path).
- Recommendation: record a normalized command in the metadata (module name + relative directory + seed), or record only the arguments themselves; unify line endings.
- Later state (verified): the `generator_command` in the currently committed `*_metadata.json` files is in relative-directory form, for example `python -m cache_simulator.workloads --output-dir data/generated --seed 20261111`.

### P5 (environment coverage) This machine has only Python 3.14; 3.11–3.13 are covered only by CI

The HOWTO states `>= 3.11`, CI runs 3.11/3.12/3.13, and the team's machine is 3.14.x. This first trial could not verify 3.11–3.13 on this machine.

- Recommendation: state in the HOWTO that "3.14 was verified locally and CI verifies 3.11–3.13", and cite the CI result in the clean-environment reproduction record, so that readers do not assume every version was verified by hand.

### P6 (size) Batch output needs attention from #17

The complete output of a single seed (5 policies × 3 workloads × 3 scales × 5 capacities = 225 runs) takes **9.31 MB**, of which the 225 files in `events/` total **8.39 MB**; five seeds come to about **47 MB**. `data/tuning/` is 0.69 MB and `data/generated/` is 0.69 MB.

- Impact: the ZIP size is manageable, but `.gitignore` ignores `data/experiments/`, so the final results will not enter the repository, and at submission it must be confirmed that these files are really packaged (#17 item 1).
- Recommendation: following the results archiving convention, commit only `summary.csv`, `clients.csv`, figures and `manifest.json` as formal results, and compress `events/` or keep it as needed.

## 5. What this trial did not cover

- The `Makefile` and the final HOWTO of #14 did not yet exist, so "run the reference tests and all experiments from scratch following the HOWTO" could only be tried against the then-current HOWTO; **it cannot be concluded that #14 item 7 is satisfied.**
- The visualization and fairness scripts of #13 had not been merged, so the plotting command (#14 item 5) could not be run in this round.
- The formal five-seed results depend on the experiment PR; this round used only seed `20261111` to verify that the flow runs through.

## 6. Pre-check: are the comparator self-tests complete?

The acceptance requirement is to confirm, on the merged baseline, that "the comparator self-tests are complete". The 9 test cases in `tests/test_reference_validation.py` on the merged tree cover the following, and all pass:

| Test case | What it covers |
| --- | --- |
| `test_all_standard_policies_match_every_reference_field` | 3 policies × 15 requests × 10 fields agree with the reference CSVs field by field |
| `test_per_client_reference_metrics_are_correct` | Per-client hit rate and average response time |
| `test_comparator_accepts_each_expected_file_as_actual` | No false alarm when each of the three expected files is used as the actual value |
| `test_comparator_ignores_line_endings_quoting_and_numeric_spelling` | CRLF/LF, legal quoting, and `32` versus `32.0` raise no false alarm |
| `test_comparator_detects_reordered_fifo_lists` | An error is reported when the eviction order or cache insertion order is reversed |
| `test_comparator_reports_policy_step_and_wrong_field` | The error message gives the policy, the request number and the field |
| `test_comparator_detects_eviction_and_cumulative_counter_mismatch` | An error is reported when a cumulative value is altered |
| `test_comparator_checks_header_order_and_row_count` | Header order and row count |
| `test_comparator_rejects_rows_with_missing_or_extra_columns` | Missing or extra columns |

Conclusion: the comparator self-tests are complete, and the item "confirm the comparator self-tests are complete" can be re-run directly after the merge. The other precondition, however ("run on the baseline after merging" and tick the #6/#7/#9 acceptance items), still depends on first merging PR #18 and `feature/9-reference-acceptance`; this round `main` did not yet contain this code, so the three issues were not closed.

## 7. Conclusion

In a fresh venv on Windows 11 + Python 3.14.6, following the then-current HOWTO, installation, reference reconciliation (all three policies agree field by field, exit code 0), the CLI and batch runs (225/225 runs succeeded, about 4 s) all completed, which shows that the engineering chain itself is reproducible. Apart from the line-ending problem in P1, no runtime errors appeared; P2–P6 are documentation and metadata normalization problems and do not affect the numerical results. After the HOWTO is finalized, section 3 of this file should be run again, and the fix results for P1–P3 added to this file.
