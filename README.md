<p align="center">
  <img src="assets/tetanus.png" alt="Tetanus" width="740">
</p>

# Tetanus

Tetanus is an open-source Rust-to-Blood compiler written in [Blood](https://blood-lang.org/). Translate Rust programs into readable Blood source, build native executables, and explore how the two languages handle ownership, types, and errors.

**Version 0.22.0 supports a subset of Rust.** On Apple Silicon, Tetanus passes Blood validation for all 219 standalone programs accepted by rustc in the pinned Rust By Example corpus. Runtime checks cover 203 of those programs. The other 16 contain x86-64 assembly excluded on this target.

Tetanus also translates **360 of 360** valid standalone listings from *The Rust Programming Language*. Both compilers reject the other 122 listings. The [Rust Book report](tests/LANGUAGE.md) describes the 27 translations added in 0.5, the runtime checks and the limits of this comparison.

On `main`, Tetanus accepts **922 of 987 valid programs** and rejects **all 1,311 invalid programs** in the pinned standalone Rust compiler suite. It matches Rust on **558 of 572** valid run-pass programs. Matching rejections can have different causes. [Compatibility criteria and remaining gaps](docs/COMPATIBILITY.md) explain what the tests cover, and the [0.22 report](tests/STANDALONE.md) records the release baseline.

[Rust By Example](tests/COVERAGE.md) · [Rust Book](tests/LANGUAGE.md) · [Language coverage](#language-coverage) · [Performance measurements](benchmarks/V22.md) · [MIT license](LICENSE)

## Try it

Install Blood 0.0.27 and Make. Run these commands from the repository root. The compiler and toolchain binaries are built or installed locally.

```sh
make
./tetanus run examples/hello.rs
# Hello from Tetanus!
./tetanus emit examples/hello.rs
```

| Command | Result |
| --- | --- |
| `./tetanus file.rs` | Write `file.blood` beside the input |
| `./tetanus compile file.rs -o output.blood` | Choose an explicit destination |
| `./tetanus emit file.rs` | Write the checked Blood source to standard output |
| `./tetanus emit file.rs --emit-package output` | Write a standalone Blood package into a new directory |
| `./tetanus check file.rs` | Check without writing a destination file |
| `./tetanus build file.rs -o program` | Compile an optimized native executable with Blood |
| `./tetanus run file.rs -- arg` | Build a temporary development executable with inherited standard streams and optional arguments |
| `./tetanus --strict check file.rs` | Require rustc to accept the program before translation |
| `./tetanus --edition=2024 check file.rs` | Select Rust 2015, 2018, 2021 (default) or 2024 |

Cargo uses the edition of each target. Standalone commands accept `--edition` together with `--strict`. Use `--strict` before any standalone command to add rustc's type and borrow checks. This requires rustc on PATH or in `RUSTC`. A successful check still requires a valid Blood translation. Tetanus uses Blood for every executable it builds.

Use `--emit-package output` with either `emit` or `cargo emit` to build independently with Blood. Run `blood build --offline` from the new directory. The package includes the generated Blood, its manifest and any native support sources. Code that calls `std::hint::spin_loop` also needs a C compiler to build the processor hint.

### Cargo projects

Install Cargo for package discovery. The [thermometer workspace](examples/cargo/Cargo.toml) contains a binary, a file-backed module and a local library. Try the two temperature scales and run the library tests.

```sh
manifest=examples/cargo/Cargo.toml
./tetanus cargo check --manifest-path "$manifest" --workspace
./tetanus cargo run --manifest-path "$manifest"
./tetanus cargo run --manifest-path "$manifest" --features fahrenheit
./tetanus cargo test --manifest-path "$manifest" --workspace
./tetanus cargo emit --manifest-path "$manifest" --bin thermometer
./tetanus cargo build --manifest-path "$manifest" -o thermometer
```

Cargo commands default to offline operation. For projects using only local paths, Tetanus normally asks Cargo for workspace metadata without resolving external dependencies. An active external dependency or a lockfile flag requests full offline resolution. This can create or update `Cargo.lock` unless you use `--locked` or `--frozen`. On ordinary locked builds Tetanus reuses the full response to select workspace members by package ID. Selections with member-specific feature flags can require a separate discovery step. Registry and Git sources must already be available through Cargo's cache or source replacement configuration. Cargo supplies package IDs, library names and aliases. Tetanus translates the selected Rust source, including supported dependencies, into a combined Blood program.

| Selection | Options |
| --- | --- |
| Package | `-p NAME`, repeated `-p` or `--workspace` with optional `--exclude NAME` for check and test |
| Target | `--bin NAME`, `--example NAME`, `--lib`, `--test NAME` |
| Groups | `--bins`, `--examples`, `--tests`, `--bench NAME`, `--benches` and `--all-targets` for check and test |
| Tests | `--no-run`, a positional name filter and, after `--`, additional filters, `--exact`, `--skip NAME`, `--ignored`, `--include-ignored`, `--list` and `--nocapture` |
| Features | `--features a,b`, `--no-default-features`, `--all-features` |
| Lockfile | `--locked`, `--frozen` |
| Execution | `--release`, `--` followed by program arguments for run |

Library targets support check and test. Build defaults to a binary in the package's `target/tetanus` directory. The test runner executes zero-argument tests sequentially and stops at the first failure. Ignored tests are skipped by default. `--no-run` builds temporary executables without launching them. Default test selection also builds examples. The [benchmark selection tests](tests/bench_targets.py) cover manifest overrides, required features and explicit targets.

`#[should_panic]` tests run first in separate processes. The harness checks a panic payload written by the translated panic path, including an optional `expected` substring. This covers explicit panics, assertions, and selected `Option` and `Result` methods. An unrelated nonzero exit or native trap fails the test. Output from ordinary tests uses the inherited streams. Diagnostics, panic text and the order of execution can differ from libtest. Doctests, custom harnesses, and unstable `#[bench]` functions are unsupported.

The [Cargo comparison suite](tests/cargo.py) includes offline registry archives, two versions of a crate, a vendored Git dependency, patches and feature selection.

### Build scripts and procedural macros

**Use these options only with trusted projects and dependencies.** Default translation rejects active build scripts and procedural macros. The optional paths below allow Cargo to execute third-party code. Offline flags govern Cargo dependency resolution. They do not sandbox build scripts or macros.

```sh
./tetanus cargo check --trusted --manifest-path Cargo.toml
./tetanus cargo emit --trusted --expand --manifest-path Cargo.toml --bin my-app
```

- `--trusted` runs Cargo's checks, reads per-package build output and passes custom configuration, generated paths and script variables to the translator. For multi-member checks, the selected packages share a Cargo invocation so build scripts see the unified dependency features. Supported inputs include `env!`, `concat!`, `include!`, `include_str!` and `include_bytes!`. The default source loader reads selected Cargo metadata and script variables. It never resolves arbitrary shell variables in `env!`.
- `--trusted --expand` also requires `cargo-expand` on PATH. Tests use version 1.0.127. Expansion requires a single selected package. The selected target is expanded before translation. Tetanus handles selected expansions, including examples of function-like, attribute and derive macros in [the build input suite](tests/build_inputs.py). Expanded Rust must still fit the translator. Dependency targets are translated separately. Macro-generated harnesses, arbitrary compiler-internal operations and Cargo linker directives are unsupported. With expansion, use a new filename for `-o`.
- Generated code may embed file contents, build paths and environment values. Review it before sharing. The [tests](tests/build_inputs.py) rebuild generated programs independently with Blood.

### Translating part of a dependency

For a trusted application, try `./tetanus cargo run --locked --trusted --reachable`. Cargo checks the full selected build first. Tetanus then follows identifiers from the application into directly imported libraries, including helper functions and constants. It can skip unused methods on simple inherent implementations. This allows a caller to use supported operations in a library that also contains unsupported Rust. With `--expand`, a macro-only dependency may disappear from the expanded caller.

This experimental pass matches names. Unrelated identifiers with the same spelling may keep extra code. Implicit trait calls, generated items, re-exports, glob imports and generic implementations can defeat the analysis. Shared or indirect dependencies and packages with a separate library for the selected binary use conservative translation. Always compare results against Rust.

The [registry suite](tests/registry_cases.py) compares ten pinned callers with Cargo. It checks the translated program and rebuilds its emitted source in a clean Blood package. Populate the local Cargo cache with the versions below. The two macro comparisons also need `cargo-expand`.

| Dependency | Compared behavior | Translation path |
| --- | --- | --- |
| strsim 0.11.1 | Optimal string alignment with edits, transpositions and Unicode | Rust source |
| bytesize 1.3.3 | Decimal and binary units | Rust source |
| xterm-color 1.0.2 | RGB construction, channel access and perceived lightness | Rust source |
| cfg-if 1.0.4 | Conditional items | Expanded caller |
| rustversion 1.0.23 | Compiler-version attributes | Expanded caller |
| itoa 1.0.19 | Signed and unsigned integer formatting through 128 bits | Rust source |
| memchr 2.8.4 | First and last byte and substring matches | Blood API |
| smallvec 1.16.7 | Push, index, reverse, pop and convert to a vector | Blood API |
| serde_json 1.0.157 | Decode typed data and encode an integer vector | Blood API |
| tokio 1.55.0 | Send, close and try to receive on a one-shot channel | Blood API |

With `--trusted --reachable`, Tetanus recognizes selected APIs from four pinned crates and implements calls directly in Blood. Generated files identify these calls in comments. The original crates are still checked by Cargo. The tested Blood programs run without linking Rust implementations. These comparisons cover specific operations, with [implementation limits and source translation failures](docs/COMPATIBILITY.md#registry-results) recorded separately. Use `--source-only` to disable these implementations. Running `python3 tests/registry_cases.py --source-only` currently passes six callers and reports four failures.

### Repeated builds

During `make`, Tetanus checks and builds a fixed program that formats signed and unsigned integers with the local Blood compiler. It saves reusable compiler queries and release scan metadata. Eligible release builds copy these records into a new temporary directory. Each invocation still translates and builds the program. No caller source or executable goes back into the installed store. Use `make seed` to refresh it or set `TETANUS_SEED=off` for a completely empty store. A missing, changed or incompatible seed normally falls back to a regular build. `TETANUS_SEED=required` makes a failed seed load an error on eligible builds. Development builds, custom FFI manifests and explicit persistent stores bypass it.

Two optional caches address different costs. Point either at a **trusted, private, machine-local directory**. Both may retain sensitive project data and use more disk space as the source changes.

```sh
mkdir -p .toolchain
export BLOOD_TOOLCHAIN=local
export TETANUS_STORE="$PWD/.toolchain/dev-cache"
export TETANUS_CACHE="$PWD/.toolchain/dev-cache"
./tetanus check examples/readings.rs
./tetanus build examples/readings.rs -o .toolchain/readings
./tetanus build examples/readings.rs -o .toolchain/readings
unset TETANUS_STORE TETANUS_CACHE BLOOD_TOOLCHAIN
```

`TETANUS_STORE` reuses Blood's package store across validation and compilation. `TETANUS_CACHE` caches complete native outputs for build and run in a separate directory. Translation and requested Rust checks still run. The native key covers generated source, manifest, release mode, compiler file identities and version, and selected environment settings. With `BLOOD_TOOLCHAIN=local`, Tetanus also remembers the version of a direct native `blood` executable while its file identity and build settings remain unchanged. Shell wrappers still receive a version query. On a hit Tetanus verifies a private copy against the recorded digest and skips the Blood build. Check and emit always invoke Blood. Discard the native cache after changing system libraries, toolchain components or the host environment. The digest detects corruption and cannot protect against a writer who controls both files.

The default output path can replace an earlier Tetanus translation with its generated header intact. Use `-o` for a different destination. Explicit output paths may replace an existing file. Keep any hand-edited copy separately. Only run programs you trust.

The [workshop example](examples/workshop.rs) uses a borrowed struct, enum payloads, an array and pattern matching. Compare its [generated Blood](examples/workshop.blood) or run `./tetanus run examples/workshop.rs`.

The [readings example](examples/readings.rs) parses text with `Result`, propagates errors with `?`, implements `Display`, and sums the accepted values through an iterator. Compare the [generated Blood](examples/readings.blood). Running `./tetanus run examples/readings.rs` ends with `4 readings, sum = 42`.

## Build from source

Install the [official Blood toolchain](https://blood-lang.org/) at version 0.0.27 and run `make`. The Makefile uses `.toolchain/bin/blood` when present, then `blood` on PATH. Set `BLOOD` to an absolute executable path to override either choice. The [MIT license](LICENSE) covers this project. Third-party toolchains are installed separately.

```sh
make
make test      # Blood checks, lint, unit tests, and Python 3 compatibility tests
make registry  # compare ten callers, five variants and package selection guards
make compare   # compare with rustc, test Cargo, language features and caches
make book      # check the installed Rust By Example book, run reviewed examples, write report
make language  # check Rust Book listings and run 17 reviewed comparisons
python3 tests/network_cases.py  # exercise TCP over local loopback
make bench     # five workloads, formatting, caches and Cargo in benchmarks/v0.22-results
make optimize  # translation, borrowing and fresh build controls
make verify-bench  # verify source, compiler and benchmark hashes after both runs
make goals     # check performance thresholds with PREVIOUS_DRIVER set for make optimize
make progress  # fail if any previously matching upstream case regresses
make upstream  # require agreement on all 2,298 eligible UI cases (currently fails)
```

The optional expansion tests run when `cargo-expand` is available. Use `python3 tests/build_inputs.py --require-expand` to require them. The book tests run reviewed programs that use local files, processes and threads in temporary directories. The system tests require a POSIX host with `wc` and `sleep`. The book tests use the rust-docs component from the reference rustc 1.94.1 toolchain. They pin the reviewed runtime examples by SHA-256. Use `python3 tests/book.py --output elsewhere.csv` for a compile-only probe of a different edition of the book.

In the [0.22 benchmark report](benchmarks/V22.md), fresh compilation took 10.60% less time than 0.6 and 2.23× as long as rustc. Native programs used 0.7731× Rust’s elapsed time and 0.7709× its CPU time. These are geometric means of median ratios across five checked-release workloads on one Apple Silicon host. All seven [performance targets](benchmarks/v0.22-results/targets.md) passed. The [upstream test instructions](tests/UPSTREAM.md) describe the additional pinned archive.

The benchmarks require Python 3.9+, Rust and Blood. The macOS run includes system performance counters. See [measurement details](benchmarks/V22.md#reproduce) for other hosts.

## Language coverage

[Rust capability matrix](docs/COMPATIBILITY.md#rust-capability-matrix) · [New in 0.22](docs/COMPATIBILITY.md#language-changes-in-022) covers exported macros, interior mutability, nested destructors and vector inference.

[New in 0.16](docs/COMPATIBILITY.md#language-changes-in-016) covers generic trait implementations, custom collections and marker lifetimes.

[New in 0.15](docs/COMPATIBILITY.md#language-changes-in-015) covers conditional copies, nested field borrows and higher-ranked callbacks.

[New in 0.14](docs/COMPATIBILITY.md#language-changes-in-014) covers trait upcasts, borrowed slices, generic indexing and boxed futures.

[New in 0.13](docs/COMPATIBILITY.md#language-changes-in-013) covers checked 128-bit arithmetic, more generic types and direct translation of the `itoa` callers.

[New in 0.12](docs/COMPATIBILITY.md#language-changes-in-012) covers generic trait objects, inherited associated types, const parameters, async factories and slice patterns.

[New in 0.11](docs/COMPATIBILITY.md#language-changes-in-011) covers trait objects, borrowed fields, macro matching, associated constants and selected unsafe operations.

[New in 0.10](docs/COMPATIBILITY.md#language-changes-in-010) covers closure moves and copies, async closures, higher-ranked trait bounds and scoped macros.

[New in 0.9](docs/COMPATIBILITY.md#language-changes-in-09) covers edition selection, loan and trait checks, opaque types, array lengths and memory layout queries.

[New in 0.8](docs/COMPATIBILITY.md#language-changes-in-08) covers generic async functions, selected async methods, trait bounds, closure captures and checks in uncalled generic bodies. Use [the case list](tests/upstream-standalone.csv) to see where Tetanus and rustc still disagree.

[New in 0.6](docs/LANGUAGE-06.md) covers named lifetime relationships, selected blanket and generic trait implementations, self-waking futures, bounded raw pointer operations and library conversions. The guide includes runnable tests and known limitations.

| Area | Implemented |
| --- | --- |
| Source | ASCII and raw identifiers, nested comments, UTF-8, escapes, raw strings, byte and character literals, selected `cfg` and `cfg_attr` gates |
| Values | Signed and unsigned integers from 8 to 128 bits, 64-bit `usize` and `isize`, floats, booleans, tuples, arrays, shared slices, strings and boxes |
| Expressions | Arithmetic, casts, short-circuit logic, bit operations, blocks, conditionals, match guards, ranges, or-patterns and selected destructuring |
| Control flow | Bindings initialized directly or in both branches of a conditional, shadowing, assignments, `return`, `while`, `while let`, `if let`, `let … else`, integer ranges, collection loops and loop values |
| Functions | Forward calls, recursion, inherent methods, selected generic functions, enums and structs, statically known function pointers, selected associated constants in generic code, associated types, selected static and dynamic trait calls, default type arguments on traits and records, unsafe trait markers, operator overloads, local closures and boxed `Fn`, `FnMut` and `FnOnce` callbacks |
| Data | Named, unit and tuple structs, selected union fields with the same type, fieldless and payload enums, explicit integer tags, selected derives and imports, type aliases, file-backed and inline modules and block-local declarations |
| Library | `Option`, `Result`, `?`, conversion traits, integer parsing, selected `String`, `Vec`, `HashMap` and `HashSet` operations, iterator chains, reference counting, files, paths, processes, threads, channels, scalar mutex guards, IP address parsing, TCP listeners and streams, and standard input |
| Ownership | Selected `Rc`, `Weak` and `RefCell` graphs, runtime borrow checks, disjoint mutable slices, bounded raw views and single-threaded scalar mutable statics |
| Formatting | Selected `Display` and `Debug` implementations, derived Debug, basic precision, width, alignment, positional and named arguments, print and assertion macros |
| Macros | A subset of `macro_rules!` with textual scope, token trees, multiple arms and selected repetitions, plus `stringify!`, `vec!` and selected built-ins |
| Async | Local async functions, blocks and closures, generic calls, selected inherent and trait methods, `block_on` calls, ready futures, self-waking `poll_fn` closures, selected concrete `Future` implementations and single-use awaits |

Standalone programs need a `fn main()`. External wakeups, general unsafe code, inline assembly, complete trait resolution and the full Rust standard library remain outside the supported subset. Selected calls to Unix libm and the C integer `abs` function use checked signatures and an explicit symbol list. Tetanus guards against `abs(i32::MIN)` before crossing into C. For programs with native imports, use `tetanus build` or `tetanus run`. Rebuilding the emitted code independently requires the appropriate Blood manifest permissions, as in the [libm fixture](tests/pass/libm.package.blood).

### Semantic limits

- Tetanus uses local checks and Blood's ownership checker. It lacks Rust's region solver, full type inference, drop analysis and complete macro hygiene. Some invalid Rust can be accepted. Tetanus checks selected lifetime declarations, ambiguous returned references and borrows of local strings before erasing lifetimes. Some references, slice values and captures become copies. Mutable aliases are limited to simple cases. Local closures are expanded at supported call sites. Generic functions are checked on specialization.
- Methods and traits cover selected signatures. HashMap entry updates, mutable lookups, reversed ranges, iterator callbacks and immutable `Deref` projections cover selected forms. Generic `Display` implementations and resuming stored iterator adapters can fail. Map and set hashing uses Blood's deterministic implementation. Rust's randomized hashing behavior is absent.
- Some iterator chains materialize values earlier than Rust. Erased errors can retain only their display text. Raw views need a known allocation. An integer address alone cannot authorize a dereference. Mutex guards must remain local. Formatting a mutex alongside a temporary lock can show its value where Rust shows a locked state. Key evaluation counts can vary between sorting implementations. A dropped unit-returning thread handle is joined at program shutdown, which can extend execution.
- The shared object store for `RefCell` graphs is single-threaded and retains slot metadata for expired weak references. Boxed callbacks use a finite set of generated capture variants. Captured values must use supported owned types and `move`. Mutable callbacks require a mutable binding or exclusive reference. TCP addresses must be numeric. Shared channel receivers must release their mutex before the job runs.
- Integer overflow, cast edge cases, unusual Unicode formatting, panics and error reporting may differ. Rust unwinding is absent. The `dbg!` label uses line and column numbers without the source path. Use explicit types for ambiguous literals, run rustc on important inputs, and compare behavior on representative data. A successful translation alone does not establish Rust validity.

## Implementation

[Lexer](src/lex.blood) → [declarations and effect analysis](src/compiler.blood) → [typed expressions](src/expressions.blood) and [blocks](src/blocks.blood) → [Blood validation and native build](src/main.blood).

The compiler expands supported macros, resolves modules, lifts supported local items and collects declarations before lowering function bodies. It specializes generic functions with a work queue and propagates I/O requirements through a reverse index of call sites. It gives shadowed bindings distinct names and emits explicit integer widths. Front-end errors include line and column numbers. In a multi-file project, diagnostics for a nested file can still name the crate root. Blood diagnostics refer to the translated program. The [Rust project](https://github.com/rust-lang/rust) is the compatibility reference.

[Wordmark](assets/tetanus.png) · [Transparent icon](assets/mark.png) · [Artwork notes and prompts](assets/README.md)
