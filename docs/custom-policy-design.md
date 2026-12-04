# Custom Policy Design: RW-CSF (Recency-Weighted Cost-Size-Frequency)

> Corresponds to Issue #10 (design document, runnable implementation, tests, statement of limitations).
> Implementation: `src/cache_simulator/rwcsf.py`, CLI name `CUSTOM`; tests: `tests/test_rwcsf.py`.
> Comparison baseline: `src/cache_simulator/gdsf.py` (CLI name `GDSF`); tests: `tests/test_gdsf.py`.

## 1. Optimization goal

**Primary goal: average response time** (course model: a hit costs 5 ms, a miss costs the origin latency).

We also report request hit rate, byte hit rate, origin traffic and per-client results.
RW-CSF is not required to win on every metric or every workload; the aim is to show under which conditions it does better and what it costs.

Motivation (resources in a shared cache are not equally valuable):

- FIFO and LRU ignore resource size and origin latency.
- LFU's cumulative count never decays, so formerly popular resources can occupy the cache for a long time.
- One large file can displace several "small but slow" popular pages at once.

The idea behind RW-CSF: treat cache space as limited capital and keep the resources that currently save the most time per byte of cache they occupy.

## 2. Policy definition

For a resource $i$ in the cache, at the $n$-th request:

$$P_i(n)=\frac{F_i(n)\cdot \Delta T_i}{s_i},\qquad
F_i(n)=\sum_{j\in A_i}2^{-(n-n_j)/H},\qquad
\Delta T_i=\max(\ell_i-h,\,0)$$

- $F_i$: recency-weighted access count. Each access counts 1, and its weight halves every $H$ requests.
- $\ell_i$: the resource's origin latency; $h$: the hit latency (fixed at 5 ms by the course).
- $\Delta T_i$: the time one hit actually saves.
- $s_i$: resource size in bytes.
- **Evict the resource with the smallest $P$.** Ties go to the least recently accessed resource; remaining ties are broken by `ResourceKey` order (for determinism).
- A zero-byte resource has $P=\infty$ (evicting it frees no space, so it is chosen only when no other resource is in the cache).

$H$ is measured in **requests**, not in time.

### Incremental update (how it is implemented)

- Insertion: $F\leftarrow 1$, record $n_{last}\leftarrow n$.
- Hit: $F\leftarrow F\cdot 2^{-(n-n_{last})/H}+1$, $n_{last}\leftarrow n$.
- Eviction: the resource's record is deleted (consistent with the course LFU, history is cleared after eviction).

## 3. Data structures

One record per resource in the cache:

| Field | Meaning |
|---|---|
| `F` | Decayed frequency as of the last access |
| `last` ($n_{last}$) | Request number of the last access (also used as the "least recently accessed" tie-breaker) |
| `(ΔT, s)` | Gain and size, read in by `should_admit(resource)` |

For most callbacks the engine passes only the key and the step, so the resource's size and latency are recorded in `should_admit` (which **always returns True**).
They can also be supplied through the `resources=` constructor argument.

Optional parameters (for experiments):

| Parameter | Default | Meaning |
|---|---|---|
| `half_life` | 20.0 | Half-life $H$ (in requests); `math.inf` means no decay |
| `hit_latency_ms` | 5.0 | Same as the engine |
| `use_latency` | True | When False, $\Delta T$ is set to 1 (for ablation) |
| `use_size` | True | When False, $s$ is set to 1 (for ablation) |
| `inherit` | False | When True, an evicted resource goes into a "forgotten" table; when it returns, its old count is decayed first and then incremented by 1 |
| `forget_limit` | 1000 | Maximum size of the forgotten table |

## 4. Pseudocode

```text
on should_admit(resource, n):
    info[resource.key] = (max(resource.origin_latency - h, 0), resource.size)
    return True                      # no admission rejection

on insert(key, n):
    F[key] = 1;  last[key] = n

on hit(key, n):
    F[key] = F[key] * 2**(-(n - last[key]) / H) + 1
    last[key] = n

select_victim(resident_keys, n):
    for key in resident_keys:
        P[key] = F[key] * 2**(-(n - last[key]) / H) * dT[key] / size[key]
    return argmin over key of (P[key], last[key], key)

on evict(key, n):
    delete F[key], last[key]
```

## 5. Hand-calculated example

Setup: capacity 100 KiB, hit latency 5 ms, $H=10$, every resource 30 KiB.
Resources A, C and D have an origin latency of 105 ms ($\Delta T=100$); resource B has an origin latency of 35 ms ($\Delta T=30$).
The request sequence is A, A, A, B, B, C, D. At step 7, when D is requested, the cache holds A, B and C, so one must be evicted.

| Resource | LRU basis | LFU basis | RW-CSF ($n=7$) |
|---|---|---|---|
| A | Last accessed at step 3 (longest ago) | Frequency 3 | $F=2^{-0.6}+2^{-0.5}+2^{-0.4}\approx2.12$, $P\approx7.08$ |
| B | Last accessed at step 5 | Frequency 2 | $F=2^{-0.3}+2^{-0.2}\approx1.68$, $P\approx1.68$ |
| C | Last accessed at step 6 | Frequency 1 | $F=2^{-0.1}\approx0.93$, $P\approx3.11$ |
| Evicted | A | C | **B** |

In this example the size $s$ in $P$ is taken in KiB (30); measuring it in bytes would multiply every $P$ by the same constant and change nothing about the ranking.

The three policies evict three different resources. RW-CSF evicts B because one hit on B saves only 30 ms while B occupies as much space as the others.
This example is implemented as a unit test (`tests/test_rwcsf.py`).

## 6. How it differs from the three standard policies

| Policy | Basis | Information it cannot see |
|---|---|---|
| FIFO | Order of entry into the cache | Accesses, size, latency |
| LRU | Most recent access | Access count, size, latency |
| LFU | Cumulative access count (reset after eviction) | Recency, size, latency |
| **RW-CSF** | Decayed frequency × hit gain ÷ size | `client_id` and real time (it uses only the request number); it uses four kinds of information: recency, frequency, size and latency |

Difference from GDSF: GDSF uses cumulative frequency and ages entries with an inflation value $L$; RW-CSF has no $L$ and uses exponential decay so that old hot spots fade on their own. Both use the same hit gain $\Delta T=\max(\ell-h,0)$ and the same size $s$, so the comparison differs only in how frequency is accumulated and how aging is done.
RW-CSF can be summarized as "extending LRFU's decayed frequency to Web resources of varying size and latency, with $\Delta T/s$ as the weight".
The idea is not new (see GreedyDual-Size/GDSF and LRFU); the combination and its justification are this project's own.

Sanity properties (covered by existing tests): with $\Delta T=1,\ s=1,\ H\to\infty$, RW-CSF produces the same eviction order as LFU; with $\Delta T=1,\ s=1,\ H=1$, it matches LRU.

## 7. Strengths, weaknesses and where it applies

The "may be better / may be worse" cases below are expectations from design time. Whether they hold is decided by the experimental results, and they are not presented as conclusions in advance.

**Cases where it may do better**

- Mixed workloads with large-file consumers: a large file has a low $\Delta T/s$ and is evicted quickly, so small but slow popular pages stay longer.
- Workloads with drifting hot spots: old hot spots decay naturally instead of being held in place by their historical counts, as in LFU.
- Workloads with widely varying resource sizes and latencies: LRU and LFU cannot see this information.

**Cases where it may do worse**

- All resources have similar size and latency and the repetition pattern is stable: the advantage disappears and it behaves like a compromise between LRU and LFU.
- Byte hit rate: the policy favors small, slow resources, so its byte hit rate may be lower than LFU's.
- Individual clients that consume large files: average response time improves overall, but such clients may get worse. This is a direct expression of the trade-off.
- Sensitivity to $H$: a poorly chosen value may degrade performance. On the synthetic tuning traces, the four candidate values of $H$ differ by only about 0.4% (see §9), but this finding **does not generalize**: on the three course traces, varying $H$ from 5 to ∞ changes the average response time at 5 MiB by about 9% to 12% relative to the H=∞ result (an exploratory result; see Section 5 of `docs/course-trace-results.md`).

## 8. Limitations

1. **A large file still displaces others at the moment of insertion.** The policy can only make it the first to be evicted next time; it cannot prevent this insertion. Preventing it would require admission rejection.
2. **No admission rejection.** `should_admit` always returns True. The course statement is ambiguous about whether a custom policy may reject admission, so this must be confirmed with the TA; until it is, no policy may rely on admission rejection (see `docs/interface_v1.md` §3.3). RW-CSF does not use rejection. The `admission` switch is **not implemented** in the code and appears only in the discussion.
3. **Fairness is not part of the policy.** The interface callbacks do not receive `client_id`. Fairness is evaluated only in the analysis stage (per-client hit rate and average response time, worst-client response time, Jain's index).
4. **$H$ was selected on synthetic workloads.** Real traffic may differ; the report must state this clearly.
5. **Design and tuning used synthetic workloads only.** The design-time experiments and the choice of $H$ in this document use synthetic traces; results on the three course traces are in `docs/course-trace-results.md`.
6. **Policy scoring depends on the fixed 5 ms hit latency.** `hit_latency_ms` defaults to 5.0 and must match the engine. The command-line option `python -m cache_simulator --hit-latency X` changes only the engine and is **not** passed to the policy (the policy is constructed with the default 5.0). This is harmless under the course-required 5 ms; when changing that option, the policy parameter must be changed to match.

## 9. Choosing and recording $H$

**Rule fixed in advance (written down before running):** $H\in\{5,20,100,500\}$. On the tuning traces (seed 31415, different from the formal experiment seeds 20261111–20261115), all three workloads and all five capacities are run. For each workload, the average response time is first averaged over the capacities and then averaged over the three workloads; the smallest value wins, and a tie goes to the smaller $H$. Once chosen, $H$ is fixed and is not adjusted per workload.

**Tuning results (seed 31415, large):**

| $H$ | Average response time (ms) |
|---|---|
| 5 | 88.3518 |
| 20 | 87.9753 |
| 100 | 88.2438 |
| 500 | 88.2106 |

By the rule, $H=20$ was selected. The four values differ by only about 0.4%, which shows that RW-CSF is insensitive to $H$ within these four values on these traces. The choice of 20 rests on a tiny difference and should not be read as "20 is clearly optimal".

Reproduction command:

```text
python d_experiments/run_h_tuning.py --output-dir data/experiments/h-dry-run
```

**Parameter traceability:** the batch experiments write $H$ into each run's `manifest.json` under `policy_parameters.CUSTOM.half_life`, so every result can be traced back to the $H$ it used. The batch experiment command `python -m cache_simulator.experiments` accepts it through `--policy-parameters-json`. The default `DEFAULT_HALF_LIFE = 20.0` in `rwcsf.py` matches the selected value.

Note: on the 15-request reference trace, decay has little effect. The trace spans 15 requests, so at the last request the oldest possible access (request 1) is 14 requests old and its weight at $H=20$ is still about 62%; the longest gap between consecutive accesses to the same resource is 6 requests; the tuning traces and the synthetic formal-experiment traces have 1440 requests and the course traces have 3000, so decay at $H=20$ genuinely takes effect there.

## 10. Test coverage

`tests/test_rwcsf.py` (21 tests) covers: hand-calculated priorities and the hand-calculated sequence (RW-CSF evicts B, LRU evicts A, LFU evicts C); two degenerate equivalence properties ($H=\infty$ is equivalent to LFU, $H=1$ to LRU); eviction first of resources with low latency gain, large size, or no latency gain; zero-byte resources; each switch; `inherit` and `forget_limit`; always-admit behavior; a clear error when size or latency information is missing; constructor parameter validation; `reset`; errors for duplicate insertion and untracked keys; reference-trace invariants; and identical results to LRU when the cache is large enough.
`tests/test_gdsf.py` (19 tests) covers the GDSF baseline's hand-calculated key values, aging, ties, zero-byte resources and constructor parameter validation.

## 11. Relationship to other parts of the project

- It uses the same capacities, latency and statistics model as Issues #5 and #8.
- Formal comparison on synthetic workloads: FIFO, LRU, LFU, GDSF and RW-CSF × three workloads × five capacities × five seeds; the ablations (removing latency, removing size, removing decay) are run at a fixed $H$.
- Formal comparison on the course traces: five policies × three traces × six capacities, 90 runs in total; see `docs/course-trace-results.md`.
- Experiment scripts are in `d_experiments/` and `d_experiments/course/`; committed result tables are in `data/results/` (synthetic workloads) and `data/results/course/` (course traces), and figures are in `data/results/figures/`.
