# Experimental Results on the Course-Provided Traces

> Script: `d_experiments/course/run_course.py`; plots: `d_experiments/course/make_course_plots.py`;
> result tables: `data/results/course/`; figures: `data/results/figures/course_*.png`;
> fixed settings and disclosures: `d_experiments/course/COURSE_PREREGISTRATION.md`.
> Reproduce with: `python d_experiments/course/run_course.py --output-dir data/experiments/course`.

## 1. Setup
The course provides three traces (sequential, repetitive and mixed, 3000 requests each) and a single `resources.csv` (21 resources).
GDSF is an additional comparison baseline, not a standard policy required by the course.
On these three traces we run FIFO, LRU, LFU, GDSF and RW-CSF at six capacities: 100 KiB, 500 KiB, 1 MiB, 2 MiB,
**5 MiB (the course standard capacity)** and 10 MiB, for 90 runs in total. The traces are fixed files and the results are fully deterministic, with no seeds or standard deviations,
and no significance tests were run, so differences below about 1% are not treated as real differences.

**H is fixed at 20 and was not re-tuned on these three traces.** It was chosen on the synthetic tuning traces by a pre-set rule.
A post-hoc diagnostic shows this value is too small for the course traces (Section 5); we report it as is and do not replace it.

Definitions of the added metrics: evictions = total number of evicted resources; oversized requests = number of requests for a resource larger than the cache capacity;
average cache utilization = the fraction of the capacity occupied after each request is processed, averaged over all requests.
These three are now computed by the simulator core's `MetricsAccumulator`, and the command line's `--mode summary` also prints them; in the first trial runs the experiment script computed them itself from the engine events, and after switching to the core every course result table was byte-for-byte unchanged.

## 2. Workload characteristics (the 7 items the course requires)
| Workload | Requests | Distinct resources | Clients | Requested data (GiB) | Requests larger than 5 MiB |
|---|---|---|---|---|---|
| sequential | 3000 | 21 | 6 | 14.75 | 288 |
| repetitive | 3000 | 21 | 6 | 4.08 | 50 |
| mixed | 3000 | 21 | 6 | 13.07 | 234 |

The five most requested resources:

| Workload | Top five resources (requests) |
|---|---|
| sequential | learn.university.edu/static/main.css (148); pypi.org/project/requests/ (148); video.university.edu/media/networking-demo-720p.mp4 (148); cdn.university.edu/images/campus-banner.webp (147); learn.university.edu/api/course/ics/announcements (147) |
| repetitive | learn.university.edu/courses/ics/lecture08.pdf (680); learn.university.edu/static/logo.svg (666); learn.university.edu/static/app.js (630); learn.university.edu/courses/ics/index.html (629); library.university.edu/articles/cache-replacement.pdf (34) |
| mixed | developer.mozilla.org/static/assets/main.css (188); learn.university.edu/static/main.css (187); learn.university.edu/static/app.js (185); video.university.edu/media/intro-to-os-720p.mp4 (173); library.university.edu/articles/cache-replacement.pdf (170) |

Figure: `course_workload_distribution.png` (requests per resource in each workload; dark bars are resources larger than 5 MiB, which can never be cached).

- **Sequential is not "almost no repetition":** all 21 resources receive between 136 and 148 requests, so popularity is close to uniform with no standout popular resource.
- **Repetitive is highly concentrated:** the top 4 resources account for 2605 requests (86.8%). Among them lecture08.pdf is 2.16 MiB,
  larger than a 2 MiB cache, so it does not fit at any capacity up to 2 MiB.
- **Mixed:** 16 resources receive about 150 to 188 requests each, and the other 5 receive about 59 to 79 each.
- The two videos (about 42 MiB and 57 MiB) are larger than every capacity tier and cause 288 and 234 never-cacheable requests in sequential and mixed respectively,
  so most of the requested bytes in these two workloads can only be fetched from the origin: under LRU at 5 MiB the total byte-miss rate (the share of requested bytes fetched from the origin) is 97% for sequential and 94.8% for mixed.

## 3. Expectations derived from the characteristics
These expectations were written after one exploratory trial run and are not confirmatory predictions (see `d_experiments/course/COURSE_PREREGISTRATION.md`):
sequential popularity is uniform, so size and latency information should be more useful than frequency; repetitive should show a cliff between 2 MiB and 5 MiB;
in mixed, size-aware policies should lead; the two videos keep the byte hit rate very low and make origin traffic almost independent of the policy.

## 4. Results

### 4.1 Policy comparison (5 MiB, the course standard capacity)
| Workload | Policy | Avg response (ms) | Request hit rate | Byte hit rate | Origin traffic (MiB) | Evictions | Oversized requests | Avg utilization |
|---|---|---|---|---|---|---|---|---|
| sequential | FIFO | 260.10 | 45.7% | 2.9% | 14671 | 1324 | 288 | 77.0% |
| sequential | LRU | 254.39 | 48.2% | 3.0% | 14646 | 1251 | 288 | 80.4% |
| sequential | LFU | 223.16 | 65.7% | 3.2% | 14615 | 724 | 288 | 69.9% |
| sequential | GDSF | **191.28** | 85.0% | 3.8% | 14523 | 143 | 288 | 84.6% |
| sequential | RW-CSF | 196.77 | 81.1% | 3.6% | 14557 | 262 | 288 | 82.8% |
| repetitive | FIFO | 47.40 | 91.8% | 38.8% | 2558 | 184 | 50 | 82.3% |
| repetitive | LRU | 44.91 | 92.9% | 39.3% | 2534 | 151 | 50 | 81.3% |
| repetitive | LFU | 43.35 | 94.0% | 39.4% | 2530 | 117 | 50 | 77.6% |
| repetitive | GDSF | **39.72** | 96.0% | 39.4% | 2530 | 53 | 50 | 80.7% |
| repetitive | RW-CSF | 41.50 | 94.9% | 39.4% | 2529 | 89 | 50 | 82.7% |
| mixed | FIFO | 191.44 | 69.5% | 5.2% | 12693 | 672 | 234 | 80.6% |
| mixed | LRU | 193.18 | 68.5% | 5.2% | 12697 | 699 | 234 | 78.4% |
| mixed | LFU | 184.70 | 78.7% | 5.0% | 12715 | 389 | 234 | 84.0% |
| mixed | GDSF | **168.35** | 85.8% | 4.9% | 12726 | 174 | 234 | 79.2% |
| mixed | RW-CSF | 173.40 | 82.6% | 5.0% | 12726 | 269 | 234 | 76.9% |

Figure: `course_policy_comparison_5MiB.png`. The lowest average response time in each workload is in bold.

### 4.2 Effect of capacity (average response time, ms)
| Workload | Capacity | FIFO | LRU | LFU | GDSF | RW-CSF |
|---|---|---|---|---|---|---|
| sequential | 100K | 325.1 | 325.1 | 327.5 | **322.2** | 322.3 |
| sequential | 500K | 294.8 | 294.8 | 289.5 | **272.5** | 283.1 |
| sequential | 1M | 285.3 | 285.3 | 282.7 | **263.9** | 267.8 |
| sequential | 2M | 295.2 | 295.2 | 273.6 | **268.0** | 270.1 |
| sequential | 5M | 260.1 | 254.4 | 223.2 | **191.3** | 196.8 |
| sequential | 10M | **166.3** | **166.3** | **166.3** | **166.3** | **166.3** |
| repetitive | 100K | 206.6 | 206.0 | 205.4 | 205.3 | **205.2** |
| repetitive | 500K | 185.0 | 182.2 | 181.1 | **177.5** | 178.9 |
| repetitive | 1M | 180.2 | 178.0 | 176.1 | **173.8** | 175.8 |
| repetitive | 2M | 174.3 | 174.1 | 173.1 | **170.7** | 172.2 |
| repetitive | 5M | 47.4 | 44.9 | 43.4 | **39.7** | 41.5 |
| repetitive | 10M | **34.2** | **34.2** | **34.2** | **34.2** | **34.2** |
| mixed | 100K | 309.5 | 309.2 | 306.9 | **301.0** | 301.0 |
| mixed | 500K | 285.1 | 284.0 | 291.4 | **260.5** | 261.1 |
| mixed | 1M | 274.5 | 272.2 | 260.3 | 246.4 | **246.4** |
| mixed | 2M | 258.3 | 257.1 | 250.7 | **233.0** | 235.0 |
| mixed | 5M | 191.4 | 193.2 | 184.7 | **168.4** | 173.4 |
| mixed | 10M | **141.3** | **141.3** | **141.3** | **141.3** | **141.3** |

Figures: `course_response_time_vs_capacity.png`, `course_hit_rate_vs_capacity.png`, `course_evictions_vs_capacity.png`.
At 1 MiB in mixed, GDSF and RW-CSF are the same (to one decimal place); in repetitive at 100 KiB, the fastest and slowest policies differ by about 0.7% (205.2 versus 206.6 ms).

### 4.3 Effect on individual clients (mixed, 5 MiB)
Figure: `course_per_client_mixed_5MiB.png`; data: `course_clients.csv`, `course_fairness.csv`.

| Policy | Jain index (per-client request hit rate) | Worst client | Worst-client avg response (ms) |
|---|---|---|---|
| FIFO | 0.989 | student-04 | 331.5 |
| LRU | 0.983 | student-04 | 335.0 |
| LFU | 0.977 | student-04 | 344.5 |
| GDSF | 0.994 | student-04 | 303.4 |
| RW-CSF | 0.991 | student-04 | 310.5 |

Relative to LRU, RW-CSF lowers the average response time of **every** client, by 14.7 ms (student-01) up to 27.9 ms (student-05);
relative to GDSF, every client is 2.0 to 13.6 ms slower; relative to LFU, student-01 and student-02 are instead slower
by 8.9 ms and 4.9 ms, while the other four clients are 18.7 to 34.0 ms faster.

## 5. Diagnostic: RW-CSF and H (exploratory, not used to choose H)
| Workload | H=5 | H=20 (formal) | H=100 | H=500 | H=∞ | GDSF |
|---|---|---|---|---|---|---|
| sequential | 214.1 | 196.8 | 191.3 | 191.3 | 191.3 | 191.3 |
| repetitive | 43.7 | 41.5 | 39.9 | 39.5 | 39.4 | 39.7 |
| mixed | 182.1 | 173.4 | 167.8 | 167.0 | 166.9 | 168.4 |

(Average response time in ms at 5 MiB; the full results are in `course_h_sensitivity.csv`.)
`scripts/audit_results.py` recomputes, for all 90 rows of this exploratory table and from the raw traces with an independent RW-CSF computation path,
`average_response_ms` and `request_hit_rate`; so besides its structure and parameters, the values of this table are also covered by the audit.
From H=5 to ∞, the average response time changes by 12.0% for sequential, 11.0% for repetitive and 9.1% for mixed; at H ≥ 100 RW-CSF and GDSF are essentially the same,
and H=∞ (no decay) is even slightly better than GDSF on mixed and repetitive. This shows that:
1. The popularity distribution of these three traces is stable, so there is nothing for decay to "forget", and the fixed H=20 instead throws away useful historical frequency,
   which is why RW-CSF is 2.9% to 4.5% slower than GDSF in the formal results.
2. The earlier finding on synthetic workloads that "RW-CSF is insensitive to H (four values differ by only 0.4%)" **does not generalize**: on the course traces the effect of H is about 9% to 12%.
3. This agrees with the earlier ablation and drift results: decay is useful only in workloads whose hot spots drift, and is a cost in workloads with stable popularity.

We did not change the formal H to 100, because that value would be chosen after seeing the results on these traces. If the team decides to use H=100,
the report must state that "H was re-selected on the course traces" and give the selection process together with this table.

## 6. Answers to the course's five questions
1. **Which policy is best, and by which metric?** By average response time and request hit rate, GDSF is best on all three workloads at 5 MiB;
   RW-CSF is second, slower than GDSF by 2.9% (sequential), 4.5% (repetitive) and 3.0% (mixed),
   faster than LFU by 11.8%, 4.3% and 6.1%, faster than LRU by 22.7%, 7.6% and 10.2%, and faster than FIFO by 24.3%, 12.5% and 9.4%.
   Among the 15 (workload, capacity) combinations below 10 MiB across the six capacities, RW-CSF is always first or second.
   By byte hit rate and origin traffic there is almost no difference between policies (at 5 MiB the byte hit rate of sequential and mixed is only 3% to 5%).
2. **How do workload characteristics affect policy performance?** Sequential has uniform popularity and many large files, and the gap between policies is largest (at 5 MiB, FIFO 260 ms versus GDSF 191 ms);
   frequency information helps only a little, and the size-aware GDSF and RW-CSF benefit most. In repetitive, 4 popular resources account for 87%,
   so as soon as the popular resources fit (5 MiB) every policy drops sharply and the gap between policies shrinks to 47 versus 40 ms;
   mixed lies in between. The two uncacheable videos keep the byte hit rate of sequential and mixed very low.
3. **How does increasing the capacity change the relative performance?** With a very small capacity (100 KiB) almost nothing fits and the spread between policies is small (0.7% to 2.8%: repetitive about 0.7%, sequential about 1.6% and mixed about 2.8%);
   at medium capacities (500 KiB to 5 MiB) the gap is largest; repetitive drops cliff-like between 2 MiB and 5 MiB
   (172 versus 41 ms, because the 2.16 MiB lecture08.pdf finally fits); at 10 MiB every cacheable resource fits,
   and the five policies are exactly the same (166.3, 34.2 and 141.3 ms).
4. **Does the overall improvement benefit all clients equally?** Not equally, but relative to LRU every client benefits (see 4.3).
   In mixed at 5 MiB the clients are fairly similar, with Jain's index from 0.977 to 0.994, and the worst client under every policy is student-04.
   Sequential differs much more: at 5 MiB FIFO is 0.670 and LRU 0.624, while LFU is 0.952, GDSF 0.997 and RW-CSF 0.990;
   from 500 KiB to 2 MiB, Jain's index is about 0.56 to 0.58 for FIFO/LRU and about 0.91 to 0.95 for GDSF/RW-CSF.
   That is, the size-aware policies (GDSF, RW-CSF) clearly make the clients more balanced on sequential.
5. **What trade-offs does the custom policy bring?** On the course traces RW-CSF does not beat GDSF (2.9% to 4.5% slower),
   and is better than FIFO, LRU and LFU; the extra cost is that each resource must store its decayed frequency and last access number,
   and H must be chosen. H=20 is too small on these three traces and evicts more at each decision than GDSF (at 5 MiB, 89 to 269 evictions versus 53 to 174 for GDSF).
   We did not implement admission rejection, so a large file still displaces other resources when it is inserted.

### Supplementary questions
- **Does the policy with the highest hit rate have the fewest evictions?** Yes. At 5 MiB, GDSF has both the highest hit rate and the fewest evictions on all three workloads.
- **Does a higher hit rate mean less origin traffic?** Not necessarily. In mixed at 5 MiB, GDSF has the highest hit rate (85.8%)
  but the largest origin traffic (12726 MiB, versus 12693 MiB for FIFO); the gap is only 0.3%, because 97.6% to 97.9% of the origin traffic comes from the uncacheable videos.
- **How does resource size affect replacement?** Size-normalized policies (GDSF, RW-CSF) tend to keep small, frequently used resources, so they have a high hit rate and few evictions;
  large files are evicted first, but the byte hit rate does not improve as a result (see the tables).
- **How do oversized resources affect the hit rate and the byte hit rate?** Each request for them is a miss and takes no cache space, which lowers the ceiling of the hit rate
  (9.6% of the requests in sequential, 7.8% in mixed and 1.7% in repetitive can never hit) and makes the byte hit rate far lower than the request hit rate.

## Validation
`tests/test_course_traces.py` contains an independently rewritten simulator: FIFO, LRU and LFU are written according to the course text, and GDSF and RW-CSF according to their definitions,
with RW-CSF's decayed frequency computed by an explicit sum over the access history (the policy class uses an incremental update). On all 90 (workload, capacity, policy) combinations,
its hits, origin traffic, evictions, oversized requests, average response time, average cache utilization, hit rate and byte hit rate all agree with the experimental results.
`scripts/audit_results.py` now also audits `data/results/course/` (the manifest, input file hashes, source hashes and the completeness of each table).

## 7. Limitations
- The traces are fixed and there are no repeated runs, so there are no standard deviations or significance tests; differences within about 1% cannot be interpreted.
- H=20 comes from synthetic traces and is too small for these three traces (Section 5). The diagnostic in Section 5 was made after seeing the results and is used only for explanation.
- The capacity tiers were chosen by us following the course examples (the sixth tier, 2 MiB, is our addition).
- Fairness is described only with Jain's index (over each client's request hit rate) and the worst client; no further client-level analysis was done.
- Admission rejection is not implemented.
