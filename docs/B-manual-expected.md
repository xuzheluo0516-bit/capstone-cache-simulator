# B six manual traces — frozen before CLI execution

Base simulator: main 3e5e508. All resources use https://b-audit.invalid/<letter>, GET, client c, strictly increasing timestamps, hit latency 5 ms. Sizes below are KiB; capacities are converted to bytes. Every case starts empty. Labels follow first request appearance (A, B, C, D). Cache column is insertion order, not eviction priority. No simulator execution was used to derive these expectations.

Each row gives step, request, result, evicted, cache, used KiB, response ms, cumulative hits, cumulative origin KiB. '-' means empty.

## 1 FIFO — hits do not refresh insertion order
Capacity 2 KiB; A/B/C each 1 KiB, origin 25/35/45 ms. Trace A B A C A.
A enters first; step 3 hit does not change its insertion time. Step 4 evicts A, step 5 evicts B.

|step|request|result|evicted|cache|used|ms|hits|origin KiB|
|---|---|---|---|---|---:|---:|---:|---:|
|1|A|MISS|-|A|1|25|0|1|
|2|B|MISS|-|A,B|2|35|0|2|
|3|A|HIT|-|A,B|2|5|1|2|
|4|C|MISS|A|B,C|2|45|1|3|
|5|A|MISS|B|C,A|2|25|1|4|

Hit rate 1/5; latency (25+35+5+45+25)/5=27; evictions 2; oversized 0; utilization (1+2+2+2+2)/(5*2)=0.9.

## 2 LRU — hit refreshes last access
Same capacity/resources/trace as FIFO. At step 4 last access A=3, B=2, so evict B. Step 5 hits A.

|step|request|result|evicted|cache|used|ms|hits|origin KiB|
|---|---|---|---|---|---:|---:|---:|---:|
|1|A|MISS|-|A|1|25|0|1|
|2|B|MISS|-|A,B|2|35|0|2|
|3|A|HIT|-|A,B|2|5|1|2|
|4|C|MISS|B|A,C|2|45|1|3|
|5|A|HIT|-|A,C|2|5|2|3|

Hit rate 2/5; latency 115/5=23; evictions 1; oversized 0; utilization 9/10.

## 3 LFU — tie and reset
Capacity 2 KiB; A/B/C each 1 KiB, origin 25/35/45 ms. Trace A B C B B A C.
At step 3 A and B both frequency 1, last 1 vs 2: evict A. B hits twice (frequency 3). Step 6 evicts C (1), A reenters at 1. Step 7 evicts A (1 vs B=3).

|step|request|result|evicted|cache|used|ms|hits|origin KiB|
|---|---|---|---|---|---:|---:|---:|---:|
|1|A|MISS|-|A|1|25|0|1|
|2|B|MISS|-|A,B|2|35|0|2|
|3|C|MISS|A|B,C|2|45|0|3|
|4|B|HIT|-|B,C|2|5|1|3|
|5|B|HIT|-|B,C|2|5|2|3|
|6|A|MISS|C|B,A|2|25|2|4|
|7|C|MISS|A|B,C|2|45|2|5|

Hit rate 2/7; latency 185/7; evictions 3; oversized 0; utilization 13/14.

## 4 GDSF — inflation and hit update
Capacity 2 KiB; A/B/C/D each 1 KiB, origin 25/15/35/45 ms. Trace A B B C B D A.
Use scaled keys 1024*K, scaled inflation 1024*L (same ordering). Step 1 A=20; step 2 B=10; step 3 B=20 (frequency 2), A=20. Step 4 tie: A older, evict A; L=20, C=50. Step 5 B frequency 3, key=20+30=50. Step 6 tie: C older, evict C; L=50, D=90. Step 7 B=50 vs D=90: evict B; L=50, new A=70.

|step|request|result|evicted|cache|used|ms|hits|origin KiB|
|---|---|---|---|---|---:|---:|---:|---:|
|1|A|MISS|-|A|1|25|0|1|
|2|B|MISS|-|A,B|2|15|0|2|
|3|B|HIT|-|A,B|2|5|1|2|
|4|C|MISS|A|B,C|2|35|1|3|
|5|B|HIT|-|B,C|2|5|2|3|
|6|D|MISS|C|B,D|2|45|2|4|
|7|A|MISS|B|D,A|2|25|2|5|

Hit rate 2/7; latency 155/7; evictions 3; oversized 0; utilization 13/14.

## 5 RW-CSF — recency decay and cost
Capacity 2 KiB; A/B/C each 1 KiB, origin 25/15/45 ms. Trace A B B C A B. H=20 requests. Scaled priority 1024*P = gain * sum(2^(-(n-j)/20)).
Step 1 A inserted, step 2 B inserted, step 3 B hits. At step 4 A=20*2^(-3/20)≈18.03; B=10*(2^(-2/20)+2^(-1/20))≈18.99. Evict A; C inserted. Step 5 B=10*(2^(-3/20)+2^(-2/20))≈18.34; C=40*2^(-1/20)≈38.64. Evict B; A reinserted, history reset. Step 6 A=20*2^(-1/20)≈19.32; C=40*2^(-2/20)≈37.32. Evict A; B reinserted.

|step|request|result|evicted|cache|used|ms|hits|origin KiB|
|---|---|---|---|---|---:|---:|---:|---:|
|1|A|MISS|-|A|1|25|0|1|
|2|B|MISS|-|A,B|2|15|0|2|
|3|B|HIT|-|A,B|2|5|1|2|
|4|C|MISS|A|B,C|2|45|1|3|
|5|A|MISS|B|C,A|2|25|1|4|
|6|B|MISS|A|C,B|2|15|1|5|

Hit rate 1/6; latency 130/6; evictions 3; oversized 0; utilization 11/12.

## 6 Three new metrics — multiple victims, oversized bypass, post-request usage
FIFO, capacity 4 KiB. A=1 KiB/25ms, B=2/35, C=5/55, D=4/45. Trace A B C D C D A.
Steps 1–2 fill 3 KiB. Step 3 C is larger than capacity, bypass without eviction. Step 4 D needs all 4 KiB, evicts A then B (two victims, not one eviction event). Step 5 C bypasses again; step 6 D hits. Step 7 A evicts D.

|step|request|result|evicted|cache|used|ms|hits|origin KiB|
|---|---|---|---|---|---:|---:|---:|---:|
|1|A|MISS|-|A|1|25|0|1|
|2|B|MISS|-|A,B|3|35|0|3|
|3|C|MISS|-|A,B|3|55|0|8|
|4|D|MISS|A,B|D|4|45|0|12|
|5|C|MISS|-|D|4|55|0|17|
|6|D|HIT|-|D|4|5|1|17|
|7|A|MISS|D|A|1|25|1|18|

Hit rate 1/7; latency 245/7=35; evictions 0+0+0+2+0+0+1=3; oversized requests 2 (both requests to C); utilization (1+3+3+4+4+4+1)/(7*4)=20/28=5/7. Empty initial state is not an extra sample. Equality to capacity is not oversized.

## Execution status
Expectations frozen before running CLI. Results must be recorded separately; do not revise these predictions to match implementation.
