# HOWTO

How to install, run and test the Shared Web Cache Simulator, and how to reproduce the experiments. For the project overview and design choices see [README.md](README.md).

All commands are run from the repository root (the folder that contains `pyproject.toml`). On Linux and macOS use `python3` where this document says `python` if your system has no `python` command.

## 1. Requirements

- **Python 3.11 or newer** (the requirement declared in `pyproject.toml`). There is nothing to compile: the simulator is pure Python and uses only the standard library at run time. The continuous-integration workflow runs the tests on Python 3.11, 3.12 and 3.13; newer versions are not covered by it.
- **Optional extras:** `pytest` (extra `dev`, only an alternative test runner) and `matplotlib` (extra `plot`, only needed to draw figures).
- **Operating system:** Windows, macOS or Linux.

## 2. Installation

Create a virtual environment (recommended), then install the project in editable mode:

```bash
python -m venv .venv
# Linux / macOS:  source .venv/bin/activate
# Windows (PowerShell):  .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

Then choose **one** of the two installation options (the second includes the first):

```bash
# Option A: minimal - the simulator only, no third-party dependencies
python -m pip install -e .

# Option B (recommended): also installs pytest and matplotlib, needed for plotting
python -m pip install -e ".[dev,plot]"      # same as: python -m pip install -r requirements.txt
```

Check that the environment is really in use: `python -c "import sys; print(sys.executable)"` should print a path inside `.venv`. If it does not (for example because a shell alias or the Windows "App execution aliases" make `python` point elsewhere), run the commands through the environment's own interpreter, such as `.venv\Scripts\python.exe -m pip install -e ".[dev,plot]"` on Windows or `.venv/bin/python -m pip install -e ".[dev,plot]"` on Linux and macOS, and use that interpreter for the other commands as well.

The install also creates two console commands, `cache-sim` and `cache-sim-validate-reference`, which are equivalent to `python -m cache_simulator` and `python -m cache_simulator.reference_validation`.

Without installing, the simulator can be run straight from the source tree by setting `PYTHONPATH=src` (Linux/macOS: `PYTHONPATH=src python -m cache_simulator ...`; PowerShell: `$env:PYTHONPATH = "src"`).

**Build shortcuts.** `Makefile` (Linux/macOS) and `make.ps1` (Windows PowerShell, usage `.\make.ps1 <target>`) wrap the commands in this document:

| Target | What it runs |
| --- | --- |
| `install` | `python -m pip install -e ".[dev,plot]"` |
| `test` | the unit-test suite (section 6) |
| `reference` | the reference-trace validation (section 5) |
| `experiments` | the full synthetic experiment pipeline (section 8) |
| `experiments-small` | a quick version of that pipeline (section 8) |
| `figures` | figures from the synthetic experiment tables (section 8) |
| `clean` | removes caches and build artifacts (keeps `data/`) |

## 3. Input files

The simulator needs two CSV files, both UTF-8. All three course workloads and the reference trace use the same course `resources.csv`; the synthetic experiments (section 8) use separately generated resource files. The course files are in `data/reference/`:

| File | Content |
| --- | --- |
| `resources.csv` | the 21 resources (size and origin latency) |
| `requests_reference.csv` | 15-request trace used to validate the implementation |
| `requests_sequential.csv`, `requests_repetitive.csv`, `requests_mixed.csv` | the three 3,000-request workloads |
| `expected_fifo.csv`, `expected_lru.csv`, `expected_lfu.csv`, `reference_trace_answer_key.md` | the instructor's expected output for the reference trace |

**Resource file.** Header (8 columns): `scheme,host,path,status_code,content_type,size_bytes,origin_latency_ms,cache_control`. A resource is identified by `(scheme, host, path)`. `size_bytes` is the size in bytes and `origin_latency_ms` the response time of a cache miss. `cache_control` is read but ignored (expiry is not simulated), and resources are assumed not to change during a simulation.

**Request file.** Header (6 columns): `timestamp,client_id,method,scheme,host,path`. The method must be `GET`. Timestamps are ISO 8601 (a trailing `Z` is accepted). Requests are processed in timestamp order; requests with equal timestamps keep their order in the file.

Every request must refer to a resource in the resource file. A file that cannot be parsed or validated is rejected with the file name and line number.

## 4. Running the simulator

```bash
python -m cache_simulator \
  --resources data/reference/resources.csv \
  --requests data/reference/requests_reference.csv \
  --capacity 102400 --hit-latency 5 --policy LFU
```

| Option | Default | Meaning |
| --- | --- | --- |
| `--resources PATH` | required | resource CSV |
| `--requests PATH` | required | request CSV |
| `--capacity N` | 102400 | cache capacity in **bytes** (1 KiB = 1,024 bytes); must be >= 0 |
| `--hit-latency MS` | 5.0 | latency of a cache hit in milliseconds; must be >= 0 |
| `--policy NAME` | LRU | `FIFO`, `LRU`, `LFU`, `GDSF` or `CUSTOM` |
| `--mode MODE` | events | `events`: one line per request; `summary`: performance metrics |
| `--format FMT` | text | with `--mode summary` only: `text` or `json` |

`CUSTOM` is our custom policy RW-CSF; `GDSF` is an additional comparison baseline (not required by the course); see [docs/custom-policy-design.md](docs/custom-policy-design.md). Run `python -m cache_simulator --help` for the built-in help.

Each run starts from an empty cache. The standard configurations are 100 KiB (`--capacity 102400`) for the reference trace and 5 MiB (`--capacity 5242880`) for the three workloads. Hits cost `--hit-latency`; a miss costs the resource's origin latency and generates origin traffic equal to its size. A resource larger than the capacity is never stored and is fetched from the origin every time.

**Event output (default).** One row per request in the instructor's reference format, with ten columns: `step, resource_id, client_id, result, evicted, cache_contents_oldest_first, cache_used_KiB, response_ms, cumulative_origin_bytes, cumulative_hits`.

**Summary output.** With `--mode summary` the program prints the performance metrics instead: request hit ratio, byte hit ratio, average response time, origin-server traffic, number of cache evictions, number of oversized requests, average cache utilization, and the requests, hits, hit ratio and average response time of every client. The definitions are in [docs/data_dictionary.md](docs/data_dictionary.md). Example (course mixed trace, 5 MiB, custom policy):

```bash
python -m cache_simulator --resources data/reference/resources.csv \
  --requests data/reference/requests_mixed.csv \
  --capacity 5242880 --policy CUSTOM --mode summary
```

```text
Policy: CUSTOM    Capacity: 5242880 bytes    Hit latency: 5 ms
Requests: 3000    Hits: 2479    Misses: 521
Cache-hit ratio:        82.63%
Byte-hit ratio:         4.95%
Average response time:  173.40 ms
Origin-server traffic:  13343696896 bytes
Cache evictions:        269
Oversized requests:     234
Avg cache utilization:  76.90%
Per-client performance:
  client         requests   hits  hit ratio  avg response
  student-01          720    650     90.28%      82.77 ms
  ...                                  (excerpt: the other client rows are omitted here)
```

Add `--format json` for the same numbers as machine-readable JSON. The default event table goes to standard output; to keep it, redirect it to a file, for example `python -m cache_simulator --resources data/reference/resources.csv --requests data/reference/requests_reference.csv --policy LFU > events.csv` (in Windows PowerShell 5.1 use `| Out-File -Encoding utf8 events.csv` instead of `>`, which would write UTF-16).

To compare all five policies on one trace, change `--policy` (and `--requests` for another workload). For example, on Linux/macOS:

```bash
for p in FIFO LRU LFU GDSF CUSTOM; do
  python -m cache_simulator --resources data/reference/resources.csv \
    --requests data/reference/requests_sequential.csv \
    --capacity 5242880 --policy $p --mode summary | head -5
done
```

**Exit codes.** `0` on success; `2` for an invalid command line or a missing file; `1` for an input file that fails validation or a simulation error. Errors are printed to standard error.

**Note on `--hit-latency`.** The value is passed to the cache engine, which uses it for every hit. `GDSF` and `CUSTOM` compute their scores with the course's fixed 5 ms hit latency, which is their built-in default and is not changed by this option. With the required 5 ms nothing differs; if you change `--hit-latency`, the two policies' scores do not follow it.

## 5. Validating against the reference trace

The 100 KiB / 5 ms reference run for FIFO, LRU and LFU can be compared with the instructor's expected outputs in one command:

```bash
python -m cache_simulator.reference_validation
```

It compares every request and every one of the ten output columns and prints a `PASS` line per policy, followed by that policy's per-client lines (FIFO: 3 hits, average 95.33 ms; LRU: 3 hits, 92.33 ms; LFU: 4 hits, 84.33 ms). A mismatch is reported with the policy, step, column, expected value and actual value (in the form `FAIL: FIFO step 2 field result: expected '<value>', actual '<value>'`), and the exit code is non-zero. The expected outputs exist only for the three standard policies, so `GDSF` and `CUSTOM` are not covered by this check.

## 6. Running the tests

```bash
python -m unittest discover -s tests -t .      # standard library runner, same as CI (about 1 minute)
python -m pytest                               # equivalent, if the dev extra is installed
```

The suite includes an independent re-implementation of all five policies that is compared with the simulator on every one of the 90 course-trace runs (`tests/test_course_traces.py`).

## 7. Reproducing the course-trace experiment

The main experiment uses the three provided traces: 3 workloads x 5 policies x 6 capacities (100 KiB, 500 KiB, 1 MiB, 2 MiB, 5 MiB, 10 MiB) = 90 runs. The half-life of the custom policy is H = 20. Keep this default when reproducing the reported results: the script accepts `--half-life` with another value, but then marks the run as exploratory, and such a run must not replace the reported results.

```bash
python d_experiments/course/run_course.py --output-dir data/experiments/course
python d_experiments/course/make_course_plots.py \
  --results-dir data/experiments/course --figures-dir data/experiments/course_figures
```

The first command (a few seconds) writes seven CSV tables and a `manifest.json` to the output directory: `course_runs.csv` (all 90 runs with every metric), `course_clients.csv` (per-client results), `course_fairness.csv`, `course_h_sensitivity.csv`, and the workload characterization (`workload_summary.csv`, `workload_distribution.csv`, `workload_top5.csv`). The second command draws the figures. The committed copies are in `data/results/course/` and `data/results/figures/`; the results are discussed in [docs/course-trace-results.md](docs/course-trace-results.md).

To check the reproduction, compare the seven CSV tables with the committed ones (the same command works on every operating system):

```bash
python -c "import filecmp,glob,os,sys; ref,new='data/results/course','data/experiments/course'; bad=[os.path.basename(f) for f in sorted(glob.glob(ref+'/*.csv')) if not os.path.exists(os.path.join(new,os.path.basename(f))) or not filecmp.cmp(f,os.path.join(new,os.path.basename(f)),shallow=False)]; print('Mismatch: '+', '.join(bad) if bad else 'All course CSV files match byte-for-byte.'); sys.exit(1 if bad else 0)"
```

Do not compare `manifest.json` byte for byte: it records the git commit in `code_version`, which is empty when the project is not run inside a git checkout and differs between commits. The seven CSV tables were recorded as byte-identical after regeneration in one Linux run with Python 3.13.18; this is a recorded local check, not a guarantee for other platforms or Python versions, where last-digit differences in floating-point columns are possible. [docs/results-audit.md](docs/results-audit.md) explains which reproducibility claims we make. Two other details:

- The console table printed by `run_course.py` uses Python's float formatting, so a value that is exactly halfway between two roundings can display one digit lower than the usual rounding (for example mixed trace, LFU, 5 MiB: the console shows 184.69, the CSV stores 184.695, which rounds to 184.70). The CSV holds the raw values.
- The line endings of the Python sources are recorded through hashes in the manifests, so the files must keep LF line endings. A ZIP extraction keeps them; in a Git clone `.gitattributes` enforces them, also with `core.autocrlf=true` on Windows.

To check the committed results (tables, manifests and aggregates) run:

```bash
python scripts/audit_results.py
```

It prints one `PASS` line per check and exits non-zero on the first mismatch.

## 8. Synthetic experiments (supplementary)

Besides the course traces we generated synthetic workloads to tune H, to run an ablation of the custom policy, to analyse client fairness and to test a hotspot-drift hypothesis. These are supplementary studies; the course-trace experiment above is the primary one.

```bash
# Generate the nine synthetic workloads (3 types x 3 sizes) into a scratch directory
python -m cache_simulator.workloads --output-dir data/experiments/generated --seed 20261111

# Full pipeline: H tuning, main comparison, fairness, ablation, drift, figures
python d_experiments/run_all.py

# Quick check, written to its own directory
python d_experiments/run_all.py --scale small --output-dir data/experiments/run_all_small
```

`--scale small` shrinks only the main comparison, the fairness analysis and the ablation. The H-tuning stage always uses its fixed 1,440-request traces and the drift stage keeps its preregistered design and seeds, so this is a smaller main/ablation run, not a fully reduced pipeline. On our machine the full pipeline took about 30 seconds and the quick check about 10 seconds; timings depend on the machine.

`run_all.py` runs the stages in order and writes everything under `data/experiments/run_all` (or `--output-dir`); it never writes into `data/results/`. Its options: `--seeds` (default 20261111-20261115; used by the main comparison, fairness analysis and ablation, while the drift stage always uses its five preregistered seeds; the tuning seed 31415 is kept separate and refused here), `--scale` (`small`, `medium`, `large`; default `large`), `--half-life` (default: the value chosen by the tuning stage, which is 20; an override affects only the main comparison and the ablation, the drift stage stays at 20) and `--bar-capacity` (KiB, default 512). The stages can also be run one by one: `run_h_tuning.py`, `run_main.py`, `analyze_fairness.py`, `run_ablation.py`, `run_drift.py` and `make_plots.py`; each prints its options with `--help`.

Folders:

- `data/results/` holds the committed final results (tables, manifests and figures) and is not overwritten by these commands.
- `data/experiments/` is scratch space for reruns and can be deleted.
- `data/reference/` (course inputs), `data/generated/` (the three small synthetic workloads) and `data/tuning/` (workloads used to choose H) are input material.

Figures for the synthetic experiments are drawn with `make figures` (Linux/macOS) or `.\make.ps1 figures` (Windows). By default they are written to `data/experiments/figures/` from the committed tables in `data/results/main` and `data/results/h-tuning`.

## 9. Repository layout

```
src/cache_simulator/      simulator package (models, input_parser, engine, policies,
                          gdsf, rwcsf, metrics, output, reference_validation, workloads, cli)
tests/                    unittest suite
scripts/audit_results.py  audit of the committed results
d_experiments/course/     course-trace experiment (primary): run_course.py, make_course_plots.py
d_experiments/            synthetic experiments (supplementary): run_all.py, run_h_tuning.py, run_main.py,
                          analyze_fairness.py, run_ablation.py, run_drift.py, make_plots.py
data/reference/           course inputs and the instructor's expected outputs
data/results/             committed results, manifests and figures
docs/                     design notes, data dictionary, results and report
```
