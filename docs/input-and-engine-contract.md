# Input Parsing and Cache Engine Contract

This file records the implementation conventions of issues #4 and #5, for the policy, metrics and CLI modules to build on.

## Input parsing

- `resources.csv` must contain, in order, `scheme,host,path,status_code,content_type,size_bytes,origin_latency_ms,cache_control`.
- The request CSV must contain, in order, `timestamp,client_id,method,scheme,host,path`.
- CSV is parsed with the Python standard library `csv` in strict mode, supporting commas, newlines and doubled-quote escapes inside quoted fields. A mis-closed or unclosed quote (including in the header) raises `InputValidationError`, which includes the file and the physical line where the parser found the error.
- The unique resource key is `(scheme, host, path)`. Duplicate keys, unknown request resources, non-`GET` requests, and invalid sizes, latencies and timestamps all raise `InputValidationError`, and the message includes the file, the line and, where available, the resource key.
- Requests are first stably sorted by timestamp, and then `sequence` numbers starting from 1 are assigned. Requests with the same timestamp keep the original file order.
- `size_bytes` and the capacity are both in bytes. A size must be a non-negative integer; a latency must be a non-negative finite number.
- A request file with only a header, or a completely empty one, is valid and is parsed as an empty request sequence. Non-empty content with a missing header or with incomplete fields is an error.

## Shared cache engine

- `SharedCacheEngine` has a default capacity of `102400` bytes and a default hit latency of `5.0` ms; both can be changed through constructor arguments.
- The cache is shared by `ResourceKey`: when all clients access the same resource there is only one copy.
- On a miss where the resource size does not exceed the capacity, the engine calls the policy to choose victims and evicts consecutively until the resource fits, and then inserts it.
- A resource whose size is exactly the capacity can be cached; one that exceeds the capacity is neither inserted nor does it evict anything, and it does not change the existing cache or the policy state.
- The hit response time uses only the configured `hit_latency_ms`; a miss uses the resource's `origin_latency_ms` without adding the hit latency.
- Every processed request produces one `RequestResult`. The event contains the request, HIT/MISS, the eviction order, the insertion order, the used bytes, the response time and this request's origin traffic. Metric accumulation is the job of the event consumer of #8; the engine does not count again.
- `reset()` clears the cache, the byte counter, the processed request numbers and the policy state together. A new independent experiment can also simply create a new engine instance.

## Policy interface

A policy implements the `EvictionPolicy` protocol:

- `on_hit(key, step)`: observe one hit.
- `on_insert(key, step)`: observe one committed insertion.
- `should_admit(resource, step)`: optional. It is called on a miss for a resource that does not exceed the capacity, before eviction, and must return a `bool`; a policy that does not implement it is treated as admitting. When it returns `False`, the request is counted as a miss and nothing is inserted or evicted.
- `select_victim(resident_keys, step)`: choose the eviction victim from the currently resident keys.
- `on_evict(key, step)`: observe one committed eviction.
- `reset()`: clear the policy state.

The engine owns the resident set and the byte capacity; a policy maintains only the state needed to choose a victim. If a policy returns a non-resident resource key, the engine raises `PolicyContractError`.
