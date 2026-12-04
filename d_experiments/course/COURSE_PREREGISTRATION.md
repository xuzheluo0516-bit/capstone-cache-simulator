# Course-Trace Experiment: Fixed Settings and Disclosure

In its updated requirements the course provides `requests_sequential.csv`, `requests_repetitive.csv` and `requests_mixed.csv`
(3000 requests each) and a single `resources.csv`. This file records the settings that were fixed **before the formal run**,
and one fact that must be disclosed.

## Required disclosure
- Before this file was written, we had already run one exploratory trial on the three traces with this set of capacities and H=20, and had seen the rough direction of the results.
  The "expectations" below are therefore derived from the workload characteristics and are not predictions made without knowing the results; they must not be treated as a confirmatory test.
- After the trial, one more exploratory diagnostic was made (RW-CSF with different values of H). It is not used to choose H; see below.

## Fixed settings (not changed because of results)
- Policies: FIFO, LRU, LFU, GDSF and RW-CSF (CUSTOM).
- Capacities: 100 KiB, 500 KiB, 1 MiB, 2 MiB, 5 MiB (the course standard capacity) and 10 MiB, six tiers in all.
  Source: the course examples 100 KB / 500 KB / 1 MB / 5 MB / 10 MB, plus 2 MiB to reach the required six tiers.
- Hit latency 5 ms; the initial cache is empty; the traces are fixed files, so every run is fully deterministic, with no seeds or standard deviations.
- **H = 20, not re-tuned on these three traces.** 20 was chosen on the synthetic tuning traces (seed 31415) by a pre-set rule.
  Using another H in the script is marked as exploratory in the manifest, and writing it under `data/results/` is not allowed.
- Added metrics: evictions (total number of evicted resources); oversized-resource requests (requests for a resource with size > cache capacity);
  average cache utilization (used bytes ÷ capacity after each request is processed, averaged over all requests).
- No significance tests: the traces are fixed and not repeated, and differences below about 1% are not treated as real differences.

## Expectations derived from the workload characteristics (see the characteristics table in docs/course-trace-results.md)
1. The popularity of the resources in sequential is close to uniform (136 to 148 requests per resource), with no standout popular resource,
   so frequency information discriminates poorly; size and latency information should be more useful, and GDSF and RW-CSF are expected to beat FIFO/LRU/LFU.
2. In repetitive, 4 resources account for about 87% of the requests, and lecture08.pdf (about 2.16 MiB) is the most popular resource;
   it does not fit at capacities ≤ 2 MiB, so a cliff in response time is expected between 2 MiB and 5 MiB.
3. Mixed has both popular resources and large files, and size-aware policies (GDSF, RW-CSF) are expected to lead.
4. The two videos (about 42 MiB and 57 MiB) are larger than every capacity tier and no policy can cache them,
   so the byte hit rate is expected to be very low and the origin traffic almost independent of the policy.

## Exploratory diagnostic (does not change H)
`course_h_sensitivity.csv` gives the RW-CSF results at H = 5, 20, 100, 500 and ∞.
It is used only to explain the results and not to replace the formal H=20.
