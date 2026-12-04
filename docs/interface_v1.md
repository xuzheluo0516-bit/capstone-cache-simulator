# Interface v1 — Team Working Contract

> **Status: Interface v1 — Team Working Contract.**
>
> This contract applies to the parser, engine, policy, metrics/output and experiment code.
> This file supersedes earlier draft wording; all signatures follow the real repository code, and the implementation is in place.
>
> This file defines the contract only and contains no implementation. Possible future extensions are recorded in §12;
> **unconfirmed extensions must not affect the current v1.**

---

## 1. Scope and terminology

- Offline, trace-driven shared HTTP cache simulation; the cache starts empty; every request is a cacheable GET;
  Cache-Control and expiry are ignored; resources do not change during the simulation.
- **Resource identity**: `ResourceKey = (scheme, host, path)`, not a single id string.
- **Stable request number `sequence`**: after requests are stably sorted by timestamp, numbers are assigned starting from **1**;
  requests with the same timestamp keep their source-file order. This number is the only tie-breaker for all "same timestamp" ties.
- **`step` always equals `request.sequence`**; the system does not invent a second numbering.
- **Two orders must not be confused**:
  - *insertion order*: the order in which resources entered the cache, used only to display `cache_contents_oldest_first`.
  - *access order*: the order of most recent access, used only for LRU/LFU eviction decisions and maintained by each policy itself.

---

## 2. Data structures (models layer)

### 2.1 ResourceKey (existing, unchanged)

```python
@dataclass(frozen=True, order=True, slots=True)
class ResourceKey:
    scheme: str
    host: str
    path: str
```

- Frozen, hashable and orderable (`order=True`); usable as a dict key and as a deterministic fallback sort key.

### 2.2 Resource (existing, unchanged)

```python
@dataclass(frozen=True, slots=True)
class Resource:
    key: ResourceKey
    status_code: int
    content_type: str
    size_bytes: int          # non-negative integer, in bytes
    origin_latency_ms: float # non-negative finite number, in ms
    cache_control: str       # ignored in the core simulation
```

- The engine does not filter on `status_code` / `cache_control`; every resource is treated as cacheable.

### 2.3 Request (existing, unchanged)

```python
@dataclass(frozen=True, slots=True)
class Request:
    timestamp: datetime
    client_id: str
    method: str              # only "GET" is allowed
    key: ResourceKey
    sequence: int            # stable number starting from 1
    source_line: int         # physical line in the source file, used for error messages, not part of comparison
```

### 2.4 CacheEntry (logical concept, no new class)

A resident cache entry is physically an `OrderedDict[ResourceKey, Resource]`; v1 adds no separate
CacheEntry class and does not store a separate `insertion_sequence` value.

- For the insertion-order semantics FIFO needs, the key order of the OrderedDict is equivalent to sorting by `insertion_sequence`;
  but the OrderedDict itself does not store a value called `insertion_sequence`.
- The OrderedDict expresses the cache insertion order, and `cache_contents_oldest_first` is taken directly from its key order.
- The access state for LRU/LFU is maintained by each policy, separate from the cache insertion order; the two are not confused.
- No policy state is placed in the cache data structure; policy state belongs to the policy object.
- v1 does not restructure the Engine.

---

## 3. Strategy Protocol (policy interface)

The method set fixed in v1 (`select_victim` is kept and `should_admit` is added):

```python
class EvictionPolicy(Protocol):
    def on_hit(self, key: ResourceKey, *, step: int) -> None: ...
    def on_insert(self, key: ResourceKey, *, step: int) -> None: ...
    def should_admit(self, resource: Resource, *, step: int) -> bool: ...
    def select_victim(
        self, resident_keys: Sequence[ResourceKey], *, step: int
    ) -> ResourceKey: ...
    def on_evict(self, key: ResourceKey, *, step: int) -> None: ...
    def reset(self) -> None: ...
```

### 3.1 Contract of each method

| Method | When called | Responsibility / return value |
| --- | --- | --- |
| `on_hit(key, *, step)` | On a hit, before the event is emitted | Update the policy's access state; FIFO deliberately leaves it unchanged |
| `on_insert(key, *, step)` | One committed insertion | Initialize the policy state for this key (LFU frequency = 1) |
| `should_admit(resource, *, step)` | On a miss, before eviction | Return a `bool` deciding whether to admit; defaults to `True` when absent |
| `select_victim(resident_keys, *, step)` | When space is insufficient | Return **one** eviction victim from the resident keys |
| `on_evict(key, *, step)` | One committed eviction | Clear the policy state for this key |
| `reset()` | A new independent run | Clear all policy state |

### 3.2 Callback style conventions

- All callbacks use the **keyword-only argument** `step`, consistent with the existing code.
- A policy receives only a `ResourceKey` (except for admission, which needs the `Resource` to read its size and latency).
- `select_victim` must return one of the resident keys passed in; if it returns a non-resident key the engine raises
  `PolicyContractError`.
- Deterministic tie-breaking: a policy appends the `ResourceKey` to the end of its sort key, so results are deterministic when used manually or directly.

### 3.3 `should_admit` rules

- Signature: `should_admit(resource: Resource, *, step: int) -> bool`.
- The Engine provides `should_admit` as an **optional admission extension interface**. For a policy that does not implement this method, the engine
  looks it up defensively through `getattr` and treats the policy as admitting, so FIFO/LRU/LFU
  (which do not implement it) keep working without changes.
- **FIFO, LRU and LFU must always admit and must not reject on their own.**
- No implemented policy currently rejects admission: FIFO/LRU/LFU do not implement the method, and the
  `should_admit` of GDSF and RW-CSF only records the resource's size and latency and returns True. The course statement is ambiguous about whether a custom policy may reject admission,
  so this must be confirmed with the TA; until it is, no policy may rely on admission rejection (RW-CSF does not use it). If the course finally does not allow it, all policies simply return True.
  The engine still keeps, and tests, the behavior for a rejected admission (§4.3).
- When a policy implements `should_admit`, its return value must be a `bool`; if it returns `None`, a string,
  an integer or any other type, the engine raises `PolicyContractError` and does not apply implicit truthiness.
- Call order: the hard rule (over-capacity) comes first, and only then is `should_admit` asked; for an over-capacity resource the policy is not called.
- The engine behavior after a rejected admission is described in §4.3.

---

## 4. Engine interface

### 4.1 Construction (existing, signature unchanged)

```python
SharedCacheEngine(
    resources: Mapping[ResourceKey, Resource],
    policy: EvictionPolicy,
    *,
    capacity_bytes: int = 102400,      # 100 KiB, in bytes
    hit_latency_ms: float = 5.0,       # ms, configurable
)
```

- At construction it validates the capacity (non-negative integer), the hit latency (non-negative finite), that the resource mapping keys match `resource.key`,
  and that resource sizes/latencies are valid, and it calls `policy.reset()` once.
- Read-only properties: `capacity_bytes`, `hit_latency_ms`, `used_bytes`,
  `cache_contents_oldest_first`.

### 4.2 Request processing (`process` / `process_all` / `reset`)

```python
def process(self, request: Request) -> RequestResult: ...
def process_all(self, requests: Collection[Request]) -> tuple[RequestResult, ...]: ...
def reset(self) -> None: ...
```

- Processing the same `sequence` twice raises `ValueError`.
- **`process_all()` processes requests strictly in the order given and does not reorder them itself.**

**Single-request processing order (authoritative flow):**

1. Validate the request; register `sequence` to prevent duplicates.
2. Hit (key already in the cache): `policy.on_hit(...)` → return a HIT event.
3. Miss: look up the `resource`.
4. **Hard rule**: `resource.size_bytes > capacity` → no policy callback is invoked; return MISS directly,
   with no insertion, no eviction and no change to the cache; `size == capacity` proceeds to the next step.
5. **Admission**: if `policy.should_admit(resource, step)` returns False → see §4.3, return MISS;
   if it returns a non-boolean value → raise `PolicyContractError`.
6. `while used + resource.size > capacity`: `select_victim` → validate residency → pop and
   `on_evict`, looping until it fits (consecutive eviction, not just one).
7. Write into the cache, add the bytes, `on_insert`.
8. Return a MISS event.

### 4.3 Event shape for admission rejection / over-capacity

Whenever one of these "not written" cases occurs, the event has the same shape, which lets the metrics and output layers handle them uniformly:

- `hit=False`, `evicted=()`, `cache_contents_oldest_first` the same as before processing,
  `response_ms = resource.origin_latency_ms`, `origin_bytes = resource.size_bytes`.
- `on_insert`, `select_victim` and `on_evict` are not called, and no other resident entry or policy state changes.
- The two cases differ only in their trigger: over-capacity is an engine hard rule (the policy is not asked); admission rejection is the engine behavior when
  `should_admit` returns False. No implemented policy currently rejects admission (see §3.3).
  In both cases the request is still counted as a miss in the metrics.

### 4.4 Latency and traffic rules (course rules that must not change)

- HIT: `response_ms = hit_latency_ms`, `origin_bytes = 0`.
- MISS: `response_ms = origin_latency_ms`, **without** adding the hit latency;
  `origin_bytes = size_bytes`.
- At every moment `used_bytes <= capacity_bytes`.

---

## 5. Boundary between result events and Metrics

### 5.1 RequestResult (existing, already conforming)

```python
@dataclass(frozen=True, slots=True)
class RequestResult:
    request: Request
    hit: bool
    evicted: tuple[ResourceKey, ...]
    cache_contents_oldest_first: tuple[ResourceKey, ...]
    cache_used_bytes: int
    response_ms: float
    origin_bytes: int
    # convenience properties: step / resource_key / client_id / result("HIT"|"MISS")
```

- **It contains only facts about this single request and no cumulative column**
  (no `cumulative_origin_bytes`, no cumulative response time).
- Each request produces exactly one event; the engine computes no hit rate, traffic or mean statistics.

### 5.2 Mapping from events to the 10 reference output columns

| expected column | Source |
| --- | --- |
| `step` | `event.step` |
| `resource_id` | Resource label for `event.resource_key`, assigned in order of first appearance (A, B, C, …; the engine does not hard-code labels) |
| `client_id` | `event.client_id` |
| `result` | `event.result` |
| `evicted` | Formatted `event.evicted`; an empty list is printed as `-` |
| `cache_contents_oldest_first` | Formatted `event.cache_contents_oldest_first` (insertion order) |
| `cache_used_KiB` | `event.cache_used_bytes / 1024` (not truncated) |
| `response_ms` | `event.response_ms` |
| `cumulative_origin_bytes` | **Metrics** accumulates `origin_bytes` |
| `cumulative_hits` | **Metrics** accumulates `hit` |

- Accumulations, hit rate, byte hit rate, average response time and per-client metrics are all computed by Metrics from the event sequence.
- A ratio whose denominator is 0 is empty (shown as `n/a` in the summary) and never divides by zero; metrics are not truncated internally, the summary shows percentages and average response time with two decimals, and numbers in the event table are not zero-padded.

---

## 6. CLI arguments (single run, fixed)

Based on the standard-library `argparse`; no third-party dependencies.

| Argument | Type | Default | Unit / valid range | Description |
| --- | --- | --- | --- | --- |
| `--resources` | path | required | File exists and is readable | Resources CSV |
| `--requests` | path | required | File exists and is readable | Requests CSV |
| `--capacity` | int | `102400` | Bytes, non-negative | Cache capacity |
| `--hit-latency` | float | `5.0` | ms, non-negative finite | Hit latency |
| `--policy` | choice | **`LRU`** | `FIFO` / `LRU` / `LFU` / `GDSF` / `CUSTOM` | Choose the policy (`CUSTOM` is RW-CSF) |
| `--mode` | choice | `events` | `events` / `summary` | `events` prints the per-request event table (reference CSV format); `summary` prints the performance metrics |
| `--format` | choice | `text` | `text` / `json` | Decides the summary format, only with `--mode summary` |

- **The default policy is LRU**; the registry mapping policy names to classes, `POLICY_REGISTRY`, is in `cli.py`.
- `--hit-latency` changes only the engine; policies are constructed with their own defaults (5 ms) and do not receive it.
- Error handling: an invalid or out-of-range argument is reported by argparse and the process ends with a non-zero exit code; a parse or validation failure
  (`InputValidationError`) is caught by the CLI, which prints the file/line information and exits non-zero.
- The CLI is only responsible for: parse arguments → call `load_inputs` → construct the policy and engine → `process_all` →
  hand the events to Metrics/Output; **it does not rewrite engine logic and does not compute metrics itself**.

---

## 7. Module boundaries and dependencies

| Module | Responsibility | Explicitly does not do |
| --- | --- | --- |
| Parser | Read/validate CSV, produce Resource/Request | No caching or statistics |
| Engine | Shared cache, capacity, hit decision, eviction scheduling, emitting events | No parsing, statistics or formatting; no hard-coded policy |
| Strategy | Maintain the state needed for eviction/admission and return decisions | Does not hold capacity and does not add or remove cache entries directly |
| Metrics | Consume events; the only place that accumulates and computes metrics | Does not modify events |
| Output | Format into the 10 columns etc. and save | Read-only on events, no recomputation |
| Experiment Runner | Batch experiments, run isolation, fixed seeds | Does not reuse engine/policy state across runs |

Dependency direction (acyclic):

```
CLI ──> Parser ──> models
 │        │
 ├─> Strategy ──> models
 ├─> Engine ──> models + Strategy interface
 └─> Metrics/Output ──> consume RequestResult
Experiment Runner ──> CLI/Engine + Parser + Strategy (new instances each time)
```

---

## 8. Independent run isolation

- Each independent run creates a new Engine and Strategy with an empty initial cache; `reset()` clears the cache,
  the byte counter, the processed request numbers and the policy state together.
- The Experiment Runner must not reuse mutable cache state across different policies/capacities/workloads;
  random workloads must record their seed to be reproducible.

---

## 9. Naming and structure decisions (final ruling on the original conflicts)

### 9.1 Keep `select_victim`, do not rename it to `choose_victim`

The two are semantically equivalent. The existing engine, the three standard policies and all tests already use `select_victim`;
renaming is a breaking change with pure cost and zero functional benefit. v1 freezes `select_victim`.

### 9.2 `should_admit` defaults to True, old policies stay compatible, no policy currently rejects

See §3.3 and §4.3. Standard policies must always admit and behave unchanged; no implemented policy currently rejects admission;
whether any policy may reject admission depends on the TA's confirmation of the course requirement (§3.3, §12); if a policy does reject, the request is still counted as a miss, with no eviction and no insertion.

### 9.3 CacheEntry stays a logical OrderedDict expression, no restructuring

See §2.4. The OrderedDict guarantees insertion order and each policy manages access order itself; the two are not confused.

---

## 10. List of differences from the existing code (net changes already landed)

1. Added `should_admit`: a Protocol description plus one engine call site (old policies default to True for compatibility).
2. Naming: `select_victim` is frozen; no code changed.
3. CacheEntry: defined as a logical concept, no new class and no restructuring.
4. Added the CLI module (`cli.py`, `__main__.py`), which does not affect existing modules.
5. Added HOWTO, the dependency record and the pytest development dependency (documentation/environment).
6. `RequestResult` already satisfies "no cumulative columns" and needs no change.

---

## 11. Decision record (closed)

- Policy method set and naming: see §3 and §9.1.
- `should_admit` signature and default behavior: see §3.3.
- Physical implementation of CacheEntry: see §2.4 and §9.3.
- CLI default policy and arguments: see §6.
- Division of module responsibilities: see §7.

---

## 12. Future Extensions (do not affect the current v1)

The following are extensions that **may** be needed in the future; none is implemented now, and none may change v1 behavior or signatures.
The current code already reserves adaptation points for some of them; until formally proposed, no extension is a dependency.

1. **Admission decisions using `client_id` or the full `Request`**: if a custom policy needs to make per-client
   fairness decisions, `should_admit` could be extended to receive a `Request`; the current signature receives only a `Resource`.
2. **A separate `CacheEntry` dataclass**: if an explicit `insertion_sequence` field is ever really needed,
   it can be added without changing the event output; v1 does not introduce it.
3. **An `--output` argument**: not implemented; if needed, an output-location argument could be added to the CLI,
   and `render_events` is the adaptation point.
4. **Extending the registry with custom policy names (done)**: `CUSTOM` (RW-CSF) and `GDSF` have been added to
   `POLICY_REGISTRY`; the existing FIFO/LRU/LFU mappings are unchanged.
5. **Selective admission**: related to issue #10. The engine keeps the `should_admit` interface and tests the rejection behavior,
   but no policy currently uses admission rejection; the course is ambiguous about it and it must be confirmed with the TA first, and until then no policy may rely on it. This item is consistent with §3.3.
