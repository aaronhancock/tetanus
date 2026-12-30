# Tetanus compatibility report

Measured with tetanus 0.15.0 and rustc 1.94.1 (e408947bf 2026-03-25). The reference is the English Rust By Example book installed with this local Rust toolchain. This probe measures standalone examples. It cannot establish language-wide compatibility.

| Check | Result |
| --- | ---: |
| Rust code blocks containing a main function | 245 |
| Accepted by rustc during metadata generation | 219 |
| Tetanus 0.1 passed Blood validation | 17/219 |
| Tetanus 0.2 passed Blood validation | 150/219 (68.5%) |
| Current Tetanus passed Blood validation | 219/219 (100.0%) |
| Newly accepted / previously accepted now rejected | 69 / 0 |
| Valid examples still rejected by Tetanus | 0 |
| Both rejected / only rustc rejected | 26 / 0 |
| Reviewed optimized executables matching stdout, stderr and zero status | 175/175 |
| Matching programs with nonempty stdout in that group | 143 |
| Additional system and collection comparisons | 19 |
| Expected panics with matching status | 9 |
| Distinct programs exercised at runtime | 203/219 |

The [compile probe](book.py) compares standalone snippets as printed, including illustrative compile errors. It uses Rust 2021 except for snippets marked 2015. It does not fetch dependencies, recover omitted project files, or execute any extracted code. Two rejections can have different causes.

The [runtime probe](book_runtime.py) only builds and runs an allowlist of reviewed examples whose source digests agree with the [original manifest](book-v0.1.csv). It compares optimized builds with Rust overflow checks enabled. Empty output can mean an assertion-only program or a declaration-only example. The runtime sample is selected for deterministic comparisons and cannot estimate the success rate for an arbitrary Rust program.

The [additional comparisons](book-scenarios.csv) cover [system programs](book_system.py) in isolated directories and [hash collections and panics](book_unordered.py). They check observable results including filesystem changes, preserve duplicate records when normalizing unordered output and require exit 101 for expected panics. Panic diagnostics are runtime-specific. These comparison rules are different from byte-for-byte output matching.

The 16 compile-only examples 262–277 have x86-64 assembly gated off on this ARM64 host. Passing validation provides no evidence of assembly support. Other successes include declarations or inactive test blocks with empty main functions, including examples 106, 238 and 239.

Compiler SHA-256 `c8493898ecb60be8c0e2787834b93452a46e0cd7d1d03e66c9f9a0915b9893c4`

[Every compile result](book.csv) · [Runtime results and stdout digests](book-runtime.csv)

## Changes from version 0.2

Each example previously rejected is counted once under its primary feature area. A program can exercise multiple features.

| Area | Newly accepted | Still blocked |
| --- | ---: | ---: |
| Generics, traits and ownership | 22 | 0 |
| Files, processes, arguments and concurrency | 17 | 0 |
| Errors, strings and collections | 9 | 0 |
| Patterns, control flow and type inference | 7 | 0 |
| Closures and function parameters | 5 | 0 |
| Module visibility, imports and local items | 5 | 0 |
| Foreign calls, unsafe code and assembly | 4 | 0 |

## Scope

Cargo is evaluated separately by [offline workspace tests](cargo.py). The book does not measure compatibility with the full standard library, third-party crates, the Rust borrow checker, procedural macros, async execution or other CPU targets.
