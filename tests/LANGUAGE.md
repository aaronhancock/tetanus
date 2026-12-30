# Rust Book compatibility in Tetanus 0.4

The [compile probe](language_book.py) checks all 482 code blocks with a main function in the installed English edition of *The Rust Programming Language* for rustc 1.94.1. The book uses Rust 2024. Both versions of Tetanus check the same source digests in standalone mode. Each accepted listing must translate to Blood and pass Blood validation. No Rust executable is substituted for an unsupported translation.

| Result | [0.3](language-v0.3.csv) | [0.4](language.csv) |
| --- | ---: | ---: |
| rustc accepts | 360 | 360 |
| Valid listings translated | 245 (68.1%) | 333 (92.5%) |
| Valid listings still rejected | 115 | 27 |
| Both reject | 116 | 122 |
| Only rustc rejects | 6 | 0 |

Tetanus accepts 88 additional listings and retains all 245 previous successes. The six former false acceptances involved a mutation during a shared borrow, a missing field lifetime, ambiguous output lifetime elision, a slice borrowed from local storage, a moved enum payload and a trait call without a concrete implementor. The results above use the default translator. The optional `--strict` standalone mode adds a separate Rust 2021 check.

## Remaining valid listings

The numbers refer to the `trpl_` identifiers in the [per-listing diagnostics](language.csv). Each listing has one primary category. Several need multiple features.

| Listings | Count | Main work needed |
| --- | ---: | --- |
| 258 | 1 | Parsing and representing `std::net::IpAddr` |
| 431–438 | 8 | `RefCell` runtime borrowing, recursive structures, shared ownership and weak references |
| 550, 553, 555, 556, 560 | 5 | Raw address casts, disjoint mutable slices, raw slice construction and mutable statics |
| 582, 583, 602 | 3 | Boxed callable trait objects and closure dispatch |
| 617–625, 644 | 10 | TCP listeners and streams, buffered I/O, thread pools and shutdown |
| **Total** | **27** | |

## How to read the results

Run `make language` with the matching rust-docs component to reproduce the CSV. The harness verifies every source digest and compares independent rustc metadata generation with `tetanus check` in fresh directories. Compiler crashes and regressions against the 0.3 successes fail the run.

These are compile comparisons. Some listings declare interfaces or demonstrate errors, depend on omitted files or crates, run indefinitely, or illustrate unsafe operations. A pair of rejections can have different causes. The test never runs extracted programs. A successful declaration of a pinned receiver or an async trait method gives no evidence of suspension, task scheduling or polling a stream.

The [Rust By Example report](COVERAGE.md) tracks a different corpus and includes reviewed runtime tests. The [Cargo suite](cargo.py) and [generated inputs suite](build_inputs.py) exercise package selection, resolution, build scripts and selected macro expansion. Neither book measures compatibility across the crates.io ecosystem.
