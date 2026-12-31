BLOOD ?= $(if $(wildcard .toolchain/bin/blood),$(CURDIR)/.toolchain/bin/blood,blood)
export BLOOD
export BLOOD_TOOLCHAIN := local
export BLOOD_CALLS := off

.PHONY: all seed check test compare book language registry bench optimize verify-bench goals upstream progress
all: tetanus

tetanus: package.blood $(wildcard src/*.blood)
	"$(BLOOD)" build --offline --release --opt=3 --lto=off -o $@
ifeq ($(filter seed,$(MAKECMDGOALS)),)
	@./$@ --prepare-seed || echo "Using fresh Blood stores without a seed" >&2
endif

seed: tetanus
	./tetanus --prepare-seed

check:
	"$(BLOOD)" check --offline
	"$(BLOOD)" lint

test: check tetanus
	"$(BLOOD)" test --release --offline
	python3 tests/compat.py

compare: check tetanus
	"$(BLOOD)" test --release --offline
	python3 tests/compat.py --rustc
	python3 tests/cargo.py
	python3 tests/bench_targets.py
	python3 tests/async_cases.py
	python3 tests/polling_cases.py
	python3 tests/lifetime_cases.py
	python3 tests/trait_cases.py
	python3 tests/units_cases.py
	python3 tests/native_calls.py
	python3 tests/collections_cases.py
	python3 tests/iterator_cases.py
	python3 tests/boxed_cases.py
	python3 tests/cell_cases.py
	python3 tests/memory_cases.py
	python3 tests/pointer_cases.py
	python3 tests/network_cases.py --compile-only
	python3 tests/build_inputs.py
	python3 tests/artifacts.py
	python3 tests/seed_cases.py
	python3 tests/cfg_cases.py
	python3 tests/upstream_cases.py
	python3 tests/test_upstream.py
	python3 tests/regions_cases.py
	python3 tests/bounds_cases.py
	python3 tests/borrow_cases.py
	python3 tests/loans_cases.py
	python3 tests/resolution_cases.py
	python3 tests/opaque_cases.py
	python3 tests/edition_cases.py
	python3 tests/array_cases.py
	python3 benchmarks/test_targets.py

registry: tetanus
	python3 tests/registry_cases.py --extended
	python3 tests/registry_guards.py

language: tetanus
	python3 tests/language_book.py
	python3 tests/language_runtime.py

book: tetanus
	python3 tests/book.py
	python3 tests/book_runtime.py
	python3 tests/coverage.py

bench optimize verify-bench goals: BENCH_RESULTS ?= benchmarks/v0.21-results

progress: tetanus
	python3 tests/upstream.py --all-standalone --no-regressions

upstream: tetanus
	python3 tests/upstream.py --all-standalone --require-complete

goals: verify-bench
	python3 benchmarks/targets.py "$(BENCH_RESULTS)" --require-complete

bench: tetanus
	python3 benchmarks/measure.py --results "$(BENCH_RESULTS)"
	python3 benchmarks/summarize.py "$(BENCH_RESULTS)"
	python3 benchmarks/format_control.py "$(BENCH_RESULTS)"
	python3 benchmarks/supplement.py "$(BENCH_RESULTS)"
	python3 benchmarks/store.py "$(BENCH_RESULTS)"
	python3 benchmarks/workspace.py "$(BENCH_RESULTS)"

optimize: tetanus
	python3 benchmarks/optimize.py "$(BENCH_RESULTS)"
	python3 benchmarks/clone_control.py "$(BENCH_RESULTS)"
	python3 benchmarks/seed_control.py "$(BENCH_RESULTS)" $(if $(PREVIOUS_DRIVER),--previous "$(PREVIOUS_DRIVER)" $(if $(filter 1,$(REPREPARED)),--reprepared))
ifneq ($(PREVIOUS_DRIVER),)
	python3 benchmarks/blood_stages.py "$(BENCH_RESULTS)" --previous "$(PREVIOUS_DRIVER)"
	python3 benchmarks/targets.py "$(BENCH_RESULTS)" --write
endif

verify-bench:
	python3 benchmarks/verify.py "$(BENCH_RESULTS)"
