# Rust and Tetanus on Apple M4

This is the preserved Tetanus 0.1 baseline. See the [0.2 optimization study](PROGRESS.md) for the subsequent run.

**The strongest result was executable size.** Across five single-file Rust programs, Tetanus produced 62–66% smaller native executables. Building them took 2.66–4.93 times as long as compiling directly with Rust. Runtime depended on the workload and the Rust overflow setting.

The first program, [Fibonacci at 10](../tests/pass/functions.rs), printed `fib(10) = 55, even = false` through both paths. Its median launch-to-exit time differed by only 0.22 ms. This program mostly measures launching, printing and exiting. Four longer programs separate computation, memory traffic and text processing.

[All measurement tables](results/tables.md) · [CSV summary](results/summary.csv) · [Primary samples](results/samples.json) · [Sensitivity samples](results/supplement.json) · [Generated Blood](results/generated)

## Native execution

The main comparison keeps integer overflow checks enabled on both sides. Each cell below lists **Rust / Tetanus**. Times and memory are the medians of 24 measured launches per binary. The file size comes from the final optimized build. A negative time change favors Tetanus.

| Workload | Elapsed ms | CPU ms | Peak RSS MiB | Executable KiB | Time change |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Startup and print](../tests/pass/functions.rs) | 3.41 / 3.64 | 2.32 / 2.58 | 1.58 / 1.52 | 431.1 / 148.7 | +6.5% |
| [500,000 Collatz sequences](programs/collatz.rs) | 76.95 / 76.73 | 74.68 / 74.27 | 1.58 / 1.47 | 431.0 / 148.7 | −0.3% |
| [Recursive Fibonacci at 38](programs/recursion.rs) | 94.75 / 73.96 | 91.83 / 72.02 | 1.58 / 1.47 | 430.8 / 148.7 | −21.9% |
| [16 MiB prime sieve](programs/sieve.rs) | 46.00 / 46.22 | 43.81 / 43.64 | 17.59 / 17.48 | 430.8 / 148.8 | +0.5% |
| [500,000 string records](programs/strings.rs) | 37.01 / 18.81 | 36.47 / 18.24 | 1.59 / 1.53 | 432.1 / 164.9 | −49.2% |

- **Text processing showed the clearest speed difference.** The Blood program finished first in 24 of 24 pairs. Both produced 14,888,890 bytes of aggregate record length and 29,551 matches. Tetanus used about half the CPU time and executed about 436 million instructions versus Rust's 1,012 million. The [generated loop](results/generated/strings.blood) uses Blood's display, append and substring routines. These measurements cover the combined loop. They do not isolate individual library routines or count heap allocations.
- **Recursion also favored Tetanus** in 23 of 24 pairs. It used fewer cycles despite retiring more instructions. One Tetanus launch took 174 ms. The median advantage describes typical throughput here and gives no guarantee about tail latency.
- **Collatz and the sieve were effectively tied** with checked arithmetic. The median differences were below 0.5%, well inside the observed spread. The sieve found 1,077,871 primes using a 16 MiB byte vector. Its peak RSS difference was about 112 KiB.
- **Startup was noisy.** Rust finished first in 16 of 24 pairs. The middle half of paired Tetanus/Rust ratios spanned 0.96–1.29. A second run reversed most of the small gap. There is no dependable startup winner here.

The four longer programs used about 96–99% of one CPU core on both paths. Tetanus reduced peak resident memory by only 64–112 KiB across the five cases. The separate physical footprint readings were within 0.05 MiB. Smaller files did not translate into similarly large working-memory reductions.

## Rust's usual optimization setting changes one result

A separate run compared three builds of the same sources, rotating through all six execution orders. Each column is the median of 18 launches after two warmup rounds. Compare columns within this table because the timing session and host load differed from the primary run.

| Workload | Rust `-O` ms | Rust `-O -C overflow-checks=yes` ms | Tetanus ms | Tetanus vs Rust `-O` |
| --- | ---: | ---: | ---: | ---: |
| Startup and print | 1.38 | 1.46 | 1.39 | +0.7% |
| Collatz | 51.34 | 73.94 | 73.18 | +42.5% |
| Fibonacci | 83.32 | 89.03 | 69.32 | −16.8% |
| Sieve | 44.52 | 44.29 | 44.72 | +0.4% |
| Strings | 38.82 | 38.60 | 19.45 | −49.9% |

**Collatz is the important exception.** Changing just the Rust overflow-check flag moved its median from 51.34 to 73.94 ms. Tetanus stayed close to checked Rust and took 42.5% longer than ordinary optimized Rust. All three binaries returned the same total of 62,134,795 steps. The results support keeping both comparisons visible.

## Build cost and translation

These are independent median timings over eight measured builds per path per program. Rust and Tetanus each start from Rust source and end with an optimized executable. Emit is the user's default conversion to a checked Blood file. Blood only starts with a previously generated Blood file.

| Workload | Rust build ms | Tetanus build ms | Build ratio | Emit ms | Blood only ms | Translator core µs/file |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Startup and print | 104.52 | 407.21 | 3.90× | 124.46 | 382.80 | 6.87 |
| Collatz | 88.33 | 384.85 | 4.36× | 145.14 | 302.22 | 5.41 |
| Fibonacci | 67.94 | 335.02 | 4.93× | 154.72 | 263.31 | 3.17 |
| Sieve | 82.23 | 283.79 | 3.45× | 112.49 | 286.88 | 5.31 |
| Strings | 110.61 | 293.91 | 2.66× | 119.17 | 248.63 | 4.93 |

- **Build CPU and memory.** Tetanus used 336–387 ms of CPU and 132–142 MiB peak RSS per native build. Rust used 105–148 ms of CPU and 86–100 MiB. Checked emission used 24–36 ms CPU and 45–47 MiB. [The full tables](results/tables.md#building-from-source) include user and system CPU, core utilization, quartiles, minimums and maximums.
- **Where the time goes.** Direct calls to [the translator](../src/compiler.blood) took 3–7 µs per file in memory for these 161–371 byte inputs. This measurement used eight batches of 2,000 calls after two warmup batches. The [timing entry](frontend.blood) checks the total byte count and final translated source against the emitted file. The CLI also starts a process, sets up a temporary package, runs Blood validation, writes the destination and cleans up. Blood compilation alone consumed most of the native build budget. Build calls do not perform the separate emit-and-check step, so adding those two columns would double-count work.
- **One build and one run.** Rust was faster for that workflow on all five inputs. At the primary medians, it takes roughly 11 executions of the string loop or 13 executions of recursive Fibonacci to recover the longer Tetanus build. Those estimates divide the build-time difference by the runtime saving and round up. They assume repeated identical launches.
- **Best optimization target.** For repeated edits, measure the effect of reusing a validated package and incremental build store with isolation between inputs. The microsecond measurements leave little room for a parser optimization to improve the current end-to-end times on small files.

## Disk space

Tetanus itself occupies 769,476 bytes. Its local Blood toolchain occupies about 248 MiB on this checkout. Those are development costs. The generated native executables link only to the system library on this Mac, as do the Rust executables in this comparison.

Stripping copies of both sets of executables narrowed the Tetanus size advantage to 50–55%. The Tetanus machine-code sections were also 50–57% smaller. Conversely, the human-readable Blood files were about 2–3.1 times the Rust source size. Explicit types, distinct variable names and expanded formatting contribute to that growth. See [byte counts](results/tables.md#file-sizes-in-bytes).

## Method and limits

- This run started on 2026-12-30 at 04:15 UTC on a 10-core Apple M4 with 16 GiB RAM, macOS 27.3 arm64 and 16 KiB pages. The main run used rustc 1.94.1, Blood 0.0.27 and Tetanus 0.1.0. The [raw record](results/samples.json) includes compiler versions, source hashes, output hashes and observed load.
- Rust used `--edition=2021 -C opt-level=3 -C lto=off -C overflow-checks=yes -C debuginfo=0`. Blood used `--release --opt=3 --lto=off`. Both used their own backends, runtime libraries and default CPU targets. The three-way sensitivity run used the flags shown in its table.
- Each main build used a fresh output executable and fresh local Blood store, with a shared temporary object cache and warmed OS file cache. Rust used direct rustc with no incremental cache. No disk caches were flushed. These figures describe fresh local builds with warm toolchains.
- The [runner](measure.py) alternates Rust first and Tetanus first, discards two warmup rounds and checks exit status and exact output. It launches the executables directly with the same output destination type. It measures elapsed time from spawn through exit, including process startup. It keeps file setup and result comparisons outside the timer. It retains outliers.
- CPU time is user plus system time from `wait4`. One busy core corresponds to 100%. Builds include waited-for child CPU. Peak RSS is the largest individual high-water value in the measured process tree. It does not represent simultaneous total memory for all processes. See Apple's [resource accounting](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/kern_resource.c#L1750-L1763) and [RSS units](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/man/man2/getrusage.2#L93-L94).
- Four additional launches of each native executable collected instructions, cycles and peak physical footprint with [macOS time -l](https://github.com/apple-oss-distributions/shell_cmds/blob/main/time/time.c#L238-L300). Those counters are separate from the timing samples. Host scheduling, frequency changes and background work can affect results. The machine was shared, with no core pinning or power isolation.
- All five workloads are small, deterministic, single-threaded programs in Tetanus's supported subset. These results cannot predict larger crates, real application workloads, multithreading, network or disk-heavy workloads, energy use or the behavior of Rust as a whole.

## Reproduce

The measurements above used Tetanus 0.1. The [archived sources](v0.1-source.zip) preserve the compiler for that run. The current `make bench` writes a separate set of files under `benchmarks/v0.3-results`. The [new report](V03.md) describes reproduction and comparison.

For an environment without access to macOS hardware counters, run `python3 benchmarks/measure.py --no-counters`, `python3 benchmarks/summarize.py`, and `python3 benchmarks/supplement.py`. The [supplement](supplement.py) writes separate per-run measurements and verifies the primary compiler and workload hashes.
