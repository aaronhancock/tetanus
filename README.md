<p align="center">
  <img src="assets/tetanus.png" alt="Tetanus" width="740">
</p>

# Tetanus

Tetanus is an open-source Rust-to-Blood compiler written in [Blood](https://blood-lang.org/). Translate Rust programs into readable Blood source, build native executables, and explore how the two languages handle ownership, types, and errors.

**Version 0.3.0 supports a subset of Rust.** On Apple Silicon, Tetanus passes Blood validation for all 219 standalone programs accepted by rustc in the pinned Rust By Example corpus. Runtime checks cover 203 of those programs. The other 16 contain x86-64 assembly excluded on this target.

[Compatibility report](tests/COVERAGE.md) · [Language coverage](#language-coverage) · [Performance measurements](benchmarks/V03.md) · [MIT license](LICENSE)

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
| `./tetanus check file.rs` | Check without writing a destination file |
| `./tetanus build file.rs -o program` | Compile an optimized native executable with Blood |
| `./tetanus run file.rs` | Build a temporary development executable and run it |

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

Tetanus reads `cargo metadata --offline --format-version=1 --no-deps`, resolves supported local libraries and translates their Rust tokens with the application. Blood checks and builds the combined program. For a standalone Rust file, the CLI can also follow `mod` declarations and `#[path]` attributes without Cargo.

Use `-p` for a package and `--bin`, `--example`, `--lib` or `--test` for a target. Library targets support check and test. Run accepts arguments after `--`. Build defaults to a binary in the package's `target/tetanus` directory. The feature options include `--features a,b`, `--no-default-features` and `--all-features`. The test runner executes supported zero-argument tests sequentially, skips ignored tests, and stops on the first failure. It does not implement doctests or expected panics.

Only use trusted projects. Active registry or Git dependencies, procedural macros and build scripts are rejected. The driver handles a subset of Cargo's feature and target resolution. It does not reproduce all edition rules, crate boundaries, profiles or packaging semantics. The [Cargo comparison suite](tests/cargo.py) gives runnable examples of target selection, dependency aliases, feature forwarding and error cases.

### Repeated builds

For local development, set `TETANUS_STORE` to a private cache directory that you control. Blood can reuse previous validation and compilation artifacts. Tetanus always translates the current input and invokes Blood in a fresh source directory. Keep the cache on trusted storage. It may retain your code and grow across revisions. Leave the variable unset to discard the package store after each invocation.

```sh
mkdir -p .toolchain
export TETANUS_STORE="$PWD/.toolchain/dev-cache"
./tetanus check examples/readings.rs
./tetanus build examples/readings.rs -o .toolchain/readings
unset TETANUS_STORE
```

The default output path can replace an earlier Tetanus translation with its generated header intact. Use `-o` for a different destination. Explicit output paths may replace an existing file. Keep any hand-edited copy separately. Only run programs you trust.

The [workshop example](examples/workshop.rs) uses a borrowed struct, enum payloads, an array and pattern matching. Compare its [generated Blood](examples/workshop.blood) or run `./tetanus run examples/workshop.rs`.

The [readings example](examples/readings.rs) parses text with `Result`, propagates errors with `?`, implements `Display`, and sums the accepted values through an iterator. Compare the [generated Blood](examples/readings.blood). Running `./tetanus run examples/readings.rs` ends with `4 readings, sum = 42`.

## Build from source

Install the [official Blood toolchain](https://blood-lang.org/) at version 0.0.27 and run `make`. The Makefile uses `.toolchain/bin/blood` when present, then `blood` on PATH. Set `BLOOD` to an absolute executable path to override either choice. The [MIT license](LICENSE) covers this project. Third-party toolchains are installed separately.

```sh
make
make test      # Blood checks, lint, unit tests, and Python 3 compatibility tests
make compare   # compare against rustc and exercise offline Cargo workspaces
make book      # check the installed Rust By Example book, run reviewed examples, write report
make optimize  # compare v0.1 and v0.3 translation scaling and borrowing
make bench     # five workloads, formatting control and store reuse in benchmarks/v0.3-results
make verify-bench  # verify source, compiler and benchmark hashes after both runs
```

The book tests run reviewed programs that use local files, processes and threads in temporary directories. The system tests require a POSIX host with `wc` and `sleep`. The book tests use the rust-docs component from the reference rustc 1.94.1 toolchain. They pin the reviewed runtime examples by SHA-256. Use `python3 tests/book.py --output elsewhere.csv` for a compile-only probe of a different edition of the book.

The benchmarks require Python 3.9+, Rust and Blood. The macOS run includes system performance counters. See [measurement details](benchmarks/V03.md#reproduce) for other hosts.

## Language coverage

| Area | Implemented |
| --- | --- |
| Source | ASCII identifiers, nested comments, UTF-8, escapes, raw strings, byte and character literals, selected `cfg` and `cfg_attr` gates |
| Values | Signed and unsigned 8–64 bit integers, 64-bit `usize` and `isize`, floats, booleans, tuples, arrays, shared slices, strings and boxes |
| Expressions | Arithmetic, casts, short-circuit logic, bit operations, blocks, conditionals, match guards, ranges, or-patterns and selected destructuring |
| Control flow | Initialized bindings, shadowing, assignments, `return`, `while`, `while let`, `if let`, `let … else`, integer ranges, collection loops and loop values |
| Functions | Forward calls, recursion, inherent methods, selected generic functions and structs, associated types, selected static and dynamic trait calls, operator overloads and closures |
| Data | Named, unit and tuple structs, fieldless and payload enums, explicit integer tags, selected derives and imports, type aliases, file-backed and inline modules and block-local declarations |
| Library | `Option`, `Result`, `?`, conversion traits, integer parsing, selected `String`, `Vec`, `HashMap` and `HashSet` operations, iterator chains, reference counting, files, paths, processes, threads and channels |
| Formatting | Selected `Display` and `Debug` implementations, derived Debug, basic precision, width, alignment, positional and named arguments, print and assertion macros |
| Macros | A subset of `macro_rules!` with multiple arms, expression arguments and repetition, plus `stringify!`, `vec!` and selected built-ins |

Standalone programs need a `fn main()`. Async execution, general unsafe code, inline assembly, complete trait resolution and the full Rust standard library remain outside the supported subset. Selected calls to Unix libm use checked signatures and an explicit symbol list. For programs with native imports, use `tetanus build` or `tetanus run`. Rebuilding the emitted code independently requires the appropriate Blood manifest permissions, as in the [libm fixture](tests/pass/libm.package.blood).

### Semantic limits

- Tetanus uses local checks and Blood's ownership checker. It lacks Rust's region solver, full type inference, drop analysis and complete macro hygiene. Some invalid Rust can be accepted. Lifetimes on supported signatures are erased. Some references, slice values and captures become copies. Mutable aliases are limited to simple cases. Local closures are expanded at supported call sites. Generic functions are checked on specialization.
- Methods and traits cover selected signatures. Generic `Display` implementations, collection entry APIs and iterator combinations outside the tested subset can fail. Map and set hashing uses Blood's deterministic implementation. Rust's randomized hashing behavior is absent.
- Some iterator chains materialize values earlier than Rust. Erased errors can retain only their display text. Raw pointer operations are limited to bounded reads. A dropped unit-returning thread handle is joined at program shutdown, which can extend execution.
- Integer overflow, cast edge cases, unusual Unicode formatting, panics and error reporting may differ. Rust unwinding is absent. Use explicit types for ambiguous literals, run rustc on important inputs, and compare behavior on representative data. A successful translation alone does not establish Rust validity.

## Implementation

[Lexer](src/lex.blood) → [declarations and effect analysis](src/compiler.blood) → [typed expressions](src/expressions.blood) and [blocks](src/blocks.blood) → [Blood validation and native build](src/main.blood).

The compiler expands supported macros, resolves modules, lifts supported local items and collects declarations before lowering function bodies. It specializes generic functions with a work queue and propagates I/O requirements through a reverse index of call sites. It gives shadowed bindings distinct names and emits explicit integer widths. Front-end errors include line and column numbers. In a multi-file project, diagnostics for a nested file can still name the crate root. Blood diagnostics refer to the translated program. The [Rust project](https://github.com/rust-lang/rust) is the compatibility reference.

[Wordmark](assets/tetanus.png) · [Transparent icon](assets/mark.png) · [Artwork notes and prompts](assets/README.md)
