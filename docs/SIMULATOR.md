# Offline page-victim simulator v1

## Scope

The first executable approximation of the intended kernel-policy replacement
problem. Unlike the original cgroup controller, this simulator chooses a
resident anonymous page to evict on demand. No kernel privileges, neural
inference, swap changes or actual page-table operations are involved. It is
not an MGLRU emulator, and LRU/CLOCK are simplified reference policies.
The original cgroup experiment is unchanged.

## State and cost

Equal-sized pages, one fixed-capacity pool, per-page resident last-access
index, saturating resident hit counter, dirty bit and application identifier.
An access tuple contains app ID, page ID and a write flag. First touch
creates a dirty demand-zero page; evicting dirty data writes backing store;
returning to an evicted page reads backing store. Costs (dimensionless)
default to 1 for first touch, 8 for read and 4 for write; all I/O is serial.
Sensitivity cases use (1,16,2) and (1,4,12).

Excluded: actual Linux generations, memcg/NUMA interactions, readahead,
compression, asynchronous I/O, concurrent faults, dirty throttling, shared
pages, TLB, variable folio sizes and real observed memory traces. The trace
is fixed regardless of policy, so task scheduling feedback is not modeled.

## Policy synthesis

Candidate scores the oldest at most eight resident pages using bounded
integer features: recency, resident hit count, current demand's app mismatch
and dirty state. A higher score evicts first; ties favor the oldest candidate.
The initial score weights (1,0,0,0) exactly reproduce LRU decisions in this
representation (including saturated ages). This is **behavioral reproduction
of LRU**, not learned imitation of MGLRU.

Two equal-budget searches start from LRU and a fixed rule. Each evaluates
32 proposals on four training scenarios. Random and local search use the
same recorded seed; the winning method is nominated by mean normalized
cost plus a penalty for a worst training regression greater than 5%.
The evaluation split contains eight synthetic cases, including a new burst
pattern and five instead of four applications. Seeds and hashes are logged.
No held-out scores are used for nomination.

Selected integer weights: (0,8,44,29). The recency term is zero, but the
candidate window still uses LRU ordering. This is a deliberately limited
first search space, NOT a neural program synthesizer or an unrestricted
algorithm discovery system. The C scorer is generated with fixed weights;
the search process is not executed on the page-selection hot path.

## Initial measured simulation results

Default costs, 2,400 references per case, eight held-out cases:

| Policy | Mean normalized cost | Worst cost ratio vs LRU | Wins vs LRU |
|---|---:|---:|---:|
| LRU | 1.0000 | 1.0000 | 0/8 |
| CLOCK | 1.0145 | 1.0560 | 3/8 |
| Fixed score | 0.9818 | 1.0039 | 5/8 |
| Equal-budget random search | 0.9549 | 1.0067 | 6/8 |
| Nominated local search | 0.9517 | 1.0073 | 7/8 |
| Belady fault oracle | 0.6164 | 0.8709 | 8/8 |

Mean refault ratio of nominated candidate: 0.9418. Mean cost ratios under
the two alternative cost assumptions: 0.9466 and 0.9573, respectively.
Belady has full future access information and minimizes equal-page
fault count under the simplified model; it is not an exact weighted
read/write cost optimum. Its runtime overhead is excluded.

Capacity sweep: for each held-out case, the LRU cost and p95 at its
reference page count establish two thresholds. Both policies are independently
tested at all grid values (32..128 by 8, plus the reference); the minimum
tested passing capacity is selected. Candidate: five better, two equal,
one worse; mean relative page-count reduction 16.06%. This is a coarse,
bounded-grid proxy and not physical RAM savings, real application latency
or a statistical generalization claim. No tuning follows this sweep.

## Native execution / verification

`make native-bench` measures the compiled score-and-select function
over a preallocated table of 4,096 eight-candidate feature arrays, without
allocation, kernel locks, candidate collection, or I/O. Seven samples;
each 2,097,152 decisions, batch = eight candidate pages, GCC -O3, x86-64
KVM guest (AMD EPYC 9254, 4 vCPUs visible). Clock/frequency policy was not
available in the guest; no cycle-normalized or real-kernel timing claims.
Observed range 10.221–15.137 ns, median 12.040 ns/decision. This is a
microbenchmark, not a speedup over the native MGLRU implementation.

C↔Python differential tests compare 3,000 randomly generated feature
sets for both generic and fixed candidate weights, with complete replay
comparisons on additional traces. Model invalid outputs fall back to
the oldest eligible candidate; empty or unsupported windows are rejected.
`formal/VictimSelection.lean` proves abstract selection bounds, nonempty
selection and checked-fallback properties. It does not prove native C
refinement, pointer safety, kernel integration, concurrency, or rollback
state consistency. `make formal` includes these new proofs and prior
cgroup-policy theorems.

## Reproduction and next gate

```sh
make check && make formal
make simulate
make capacity
make native-bench
```

Raw JSON reports are generated under ignored `results/`.
The checked-in `sim-v1-summary.json` captures train/held-out trace hashes,
per-case primary cost metrics, search histories, sensitivity and capacity
results. Published evaluation seeds are now known; do not use them as
fresh held-out validation for a later candidate.

Next research gate: introduce real anonymous-page traces, implement or
calibrate a stronger MGLRU-inspired reference against Linux counters,
measure feature extraction and state overhead, then extend the search to
algorithm structure or model-guided synthesis. No deployment, SOTA claim,
or automatic promotion until the full kernel adapter and rollback tests pass.
