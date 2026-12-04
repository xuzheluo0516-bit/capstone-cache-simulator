# Shared Web Cache Simulator: Design and Experimental Evaluation

**F26 Introduction to Computer Science Capstone | Five-person team | 4 December 2026**

**Abstract.** We built a trace-driven shared HTTP cache simulator and compared FIFO, LRU, LFU, the additional GreedyDual-Size-Frequency (GDSF) baseline, and our custom Recency-Weighted Cost-Size-Frequency (RW-CSF) policy. Three course traces at six cache capacities yielded 90 runs. At the standard 5 MiB capacity and fixed H = 20, GDSF had the lowest average response time on all three traces; RW-CSF ranked second, 2.9–4.5% slower than GDSF. At 10 MiB, no evictions occurred and all five policies gave identical results.

## 1. System Design and Validation

The simulator has four core components.

| Component | Responsibility |
| --- | --- |
| Resource metadata | Provides resource attributes, including object size and origin latency. |
| Cache engine | Manages shared cached contents and total capacity. |
| Replacement policy | Maintains policy-specific access information and selects objects for eviction. |
| Metric accumulators | Aggregates global and per-client metrics from each event once. |

Runs start empty and process requests in timestamp order. In all reported runs, hits take 5 ms; misses use the origin latency specified in resource metadata. Expiration is not modeled; all requests are cacheable GETs; objects larger than total capacity are not admitted. Cache-Control directives are ignored and resources do not change during a run. On a miss, the engine evicts resident objects one at a time, as many as needed, until the new object fits; an object larger than the total capacity bypasses the cache and triggers no evictions.

FIFO evicts the earliest-inserted object regardless of subsequent hits. LRU evicts the least recently accessed object. LFU starts counters at 1, increments on hits, resets after eviction/reinsertion, and breaks ties by least recent access. GreedyDual-Size-Frequency (GDSF) is an additional comparison baseline, not a course-required standard policy.

Validation includes the following checks and independent audits. The instructor reference uses 100 KiB and 5 ms; FIFO/LRU/LFU match all ten output columns, with 3/3/4 hits and 95.33/92.33/84.33 ms average response times; expected outputs cover only these policies. The independent simulator in `tests/test_course_traces.py` re-implements all five policies across 90 course-trace runs. The results audit script (`scripts/audit_results.py`) checks table completeness, shared inputs, input hashes, and recomputed aggregates; it is not a full raw-event replay of all formal results.

Six hand-calculated traces matched the command-line output. An independent event-level audit recomputed all ten global summary fields from recorded events and input metadata for 15 course runs at 5 MiB, finding no discrepancies. Synthetic replay also passed for 29 metric cells, 25 fairness cells, and 75 client rows. The audit does not reimplement victim selection or cover all formal results.

## 2. Custom Policy: RW-CSF

**Motivation.** FIFO ignores reuse, LRU ignores size and retrieval cost, and LFU never forgets old popularity. RW-CSF (Recency-Weighted Cost-Size-Frequency) targets average response time: it keeps the objects that save the most time per cached byte.

**Score.** For a resident object i at request step n, Pᵢ(n) = Fᵢ(n) · ΔTᵢ / sᵢ. Fᵢ(n) = Σⱼ 2^(−(n − nⱼ)/H) sums over the accesses j of i since it was last inserted into the cache (a re-inserted object restarts with a single access), so an access loses half its weight every H requests. ΔTᵢ = max(ℓᵢ − 5 ms, 0) is the time a hit saves, where ℓᵢ is the origin latency, and sᵢ is the size in bytes. The lowest score is evicted; ties use least recent access, then `ResourceKey`.

**Implementation.** Dictionaries keyed by `ResourceKey` store decayed frequency (float), last access step (int), and gain/size metadata (float, int). A hit updates frequency and step in average O(1) time; victim selection scans the resident keys for the minimum score in O(n) time per eviction (at most 21 catalogue objects here). State grows linearly with tracked objects. The engine owns capacity accounting and the eviction loop. GDSF uses the same value-per-byte idea, but with a cumulative count and a global inflation value L that ages entries instead of decaying frequency.

**Parameter and limits.** H = 20 requests was chosen from {5, 20, 100, 500} by a pre-set response-time rule on synthetic tuning traces (seed 31415), before the course traces were used, and was not re-tuned. RW-CSF always admits an object that fits, so one large insertion can displace several small objects, and it does not use client identity, so it has no fairness objective.

## 3. Workloads and Methodology

We evaluated three instructor-provided request traces against the same 21-resource catalogue. Each trace contains six clients. Table 1 reports requested bytes, including repeated transfers. The number of oversized requests changes with cache capacity; this column fixes the threshold at the standard 5 MiB.

**Table 1. Course trace characteristics.**

| Trace | Requests | Distinct resources | Clients | Requested data (GiB) | Requests larger than 5 MiB |
|---|---:|---:|---:|---:|---:|
| Sequential | 3,000 | 21 | 6 | 14.75 | 288 |
| Repetitive | 3,000 | 21 | 6 | 4.08 | 50 |
| Mixed | 3,000 | 21 | 6 | 13.07 | 234 |

The five most requested resources (host/path; requests) are:

- **Sequential:** `learn.university.edu/static/main.css` (148); `pypi.org/project/requests/` (148); `video.university.edu/media/networking-demo-720p.mp4` (148); `cdn.university.edu/images/campus-banner.webp` (147); `learn.university.edu/api/course/ics/announcements` (147).
- **Repetitive:** `learn.university.edu/courses/ics/lecture08.pdf` (680); `learn.university.edu/static/logo.svg` (666); `learn.university.edu/static/app.js` (630); `learn.university.edu/courses/ics/index.html` (629); `library.university.edu/articles/cache-replacement.pdf` (34).
- **Mixed:** `developer.mozilla.org/static/assets/main.css` (188); `learn.university.edu/static/main.css` (187); `learn.university.edu/static/app.js` (185); `video.university.edu/media/intro-to-os-720p.mp4` (173); `library.university.edu/articles/cache-replacement.pdf` (170).

![Figure 1. Requests per resource in each course trace.](../data/results/figures/course_workload_distribution.png)

Sequential is nearly uniform (Figure 1): each resource receives 136–148 requests. Repetitive concentrates 2,605 requests (86.8%) on four resources. Mixed has one group of 16 resources requested 150–188 times each and another five requested 59–79 times each. Our **expectation**, recorded after an exploratory trial rather than as a strict advance prediction, was that size-aware policies would benefit mixed traffic, while repetitive traffic would improve sharply when its popular large object became cacheable.

We compared FIFO, LRU, LFU, GDSF (an additional comparison baseline), and RW-CSF at the fixed H = 20. The three experiments were (1) policy comparison at 5 MiB, (2) a capacity sweep from 100 KiB to 10 MiB, and (3) per-client analysis on the mixed trace at 5 MiB: 90 runs total. The six capacity points were 100 KiB, 500 KiB, 1 MiB, 2 MiB, 5 MiB, and 10 MiB; our team added 2 MiB to the course examples. The traces are fixed and deterministic: there are no seeds, standard deviations, or significance tests, and differences below about 1% are not interpreted. Request hit rate is hits divided by requests; byte hit rate is bytes served from the cache divided by bytes requested; average response time is the mean time per request (5 ms for a hit, the origin latency for a miss); origin traffic is the total size of the objects fetched on misses. Per-client metrics use each client's own requests. The complete metrics for all 90 runs are in `data/results/course/course_runs.csv`. Evictions count removed resident objects; oversized requests count accesses to objects larger than capacity; average cache utilization averages occupied bytes divided by capacity after each request. The seven committed course CSVs were regenerated byte-for-byte in one recorded local Linux run on Python 3.13.18; see `docs/results-audit.md`.



## 4. Results

### Experiment 1: Policy comparison at 5 MiB

Table 2 gives the average response time (Figure 2). At the fixed H = 20, GDSF is fastest on all three traces. RW-CSF is second, 2.9% (sequential), 4.5% (repetitive) and 3.0% (mixed) slower than GDSF, and faster than LFU by 11.8%, 4.3% and 6.1%. GDSF also has the highest request hit rate (85.0%, 96.0%, 85.8%) and the fewest evictions (143, 53, 174, against 262, 89, 269 for RW-CSF). On the sequential trace, where popularity is almost uniform (136–148 requests per resource), FIFO and LRU evict 1,324 and 1,251 objects, GDSF only 143; size-aware scoring probably helps because it protects small, frequently requested objects from displacement by large ones.

The best policy depends on the metric. On the mixed trace, a higher request hit rate did not lower origin traffic. GDSF has the highest request hit rate (85.8%) but a lower byte hit rate (4.95%) than FIFO (5.19%), and its origin traffic is 12,726 MiB against 12,693 MiB for FIFO, a 0.26% spread. The 234 requests for videos larger than 5 MiB can never be cached and alone account for 12,426 MiB, 97.6–97.9% of origin traffic under every policy. The ranking also changes with the metric: for byte hit rate and origin traffic, GDSF is best on the sequential trace (3.84%, 14,523 MiB), RW-CSF is effectively tied with GDSF on the repetitive trace (39.45%, 2,529 MiB, against 39.43% and 2,530 MiB for GDSF), and FIFO is best on the mixed trace (5.19%, 12,693 MiB).

Table 2. Average response time (ms) at 5 MiB; lowest per trace in bold. RW-CSF is the custom policy; GDSF is an additional baseline.

| Trace | FIFO | LRU | LFU | GDSF | RW-CSF |
|---|---|---|---|---|---|
| Sequential | 260.10 | 254.39 | 223.16 | **191.28** | 196.77 |
| Repetitive | 47.40 | 44.91 | 43.35 | **39.72** | 41.50 |
| Mixed | 191.44 | 193.18 | 184.70 | **168.35** | 173.40 |

![Figure 2. Average response time and request hit rate for the five policies at 5 MiB.](../data/results/figures/course_policy_comparison_5MiB.png)

### Experiment 2: Cache capacity

Figure 3 shows average response time and request hit rate from 100 KiB to 10 MiB. The five policies are within 0.7–2.8% of each other at 100 KiB (slowest minus fastest, as a share of the slowest), diverge between 500 KiB and 2 MiB (2.1–10.6%) and differ most at 5 MiB (12.9–26.5%). At the fixed H = 20, GDSF has the lowest average response time in 13 of the 15 trace–capacity cells below 10 MiB; RW-CSF is lowest in the other two (repetitive at 100 KiB, mixed at 1 MiB), each by less than 0.1 ms, which is not a meaningful win. The mixed 1 MiB values tie when shown to one decimal place.

On the repetitive trace, the average response time falls from 170.7–174.3 ms at 2 MiB to 39.7–47.4 ms at 5 MiB. Its most requested resource, lecture08.pdf (680 of 3,000 requests), is 2.16 MiB, so it does not fit in a 2 MiB cache but fits in 5 MiB, which probably explains the jump. At 10 MiB, no eviction is needed, and all five policies give identical results (166.33, 34.18 and 141.27 ms for sequential, repetitive and mixed).

![Figure 3(a). Average response time versus cache capacity.](../data/results/figures/course_response_time_vs_capacity.png)

![Figure 3(b). Request hit rate versus cache capacity.](../data/results/figures/course_hit_rate_vs_capacity.png)

Figure 3. Average response time (top row) and request hit rate (bottom row) versus cache capacity (log scale); one column per course trace.

### Experiment 3: Per-client effects

At 5 MiB on the mixed trace (Figure 4), Jain's index of client request-hit rates ranges from 0.977 (LFU) to 0.994 (GDSF); RW-CSF scores 0.991. The slowest client is student-04 under every policy. Its average response time is 310.5 ms with RW-CSF, compared with 331.5 ms for FIFO, 335.0 ms for LRU, 344.5 ms for LFU, and 303.4 ms for GDSF. Across all six clients, RW-CSF is faster than FIFO and LRU; it is faster than LFU for four clients but slower for student-01 and student-02. GDSF is faster than RW-CSF for every client. Thus the custom policy's aggregate improvement over the required baselines does not imply the same improvement relative to every comparator or for every client.

![Figure 4. Per-client outcomes on mixed traffic at 5 MiB.](../data/results/figures/course_per_client_mixed_5MiB.png)

On the synthetic workloads (five seeds, H fixed at 20; the synthetic repeated workload is distinct from the course repetitive trace), removing the size term slows average response time by 0.26% (sequential), 1.45% (mixed) and 2.75% (repeated) relative to full RW-CSF; removing the latency term changes it by 0.03%, 0.26% and 0.21%; removing the decay changes it by −0.16%, −0.01% and −0.60%, i.e. it does not help on these workloads. These effects are small and come from synthetic data, so they are not used for any course-trace conclusion. Supplementary hotspot-drift experiments probe recency separately.



## 5. Discussion and Conclusion

**Best by metric:** Among the five formal policies at the fixed H = 20 and 5 MiB, GDSF has the lowest average response time and highest request hit rate on all three traces; it is an additional comparison baseline. RW-CSF ranks second on average response time, while byte hit rate and origin traffic rankings differ.

**Workload effects:** Uniform sequential demand limits frequency's value; repetitive demand rewards retaining popular objects; mixed demand combines popularity groups. Oversized videos constrain byte hit rates and dominate origin traffic.

**Capacity effects:** Differences are largest at 5 MiB; at 10 MiB no evictions occur and all policies give identical results.

**Client effects:** In mixed traffic, RW-CSF beats FIFO and LRU for every client, LFU for four, and GDSF for none. Aggregate gains are not universal client gains.

**Custom-policy trade-off:** On average response time at 5 MiB, RW-CSF beats the required baselines but loses to GDSF at the fixed H = 20 on all traces. It needs frequency state and a half-life parameter. H = 20 came from independent synthetic data; post-result analysis suggests it is suboptimal here, but formal results retain H = 20.

The simulator is not a live proxy, and RW-CSF has no admission control for objects that fit. The fixed traces provide no variance estimate. No policy dominates on every metric.
