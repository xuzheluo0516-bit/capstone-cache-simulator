# Shared Web Cache Simulator

A trace-driven simulator of a shared HTTP cache (F26 Introduction to Computer Science capstone). Several clients share one cache of limited capacity; the simulator replays a request trace against it, applies a replacement policy, and reports performance both globally and per client. It does not implement an HTTP proxy or open network connections.

Five replacement policies are implemented:

| CLI name | Policy | Role |
| --- | --- | --- |
| `FIFO` | First-In, First-Out | Course-required standard policy |
| `LRU` | Least Recently Used | Course-required standard policy |
| `LFU` | Least Frequently Used (ties: least recently used) | Course-required standard policy |
| `GDSF` | GreedyDual-Size-Frequency | Additional comparison baseline (not required by the course) |
| `CUSTOM` | **RW-CSF**, Recency-Weighted Cost-Size-Frequency | Our custom policy |

```
 resources.csv --+
                 +--> input parser --> shared cache engine --> metrics --> output
 requests.csv ---+     (validation)     |  capacity, hits,      (global +    - per-request event CSV
                                        |  misses, eviction      per client) - summary statistics
                                        +-- policy: FIFO | LRU | LFU | GDSF | RW-CSF
```

## Quick start

Requires Python 3.11 or newer; the simulator itself uses only the standard library. See [HOWTO.md](HOWTO.md) for the full installation, command-line and experiment instructions.

```bash
python -m pip install -e .
# Mixed course trace, 5 MiB cache, custom policy, summary statistics
python -m cache_simulator --resources data/reference/resources.csv \
  --requests data/reference/requests_mixed.csv \
  --capacity 5242880 --policy CUSTOM --mode summary
python -m unittest discover -s tests -t .      # run the test suite
```

## Repository layout

```
src/cache_simulator/   simulator package
  models.py              resource, request and cache-key types
  input_parser.py        CSV parsing and validation
  engine.py              shared cache engine and per-request results
  policies.py            FIFO, LRU, LFU
  gdsf.py                GDSF comparison baseline
  rwcsf.py               RW-CSF custom policy
  metrics.py             global and per-client metrics
  output.py              event CSV and summary output
  reference_validation.py  comparison with the instructor's expected outputs
  workloads.py           reproducible synthetic workload generator
  experiments.py         batch-run helper used by d_experiments/
  cli.py, __main__.py    command line (python -m cache_simulator)
d_experiments/         experiment scripts (tuning, main grid, ablation, drift, plots)
d_experiments/course/  experiment on the three course traces
scripts/audit_results.py  audit of the committed results
tests/                 unittest suite
data/reference/        course resources.csv, reference trace, the three course traces
data/results/          committed result tables, manifests and figures
docs/                  design notes, data dictionary, results and audit documents
```

## Architecture and implementation

**Input.** `resources.csv` gives each resource's size and origin latency; the request trace gives time-ordered requests from several clients. A resource is identified by `(scheme, host, path)`. Both files are parsed with a standard CSV reader and validated.

**Cache engine.** Requests are processed sequentially from an empty cache. A hit is served at a fixed, configurable latency (5 ms in the course setup). A miss costs the resource's origin latency and generates origin traffic equal to its size. When a fitting resource does not have enough free space, the policy chooses victims one after another until it does. A resource larger than the total capacity is never stored and is fetched from the origin every time. All requests are treated as cacheable GET requests; expiry and `Cache-Control` are ignored.

**Metrics.** Computed globally and per client:

- Request hit ratio, byte hit ratio, average response time, origin-server traffic.
- **Cache evictions**: total number of resources evicted (a request that evicts two resources counts two).
- **Oversized requests**: number of requests whose resource is larger than the cache capacity.
- **Average cache utilization**: bytes in use after each request divided by capacity, averaged over all requests.

Exact definitions are in [docs/data_dictionary.md](docs/data_dictionary.md).

**Output.** By default the command line prints the per-request event table in the instructor's reference format. With `--mode summary` it prints the metrics instead (`--format json` for machine-readable output).

## Design choices

**Standard policies.** FIFO ignores hits. LRU evicts the least recently accessed resource. LFU starts a resource's counter at 1 on insertion, increments it on every hit, evicts the lowest count (ties: least recently used), and resets the counter if an evicted resource is inserted again.

**RW-CSF.** Each cached resource `i` gets a retention score `P_i(n) = F_i(n) * dT_i / s_i`. `F_i` is an access count whose weight halves every `H` requests (recency), `dT_i = max(origin latency - hit latency, 0)` is the time one hit saves, and `s_i` is the size. The resource with the lowest score is evicted, so the cache keeps what saves the most time per byte. The target metric is average response time. `GDSF` uses the same value-per-byte idea but ages entries with a global inflation value instead of decay. See [docs/custom-policy-design.md](docs/custom-policy-design.md).

**Half-life.** `H = 20` requests was chosen on independent synthetic tuning traces (seed 31415) before the course traces were used, and was not re-tuned on them.

**Admission.** RW-CSF always admits a resource that fits (`should_admit` always returns true); it has no admission rejection, so one large insertion can still displace several small resources.

## Validation and reproducibility

- **Reference trace.** With the 100 KiB capacity and 5 ms hit latency, FIFO, LRU and LFU match the instructor's expected outputs request by request (`python -m cache_simulator.reference_validation`). These expected outputs exist only for the three standard policies; GDSF and RW-CSF are not covered by them.
- **Independent re-simulation.** `tests/test_course_traces.py` contains a separate re-implementation of all five policies and checks every one of the 90 course-trace runs against it.
- **Result audit.** `scripts/audit_results.py` checks the committed tables for completeness, duplicates, shared inputs and recomputed aggregates, and checks that the manifests record input hashes, source hashes, parameters and package versions.
- **Reproducibility.** The recorded byte-for-byte regeneration of the committed tables is a Linux run on Python 3.13.18. CI runs the tests on Python 3.11, 3.12 and 3.13, which is not the same as regenerating and comparing the tables on each version. Cross-platform floating-point details and the evidence levels are in [docs/results-audit.md](docs/results-audit.md).

## Experimental evaluation and results

**Course traces (primary).** Three provided traces (sequential, repetitive, mixed; 3000 requests each, 21 resources, 6 clients), five policies and six capacities (100 KiB, 500 KiB, 1 MiB, 2 MiB, 5 MiB, 10 MiB): 90 runs. Run with `python d_experiments/course/run_course.py --output-dir data/experiments/course`; tables are in `data/results/course/`.

Average response time at the standard 5 MiB capacity (ms, lower is better):

| Workload | FIFO | LRU | LFU | GDSF | RW-CSF |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sequential | 260.10 | 254.39 | 223.16 | **191.28** | 196.77 |
| Repetitive | 47.40 | 44.91 | 43.35 | **39.72** | 41.50 |
| Mixed | 191.44 | 193.18 | 184.69 | **168.35** | 173.40 |

GDSF has the lowest average response time on all three traces and RW-CSF is second, 2.9%, 4.5% and 3.0% slower than GDSF. RW-CSF beats FIFO, LRU and LFU here, but it does not beat the GDSF baseline. Results are deterministic traces without significance tests.

![Policy comparison at 5 MiB](data/results/figures/course_policy_comparison_5MiB.png)
![Response time versus cache capacity](data/results/figures/course_response_time_vs_capacity.png)
![Per-client performance, mixed trace, 5 MiB](data/results/figures/course_per_client_mixed_5MiB.png)
![Workload characterization](data/results/figures/course_workload_distribution.png)

Full numbers and discussion: [docs/course-trace-results.md](docs/course-trace-results.md).

**Synthetic workloads (supplementary).** Generated traces with five seeds support half-life tuning, an ablation of RW-CSF's factors, a client-fairness analysis and a hotspot-drift test. They are additional studies, not a replacement for the course-trace experiment. Scripts are in `d_experiments/`, results in `data/results/`.

## Limitations

- The simulator replays traces; there is no real proxy, network or HTTP behaviour, and expiry and `Cache-Control` are ignored.
- RW-CSF has no admission rejection and does not use client identity, so it does not target fairness directly. It was behind GDSF on all three course traces.
- Strategies depend on resource size, latency and access pattern; the results are for these traces and capacities only.
- RW-CSF's decay uses `2.0 ** x`, which relies on the platform's math library. No difference was observed across the runs we made, but this is an observation, not a guarantee.
- The `code_version` in the committed drift manifest was added after the fact, and the surviving logs do not prove which run produced the final drift manifest. See [docs/results-audit.md](docs/results-audit.md).

## Further documentation

- [HOWTO.md](HOWTO.md): installation, command line, running experiments
- [docs/technical-report.md](docs/technical-report.md) ([PDF](docs/technical-report.pdf)): technical report
- [docs/custom-policy-design.md](docs/custom-policy-design.md): RW-CSF design
- [docs/experiments.md](docs/experiments.md): experiment methodology
- [docs/data_dictionary.md](docs/data_dictionary.md): file formats and metric definitions
- [docs/course-trace-results.md](docs/course-trace-results.md): course-trace results
- [docs/results-audit.md](docs/results-audit.md): audit and reproducibility
