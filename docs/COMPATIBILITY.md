# How Tetanus measures Rust compatibility

**Tetanus 0.13 supports a subset of stable Rust.** The first reference is rustc 1.94.1, revision `e408947bfd200af42db322daf0fadfe7e26d3bd1`, on `aarch64-apple-darwin`. A result on this host covers only the tested edition, flags, features and target. Rust 2021 is the default for the standalone probes. Other targets and editions need separate measurements.

## What counts as a pass

1. **Compilation.** Compare the same input with rustc and the standalone translator. A valid case must produce Blood that validates. An invalid case must be rejected. Report the two denominators separately. A timeout, compiler crash or missing tool fails the measurement. Agreement on rejection alone leaves the diagnostic and underlying reason unverified. Targeted negative tests additionally check the expected cause.
2. **Behavior.** Build both outputs independently. For reviewed, defined-behavior programs, compare exit status, stdout, stderr and applicable side effects under equivalent profiles. Specify any normalization for unordered output, permitted scheduling differences and panic diagnostics. Keep blocked cases and untested executions visible. Never infer runtime success from validation.
3. **Cargo and libraries.** Compare builds, feature resolution, target selection, tests and runtime outcomes under the same lockfile. Track direct source translation, trusted macro expansion and API-specific lowering separately. A Rust precheck, an external macro expansion or a matching application does not prove independent compilation of its dependencies. Track any required native libraries as well.
4. **Completion.** Require 100% on applicable valid, invalid and behavior cases, no known in-scope disagreements and no unmeasured in-scope areas. Publish and justify exclusions. Preserve every previous regression suite. A passing sample is evidence only for that sample. Passing all the current checks would still leave work on the full upstream language, Cargo, library and ecosystem suites.

## Coverage at 0.13

| Corpus | Compile or integration result | Execution and limits |
| --- | --- | --- |
| [Rust By Example](../tests/COVERAGE.md) | 219/219 valid, 26/26 rejected | 203/219 exercised. The remaining 16 gate out x86-64 assembly here. |
| [Rust Book](../tests/LANGUAGE.md) | 360/360 valid, 122/122 rejected | 17/17 reviewed comparisons. The other 343 valid listings lack a runtime comparison in this suite. |
| [Expanded Rust UI](../tests/STANDALONE.md) | 443/987 valid, 1,311/1,311 rejected | 294/572 valid run-pass programs matched. Of these, 250 ran nonempty entry points and 44 tested build, link and startup. The other 278 remain blocked. |
| [Rust UI sample](../tests/UPSTREAM.md) | 87/150 valid, 142/142 rejected | The small run matches all 16 reviewed cases out of 96 valid run-pass inputs. The expanded run includes the same inputs. |
| [Cargo regressions](../tests/cargo.py) | 82/82 project cases | Selected offline fixtures. The upstream Cargo suite is inventoried separately. |
| [Registry callers](../tests/registry_cases.py) | 10/10 callers, including 4 using specific API implementations | Each emitted application also builds and runs in a fresh Blood package. Five extra callers each use three different inputs. |
| Standard library | Targeted operations exercised by the suites above | The upstream library test directories remain unexecuted. Stable public API coverage is unknown. |
| Wider ecosystem | Ten pinned dependencies | Whole-crate builds, the crates.io population and arbitrary build scripts remain unmeasured. |

The large probe includes the small sample. It covers 2,298 of 19,763 files. Within the 3,990 files in the topic frame, 1,692 are filtered out. The other 15,773 files fall outside the selected topics. The [selection rules](../tests/UPSTREAM.md) account for exclusions. There is no aggregate Rust compatibility percentage. Book examples, compiler diagnostics and Cargo applications measure different things.

## Language changes in 0.13

On the same 2,298 inputs, Tetanus accepts 40 more valid programs, including 13 trait cases and 12 generic cases. All 1,311 invalid programs still fail to compile. All 260 previous runtime matches were preserved. Of the 34 additional matches, 31 ran nonempty entry points.

- The [pinned `itoa` callers](../tests/registry_cases.py) now translate the crate's reachable Rust source. The previous API implementation was removed. The tests cover signed and unsigned integer formatting, including the minimum signed and maximum unsigned 128-bit values.
- [Integer operations](../tests/units_cases.py) include checked arithmetic, shifts, conversions and formatting for `u128` and `i128`. The generated Blood uses two 64-bit words. Wider integer library coverage and native ABI compatibility remain unverified.
- [Memory checks](../tests/pointer_cases.py) cover mutable slice conversion into fixed array references, selected pointer casts and UTF-8 reads from initialized storage. Generated code checks bounds and initialization. This covers a subset of unsafe operations.
- [Trait resolution](../tests/resolution_cases.py) covers additional supertrait conversions, generic defaults and nested associated types. [Borrow checks](../tests/borrow_cases.py) cover more cases of initialization after declaration. [Macro tests](../tests/cfg_cases.py) cover generated modules and debug assertions in Cargo builds.

## Language changes in 0.12

Tetanus accepts 48 additional valid programs on the same 2,298 inputs, including 14 trait cases and nine async cases. It rejects all 1,311 invalid programs. All 234 previous runtime matches were preserved. Of 26 new matches, 21 ran nonempty entry points.

- [Trait objects](../tests/resolution_cases.py) support more generic and boxed receivers. Specialization retains more lifetime bounds and rejects escapes through boxed objects. [Trait implementations](../tests/trait_cases.py) can refer to inherited associated types. General trait resolution and lifetime inference remain incomplete.
- [Arrays and patterns](../tests/array_cases.py) support selected function `const N: usize` parameters, inferred widths, shared slice patterns with guards and tuple rest patterns. General const evaluation and mutable slice patterns remain open.
- [Async functions](../tests/async_cases.py) can take a single statically known future or call a factory returning a direct async block. Arbitrary suspension and scheduling remain open.
- [Unsafe operations](../tests/pointer_cases.py) support selected scalar `MaybeUninit` writes and reads. Reading uninitialized nonempty storage remains unsupported. Constant records and [iterators](../tests/iterator_cases.py) cover additional library code, including bounded `repeat` and selected `next_back` calls.

## Language changes in 0.11

On the same 2,298 standalone inputs, Tetanus accepts 46 more valid programs. Traits account for 17 of those gains, `impl Trait` for eight and unsafe code for five. All 1,311 invalid programs still fail compilation. All 212 previous runtime matches were preserved and another 22 matched.

- [Traits](../tests/resolution_cases.py) support more inherited methods on trait objects, generic bounds and associated type equalities. [Opaque types](../tests/opaque_cases.py) support selected combinations of bounds. General trait resolution remains incomplete.
- [Borrow checks](../tests/regions_cases.py) track more loans through record fields, shared slices and returned references. These checks still cover a subset of lifetime relationships.
- [Unsafe code](../tests/pointer_cases.py) includes calls inside unsafe functions, raw addresses without loads and selected zero-sized initializations. Union access supports fields with the same type as the first field. Reinterpreting different field types remains unsupported.
- [Macro matching and imports](../tests/cfg_cases.py) cover more literal tokens, typed captures, nested groups and selected `alloc` paths. Concrete records can declare [associated constants](../tests/array_cases.py) for expressions and array sizes.

## Language changes in 0.10

Tetanus accepts 50 more valid programs on the same 2,298 inputs. The biggest gains are in async code (12), closures (12) and lifetime regions (10). All 1,311 invalid cases still fail compilation. All 192 previous runtime matches were preserved and another 20 matched.

- [Closures](../tests/boxed_cases.py) can move between local bindings. Copying a move closure with copyable state gives each copy its own state. Generic wrappers infer more callback types. Capturing a moved closure inside another closure remains unsupported.
- [Async functions](../tests/async_cases.py) support more stored futures, mutable receivers, local async closures with block bodies and selected recursive calls through `Box::pin`. General suspension, cancellation and escaping futures remain open.
- [Trait resolution](../tests/resolution_cases.py) checks selected higher-ranked bounds such as `for<'a> Fn(&'a T)`, associated type obligations and relationships between lifetimes. General variance and lifetime inference remain incomplete.
- [Macro expansion](../tests/cfg_cases.py) respects textual scope and supports more token trees, repetitions and `#[macro_use]` modules. Conditional compilation now skips disabled implementations containing array lengths. Nested matchers and general macro hygiene remain open.

## Language changes in 0.9

On the same 2,298 inputs, Tetanus accepts 23 more valid programs and rejects all 27 invalid programs that passed in 0.8. No previous compile agreement or runtime match was lost. The edition setting now follows each source file's directive in the upstream comparison.

- [Edition selection](../tests/edition_cases.py) applies to standalone inputs, strict rustc checks and individual Cargo targets. It covers selected keyword and temporary lifetime rules. Full edition semantics remain open.
- [Loan checks](../tests/loans_cases.py) catch additional moves in loops, conflicting captures and lifetime errors. General control flow and nested projections remain incomplete.
- [Trait resolution](../tests/resolution_cases.py) checks more operator bounds, default methods and relaxed size bounds. [Opaque types](../tests/opaque_cases.py) retain distinct identities for selected return types. Complex hidden types and higher-ranked lifetime reasoning remain incomplete.
- [Constant array lengths](../tests/array_cases.py) accept checked arithmetic, casts and named constants up to 65,536 elements. Layout queries cover selected arrays, pointers, slices and `MaybeUninit`. General constant evaluation and arbitrary unsafe operations remain unsupported.

## Language changes in 0.8

On the same 2,298 inputs, 0.8 fixes 94 disagreements with rustc. It accepts 42 additional valid programs and rejects 52 additional invalid ones. Every compile agreement and reviewed runtime match from 0.7 is preserved. The largest gains in valid programs are in async code (6 to 23 of 94) and traits (38 to 53 of 210).

The additional checks run in Tetanus without the optional rustc precheck. The links below lead to paired Rust and Tetanus tests.

- [Async calls](../tests/async_cases.py) can use type parameters, explicit type arguments, shared reference arguments and simple named receivers. Captures and arguments are evaluated when the future is created. Awaiting the future runs its body. A discarded future still needs valid argument types. Mutable receiver calls require immediate execution. Trait defaults support empty bodies and literal results. Dispatch with conflicting synchronous and asynchronous method names is unsupported.
- [Lifetimes](../tests/regions_cases.py) cover more relationships between parameters, record fields, enum payloads and returned borrows. Checks include selected uncalled generic bodies, branches and borrowed errors. A borrowed local captured by a callback can also conflict with a static lifetime requirement.
- [Traits](../tests/bounds_cases.py) cover more declaration bounds, generic methods, associated names and object safety. Tetanus checks selected calls when it can identify the receiver and a single applicable method. Higher-ranked bounds, ambiguous calls and general opaque type inference remain open.
- [Borrowing and moves](../tests/borrow_cases.py) now cover more closure loans, loop transfers, indexed collection elements, borrowed slice patterns and partially moved parameters. Generic checks operate on selected expression shapes. Nested projections, shadowing and arbitrary control flow still need a full analysis.
- [Pattern checks](../tests/upstream_cases.py) distinguish a constant from a new variable binding, including when the constant appears after the match. The compiler also checks more derived Clone bounds and preserves the special case of an empty PhantomData marker.

With the [pinned archive](../tests/UPSTREAM.md#reproduce) in place, run `make progress` before updating the published measurements. It checks each case against the current CSV and fails if a previous compile agreement or runtime match is lost. `make upstream` remains the stricter target for agreement on the whole selected set.

### Priorities

Of the 544 false rejections, 181 involve traits or `impl Trait`. Nine of 12 valid unsafe examples pass. Prioritize those gaps and the four source-only dependency failures below. Preserve the [per-case comparisons](../tests/upstream-standalone.csv) while adding coverage beyond the current 15 topics.

### Untested upstream suites

The [source inventory](../tests/inventory.csv) pins file counts and digests. None of the following upstream suites has been run through Tetanus yet. A file count includes fixtures and helpers. It is distinct from the number of runnable tests.

| Area | Files checked / Rust source files in these directories |
| --- | ---: |
| Rust UI tests requiring full dependencies | 0/73 |
| Rust run-make and run-make-cargo | 0/1,206 |
| Core, alloc and std test directories | 0/220 |
| Cargo `tests/testsuite` | 0/951 |

The Cargo directory contains 4,112 lines beginning with a `#[cargo_test]` attribute or its parameterized form. That is a source count only. Platform filters, external tools and required features still need a test-by-test inventory. Library unit tests embedded in implementation files, doctests, rustdoc behavior and custom targets are also unmeasured.

To reproduce the file counts with the [Rust archive](../tests/UPSTREAM.md#reproduce) already in place, fetch the matching Cargo 1.94.1 revision and run the inventory offline.

```sh
curl --fail --location --proto '=https' --proto-redir '=https' \
  -o .toolchain/upstream07/cargo.tar.gz \
  https://codeload.github.com/rust-lang/cargo/tar.gz/29ea6fb6a5db279426f4cc4e17aa385f05a0cfbc
python3 tests/inventory.py
```

## Registry results

The trusted path uses Cargo for resolution and validation. The executable in each of these tests is generated from Blood. None links its Rust dependency as a native implementation. The standalone rebuild gets only the Blood package manifest and emitted source. Two callers require `cargo-expand`. Four others use the [registry integration](../src/library.blood) and [typed operations](../src/library_calls.blood) below.

| Dependency | Tested Blood behavior | Limit or first source-only obstacle |
| --- | --- | --- |
| itoa 1.0.19 | Buffer formatting with signed and unsigned integers | Both callers pass from Rust source, including a separate build of the emitted Blood. The full upstream test suite remains unmeasured. |
| memchr 2.8.4 | Forward, reverse and substring byte searches, missing and empty matches | Scalar search. Direct translation stops at the `core::arch` import for AArch64 NEON vector operations. |
| smallvec 1.16.7 | Typed creation, append, indexing, reversal, pop and conversion | Uses a Blood vector with reserved capacity. Inline storage layout is unsupported. Direct translation stops at the mutable slice returned by `as_mut_slice`. |
| serde_json 1.0.157 | Decode typed integers, booleans and integer vectors, encode a vector, reject malformed input | Uses Blood JSON and its error type. Custom Serde implementations and exact error details are unverified. The source path stops at the `VARIANTS` capture in a `serde_core` macro. |
| tokio 1.55.0 with `sync` | Send, try to receive, close, handle a failed send and drop endpoints | A bounded Blood channel implements the tested one-shot operations. Async scheduling and the Tokio executor are outside this support. Source expansion stops at `generate_addr_of_methods!` in Tokio’s broadcast channel. |

Eligibility for API lowering requires `--trusted --reachable`, the crates.io identity, a pinned version, the local Cargo registry source directory, and matching fingerprints for the manifest, build script if present and every file under `src`. The emitter labels these operations. Local modules and imports take precedence over dependency aliases. [Guard tests](../tests/registry_guards.py) cover changed vendor sources, patches, local names, Cargo rejection and opt-out behavior. Configuration queries for target CPU features and supported atomic widths can invoke `rustc --print cfg`. Projecting items from a dependency using `#![no_std]` does not establish bare-metal support.

```sh
make compare
make book
make language
make registry
python3 tests/registry_cases.py --source-only
make upstream
```

The last two commands intentionally fail while their measured gaps remain. The source-only run still expands the two macro callers and passes six of ten. See [upstream setup](../tests/UPSTREAM.md) for the pinned archive. Inspect the [per-case results](../tests/upstream-results.json) for current disagreements.

## Performance criteria

These are project targets for the five pinned checked-release workloads. They are independent of correctness. Compare medians from interleaved trials on the same host, with identical Rust inputs, verified outputs and no project cache hits. A geometric mean weights each workload equally. A ratio of 1 means equal measurements.

| Metric | Geometric mean limit | Per-workload limit |
| --- | ---: | ---: |
| Fresh compile wall time relative to 0.6 | 0.90× | — |
| Fresh compile wall time relative to rustc | 2.50× | 3.00× |
| Compile peak RSS relative to 0.6 | — | 1.10× |
| Native wall time relative to Rust | 1.00× | 1.10× |
| Native CPU time relative to Rust | 1.00× | — |
| Native peak RSS relative to Rust | — | 1.10× |
| Unstripped executable size relative to Rust | — | 1.00× |

Version 0.13 passed 7 of 7 targets on the reference host. Fresh compilation took 0.8671× the time of 0.6 and 2.2811× the time of rustc. The slowest individual comparison with rustc was 2.6568×. This run did not compare 0.13 directly with 0.12.

[Measured targets and variation](../benchmarks/v0.13-results/targets.md) and [experiment details](../benchmarks/V13.md) separate empty tool caches, fresh projects, unchanged builds and edits. `make goals` verifies the performance data and fails on a missed threshold. The comparison requires the measured 0.6 driver and its installation store. The performance check cannot certify language compatibility.
