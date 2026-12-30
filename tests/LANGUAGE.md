# Rust Book compatibility in Tetanus 0.12

**All 360 valid listings translate to Blood.** The [compile probe](language_book.py) checks every Rust block with a main function in the installed English edition of *The Rust Programming Language* for rustc 1.94.1. It verifies the source hashes and editions, asks rustc to emit metadata and runs Tetanus with the same Rust edition as rustc and without a rustc precheck. A pass requires the generated Blood to validate. All 122 listings rejected by rustc also fail in Tetanus. The reasons can differ.

| Outcome | [0.3](language-v0.3.csv) | [0.4](language-v0.4.csv) | [0.12](language.csv) |
| --- | ---: | ---: | ---: |
| Accepted by rustc | 360 | 360 | 360 |
| Validated by both | 245 | 333 | 360 |
| Only rustc accepts | 115 | 27 | 0 |
| Both reject | 116 | 122 | 122 |
| Only Tetanus accepts | 6 | 0 | 0 |

## How the 27 translations added in 0.5 were tested

The [runtime comparison](language_runtime.py) builds 17 reviewed listings and compares exit status, stdout and stderr. It checks all selected hashes before compiling anything. The other ten listings have compile checks only. They demonstrate an invalid raw slice or run network servers. Separate fixtures exercise supported operations with bounded inputs.

| Rust Book IDs | Count | Behavior and additional evidence |
| --- | ---: | --- |
| 258 | 1 | IP parsing. [Network tests](network_cases.py) distinguish standard addresses from user-defined types with the same names. |
| 431–438 | 8 | Shared ownership, recursive structures, weak references and interior mutability. [Graph tests](cell_cases.py) include reassignment and a conflicting runtime borrow. |
| 550, 553, 555, 556, 560 | 5 | Integer addresses, mutable slice splitting, raw views and single-threaded mutable statics. The [memory tests](memory_cases.py) check bounds and aliasing. Listing 556 would construct a slice from an arbitrary address. It is never run. Tetanus traps on an unbacked slice instead of accessing host memory. |
| 582, 583, 602 | 3 | Boxed callbacks. [Closure tests](boxed_cases.py) cover captured values, repeated calls, mutation, shadowing, consumed callbacks and rejected transfers between threads. |
| 617–625 | 9 | TCP listeners, buffered reads, file responses and worker threads. The [loopback suite](network_cases.py) tests finite servers, concurrent clients and shutdown. |
| 644 | 1 | A pool definition with worker handles and a shared channel receiver. Its main function never constructs a pool. A separate [queue test](boxed_cases.py) sends three real jobs, executes them and joins the worker. This does not establish arbitrary thread-pool shutdown semantics. |

Run `make language` for both Rust Book probes and `make compare` for the generated fixtures. Use `python3 tests/network_cases.py` on a host with loopback socket access to exercise TCP traffic.

## Scope

The 482 listings are a fixed educational corpus. Many are small, some define unused functions, and the translator checks generic bodies on specialization. Neither compile agreement nor the runtime sample establishes full Rust compatibility. The compiler still lacks general lifetime and trait solving, general asynchronous executors, arbitrary unsafe operations and large parts of the standard library. See [semantic limits](../README.md#semantic-limits).

The [Rust By Example report](COVERAGE.md) describes a separate corpus. The [Cargo suite](cargo.py), [target selection tests](bench_targets.py) and [build input tests](build_inputs.py) cover package selection, dependencies, test harnesses, build scripts and selected procedural macro expansion.
