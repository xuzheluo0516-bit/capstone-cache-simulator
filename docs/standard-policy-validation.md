# Standard Cache Policy Validation

FIFO evicts in order of insertion. LRU evicts in order of most recent access. LFU first evicts the resource with the fewest accesses during its current residency, and on a tie evicts the one accessed longest ago. LFU starts the count at 1 on insertion, increments it on a hit, and starts counting again if the resource is reinserted after eviction. The cache contents in the output are always listed in insertion order.

## One-command reconciliation

After installing as described in the [HOWTO](../HOWTO.md), run the following from the repository root:

```text
python -m unittest discover -s tests -t .
python -m cache_simulator.reference_validation
```

All three policies start from an empty cache with a capacity of 102,400 bytes and a hit latency of 5 ms. The script compares against the three reference CSVs and checks the field-by-field results, the summary and the per-client metrics for the 15 requests. On a field mismatch it reports the policy, the request number, the field, and the expected and actual values, and exits with a non-zero code. Lists keep their order, and `-` denotes an empty list. Numbers are compared numerically, and legal quoting and newline forms may differ.

| Policy | Hits / total requests | Request hit rate | Byte hit rate | Origin traffic (B) | Average response (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| FIFO | 3/15 | 20.00% | 17.60% | 421,888 | 95.33 |
| LRU | 3/15 | 20.00% | 21.20% | 403,456 | 92.33 |
| LFU | 4/15 | 26.67% | 27.60% | 370,688 | 84.33 |

At step 9, FIFO evicts `C,D` in that order, LRU evicts `D,A`, and LFU evicts `C,B`. At step 13, LFU evicts `B,D`. For the step-by-step results see the [reference answer key](../data/reference/reference_trace_answer_key.md); for the fields and the statistical conventions see the [data dictionary](data_dictionary.md).

## Hand-calculated cases reusable for custom policies

Each case starts from an empty cache and every resource occupies 1 byte. The table lists the victim evicted at the last step.

| Scenario | Capacity (B) | Request order | FIFO | LRU | LFU |
| --- | ---: | --- | --- | --- | --- |
| Three resident resources with equal frequency | 3 | `A B C B A C D` | `A` | `B` | `B` |
| Old high-frequency access competes with a new low-frequency access | 2 | `A A B C` | `A` | `A` | `B` |

In the first case, before `D` is inserted, `A`, `B` and `C` have each been accessed twice, with their most recent accesses at steps 5, 4 and 6 respectively. Among the three, LFU evicts `B`, whose last access was at step 4. In the second case, before `C` is inserted, `A` has been accessed twice, most recently at step 2, and `B` has been accessed once, at step 3. LRU evicts `A` and LFU evicts `B`.
