# Evidence of Cache Competition in the Mixed Workload (#11 acceptance 3, #12 item 9)

This file records an independent check of whether cache competition really occurs in the mixed workload at 512 KiB. The conclusion is based on the per-request events of the real FIFO, LRU and LFU engines in this repository and does not cite anyone else's conclusions.

## 1. What was checked, and the command

- Code: the local merge tree of `feature/11-12-sequential-tuning` (PR #26, commit `6395789`) on top of `feature/10-custom-policies` (PR #24, commit `68bff1b`); the two provide the new workloads and the custom policy registration respectively, and after the merge the then-current 138 tests and the reference reconciliation all passed (see the [clean-environment reproduction record](reproduction-log.md)).
- Input: the `mixed` workload, `medium` scale, seed `20261111`, 360 requests, 3 clients and 13 resources.
- Capacity: `524288` B (512 KiB, exact bytes).
- Command:

```bash
python -m cache_simulator.experiments \
  --output-dir <output directory> --seed 20261111 \
  --capacities-bytes 524288 --policies FIFO LRU LFU
```

The command completes 27 runs, and the event files are at `<output directory>/events/mixed_medium_524288B_<policy>.csv`.

## 2. Resource set

There are 12 cacheable resources, totalling **872 KiB = 892,928 B**: A 8 KiB, B 12 KiB, C 16 KiB, D 20 KiB, E 24 KiB, F 32 KiB, G 40 KiB, H 48 KiB, I 64 KiB, J 96 KiB, K 128 KiB, L 384 KiB; in addition there is M = `46,137,344` B (44 MiB), an over-capacity video.

The letters A–M in this section are resource labels, not people. Because 872 KiB > 512 KiB, this condition is neither "everything fits" nor "the large resource always bypasses": L (384 KiB) is smaller than the capacity and is accepted by the real cache.

## 3. Key events (by request number)

The per-request events of the three real policies are as follows (the eviction order is the actual order of the `evicted` column, with byte counts in parentheses):

| Step | Request | Result | FIFO evicts | LRU evicts | LFU evicts | Used after eviction |
| ---: | --- | --- | --- | --- | --- | ---: |
| 12 | L (393,216 B) | MISS, inserted | A,B,C,D,E,F,G,H,I,J | A,B,C,D,E,F,G,H,I,J | A,B,C,D,E,F,G,H,I,J | 512 KiB |
| 13 | A (8,192 B) | MISS, inserted | K (131,072 B) | K | K | 392 KiB |
| 14 | M (46,137,344 B) | MISS, **did not enter the cache** | none | none | none | 392 KiB |
| 17 | K (131,072 B) | MISS, inserted | L (393,216 B) | L | L | 136 KiB |
| 18 | L (393,216 B) | MISS, inserted | A (8,192 B) | A | K (131,072 B) | 512 KiB (FIFO/LRU); 392 KiB (LFU) |

Step 12 is the direct evidence of competition: after the 384 KiB object is accepted, the cache must free 360 KiB to hold it, and all three policies evicted 10 small objects in succession (total 368,640 B = 360 KiB; 128 KiB + 384 KiB = 512 KiB, exactly full). At step 14 the over-capacity video only adds origin traffic and the cache contents do not change (still `L,A`), in line with the rule that "an over-capacity resource bypasses the cache and evicts nothing already there".

At step 18 the three policies diverge: when L is requested again, FIFO and LRU evict A, which has gone unused longest, and then occupy 512 KiB; LFU evicts K (128 KiB), which has the fewest accesses, and then occupies 392 KiB (A 8 KiB + L 384 KiB). This shows that, with the same requests and the same capacity, the differences between policies are really observable, rather than every policy giving the same result.

## 4. Overall eviction pressure

Among the 360 requests, the number of steps with an eviction is: FIFO 97, LRU 97, LFU 159. At every step `cache_used_KiB` does not exceed 512, `hits + misses = 360`, and `hit_bytes + origin_bytes = request_bytes`, all of which are covered by the invariant checks of the batch framework.

LFU's much larger number of evictions has a cause visible in the events: LFU repeatedly evicts the 384 KiB L and re-inserts it one or two steps later (step 45 evicts L, and step 47 inserts it again and pushes out E and D; step 85 evicts L, and step 86 inserts it again and pushes out B), forming a typical case of "a large object repeatedly squeezed in and out". This is a real behavioral difference that can be used directly in the report's interpretation of results, and it is not an implementation defect.

## 5. Caveats when using this evidence

- It covers only seed `20261111` and the `medium` scale. Formal conclusions should be rechecked on the five-seed batch results; this table is used to show that the precondition "competition really occurs" holds.
- The **byte** metrics of the mixed workload are still dominated by the video: under the same condition the origin traffic is 206,938,112 B (FIFO), 205,742,080 B (LRU) and 220,741,632 B (LFU), of which the 44 MiB video misses once each at steps 14, 101, 201 and 301, totalling 4 × 46,137,344 = **184,549,376 B**, which is 89.7% (LRU), 89.2% (FIFO) and 83.6% (LFU). The byte hit rate is therefore only 4.9%–11.4%. After reducing the video frequency from once every 17 requests to once every 100, the request hit rate and response time can already reflect the differences between policies, but the interpretation of the byte hit rate must state this, otherwise the "number of video requests" will be misread as the merit of a policy.
- This evidence is consistent with the conclusions recorded in the [experiment description](experiments.md); this file does not repeat that content and only adds line-level records traceable to the event files.
