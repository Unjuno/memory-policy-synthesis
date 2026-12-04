PYTHON ?= python3
CC ?= gcc
CFLAGS ?= -std=gnu11 -O2 -Wall -Wextra -Werror
.PHONY: all generate check formal clean
all: check
generate:
	$(PYTHON) tools/compile_policy.py
build/policy: policies/candidate.json tools/compile_policy.py tools/policy_lib.py
	$(PYTHON) tools/compile_policy.py
	$(CC) $(CFLAGS) build/policy.c -o build/policy
build/workload: src/workload.c
	mkdir -p build
	$(CC) $(CFLAGS) src/workload.c -o build/workload
check: build/policy build/workload
	$(PYTHON) -m unittest discover -s tests -v
formal: generate
	@command -v lean >/dev/null || (echo 'Lean 4 is not installed; formal check UNVERIFIED' >&2; exit 1)
	LEAN_PATH=formal lean -o formal/MemoryPolicy.olean formal/MemoryPolicy.lean
	LEAN_PATH=formal lean formal/Candidate.lean
	lean formal/VictimSelection.lean
clean:
	rm -rf build formal/*.olean formal/*.ilean

.PHONY: simulate capacity native-bench
simulate:
	$(PYTHON) -m sim.optimize --budget 32 --events 2400
capacity:
	$(PYTHON) -m sim.capacity
native-bench:
	$(PYTHON) -m sim.generate
	$(CC) -O3 -std=c11 -Wall -Wextra -Werror -Ibuild sim/policy.c sim/bench_native.c -o build/sim_bench
	./build/sim_bench
