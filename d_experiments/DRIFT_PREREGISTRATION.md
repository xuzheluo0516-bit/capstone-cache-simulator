# Hotspot-Drift Experiment: Pre-Registration (written before running)

**Status note (must be disclosed together with the results):** this experiment was designed after the main comparison and ablation results had been seen,
to test whether "recency decay is useful under hotspot drift". The popularity in the main results' workloads is fixed, so they cannot test this.
It is a supplementary hypothesis test, not a pre-registered main experiment, and it takes no part in choosing H (H is fixed at 20).

## Design

- 1 client, 1440 requests, in 3 phases of 480 requests each.
- 12 resources in 3 groups of 4; the four slots in every group use the same four size/latency pairings:
  sizes 16, 32, 64 and 128 KiB; origin latencies 60, 80, 100 and 120 ms.
- In phase p (p = 0, 1, 2) the hot group is group p: 85% of the requests pick one of the 4 resources of that group with equal probability,
  and 15% of the requests pick one of all 12 resources with equal probability.
- Seeds: the formal seeds 20261111 to 20261115, each generating its own trace.
- Policies: FIFO, LRU, LFU, GDSF, RW-CSF (H = 20, not tuned again), and RW-CSF without decay (H = ∞).
- Capacities: 32, 128, 256, 512 and 1024 KiB. The hot resources of each group total 240 KiB and the three groups total 720 KiB,
  so at 1024 KiB all resources fit, and all policies are expected to be the same.
- Metrics: average response time (primary), request hit rate and byte hit rate. Each comparison uses the mean over the 5 seeds.

## Predictions (judged over the three capacities 128, 256 and 512 KiB)

- **P1:** RW-CSF's average response time is lower than LFU's, by at least 5% at 256 KiB.
  Reason: LFU's cumulative count lets the old hot group occupy the cache.
- **P2:** RW-CSF and GDSF differ by no more than 3% (exactly 3% still counts), required at all three capacities 128, 256 and 512 KiB
  (GDSF's inflation value L also ages old resources).
- **P3:** RW-CSF is lower than the "no decay" version, by at least 3% at 256 KiB.

## Decision rules

- Judgments use the mean over the 5 seeds, with no cherry-picking of seeds or capacities.
- If any of P1 to P3 does not hold, the report states honestly that it "does not hold".
- If all three fail, the conclusion reads "the value of decay under hotspot drift was not confirmed".
- The design, predictions and decision rules are not modified because the results are poor.
