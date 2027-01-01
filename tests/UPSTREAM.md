# Upstream Rust UI comparison

This [probe](upstream.py) exercises programs from the Rust compiler test suite outside the two book corpora. It uses the installed stable rustc as its reference and checks Tetanus independently. It does not invoke Tetanus's `--strict` precheck. It measures standalone source compatibility on one host. It cannot establish full Rust compatibility.

## Reproduce

Use rustc 1.94.1, Blood 0.0.27, Python 3.9 or later, and a built Tetanus. Download the [exact Rust source revision](https://github.com/rust-lang/rust/tree/e408947bfd200af42db322daf0fadfe7e26d3bd1/tests/ui) once. Run from the repository root.

```sh
make tetanus
mkdir -p .toolchain/upstream07
curl --fail --location --proto '=https' --proto-redir '=https' \
  -o .toolchain/upstream07/rust.tar.gz \
  https://codeload.github.com/rust-lang/rust/tar.gz/e408947bfd200af42db322daf0fadfe7e26d3bd1
python3 tests/upstream.py --output .toolchain/upstream07/results.json
```

The probe runs offline. Use `--archive PATH` for another local copy. The output path must be new. Omit `--output` for console totals only. Use `--require-complete` to return a failure status on any disagreement or missing runtime match. A changed input corpus, compiler crash, timeout, missing tool or unrecognized diagnostic always fails the measurement. The JSON records the target triple, tool versions, compiler digest, exclusion counts and per-case results. The IDs are relative to Rust's `tests/ui/`.

The [comparison snapshot](upstream-results.json) pairs the 0.6 baseline and the current candidate by test path, edition and upstream label. Each row lists compile and runtime outcomes for each build. The snapshot includes both binary digests and the hash of the selected Rust inputs. To refresh the candidate on the same host target after the probe succeeds, run `python3 -B tests/upstream_snapshot.py .toolchain/upstream07/results.json`. The script retains the baseline and refuses reports with a changed sample or measurement errors. Use `--baseline PATH` only to initialize a new comparison from an earlier raw report.

Run `python3 tests/upstream_cases.py` for independent, local regression cases without the archive. They exercise nested destructor order, legal and illegal moves, async type paths, generic parameter order, borrowed record fields, immediately invoked closures and vector method arguments. These checks are separate from the 292 upstream tests.

## Expanded comparison

The [full filtered corpus](STANDALONE.md) checks every one of the 2,298 standalone candidates across the 15 topics. It verifies that the overlapping results agree with the smaller run. The smaller run keeps its 16 reviewed programs. The expanded run uses the [reviewed list](upstream-runtime.csv) of 560 programs, including those 16. The list has grown by 217 programs since the 0.22 release. The runner verifies the list digest and each source hash before execution. It invokes every reviewed executable without arguments, including `lifetimes/rvalue-cleanup-shortcircuit.rs`, whose deliberate null dereference requires an argument. It reports all valid run-pass programs as the denominator. To refresh the larger report after the small snapshot, use these commands.

```sh
python3 tests/upstream.py --all-standalone --no-regressions --output .toolchain/upstream07/standalone.json
python3 tests/upstream_snapshot.py --all-standalone .toolchain/upstream07/standalone.json
```

Use `make progress` to test a candidate against the checked-in CSV **before** refreshing it. A newly accepted valid program cannot offset losing an earlier compile agreement or runtime match. The check requires identical paths, editions, upstream labels and reference outcomes. It allows known disagreements to remain.

`make upstream` runs the larger probe with `--require-complete`. A compiler crash or missing tool fails even in reporting mode.

## Selection and denominators

- The pinned archive contains 19,763 regular Rust files under `tests/ui/`. The 15 topic directories below contain 3,990 of them, including their subdirectories. The other 15,773 are outside this comparison.
- Apply the [source filters](upstream.py) in order. Each excluded file has one reason. The filters remove 141 auxiliary files or sources lacking an apparent main function, 786 with special attributes, 723 with other compiletest directives, 27 with external or special syntax, 9 over 4,096 characters and 6 without a recognized outcome label.
- Of the remaining 2,298, 983 have a pass directive and 1,315 have an error annotation. Within each topic and label, take the first ten paths by ascending SHA-256 of the UTF-8 path. Only two arithmetic negatives qualify. That selects 150 labelled positives and 142 labelled negatives. The remaining 833 positives and 1,173 negatives are unsampled. No selection step uses Tetanus results. This balanced sample is not weighted to estimate a Rust ecosystem success rate.
- The probe verifies both the topic frame and the selected sample before compiling. It hashes the concatenation of each sorted UTF-8 path, a zero byte and the binary SHA-256 of the unchanged file contents. It never extracts archive paths.
- Compare `rustc --emit=metadata` against `tetanus check` in fresh directories. Starting with Tetanus 0.9, both commands use the source edition where given and Rust 2021 otherwise. Earlier Tetanus builds used 2021 even for explicitly marked inputs. Rustc's measured result determines validity. The JSON flags any discrepancy with the upstream label. A matching rejection requires both compilers to reject and does not require the same diagnostic or reason. This probe does not reproduce Rust's full compiletest environment.
- Execute only reviewed, pinned run-pass cases. Build them independently with optimized rustc and overflow checks, and with `tetanus build`. Compare exit status, standard output and standard error. The completion check requires a runtime match for every valid run-pass input, including those awaiting review. Success on metadata alone cannot earn runtime credit.

## Tetanus 0.22 sample results

On the [same 292 inputs](https://github.com/aaronhancock/tetanus/blob/345d3a5bebd2d1626f040f642bc9de1ec096c0ae/tests/upstream-results.json), Tetanus 0.22 accepted 98 of 150 valid programs, up from 41 in 0.6. Version 0.21 accepted 97. It rejects all 142 invalid programs. The small run verifies 16 of 96 valid run-pass programs. All 16 match. The [0.22 expanded report](https://github.com/aaronhancock/tetanus/blob/345d3a5bebd2d1626f040f642bc9de1ec096c0ae/tests/STANDALONE.md) includes additional runtime checks on these same inputs.

| Topic | Valid accepted | Invalid rejected |
| --- | ---: | ---: |
| array-slice-vec | 3/10 | 10/10 |
| async-await | 7/10 | 10/10 |
| borrowck | 5/10 | 10/10 |
| closures | 5/10 | 10/10 |
| for-loop-while | 8/10 | 10/10 |
| generics | 10/10 | 10/10 |
| impl-trait | 5/10 | 10/10 |
| lifetimes | 3/10 | 10/10 |
| match | 7/10 | 10/10 |
| moves | 9/10 | 10/10 |
| numbers-arithmetic | 8/10 | 2/2 |
| pattern | 3/10 | 10/10 |
| regions | 7/10 | 10/10 |
| traits | 8/10 | 10/10 |
| unsafe | 10/10 | 10/10 |
| **Total** | **98/150** | **142/142** |

## Tetanus 0.6 baseline

Measured on `aarch64-apple-darwin` with Rust 1.94.1 and Blood 0.0.27. The [0.6 compiler digest](../benchmarks/v0.6-results/samples.json) was `e029741604a0f43e635171b23aa2c96ba1495cc42683db420d15e07f9e1b8d61`. All 292 reference outcomes agreed with their labels.

| Topic | Valid accepted | Invalid rejected |
| --- | ---: | ---: |
| array-slice-vec | 2/10 | 10/10 |
| async-await | 2/10 | 9/10 |
| borrowck | 1/10 | 10/10 |
| closures | 2/10 | 10/10 |
| for-loop-while | 6/10 | 10/10 |
| generics | 4/10 | 9/10 |
| impl-trait | 0/10 | 10/10 |
| lifetimes | 1/10 | 9/10 |
| match | 6/10 | 10/10 |
| moves | 1/10 | 8/10 |
| numbers-arithmetic | 8/10 | 2/2 |
| pattern | 3/10 | 10/10 |
| regions | 1/10 | 9/10 |
| traits | 2/10 | 10/10 |
| unsafe | 2/10 | 10/10 |
| **Total** | **41/150** | **136/142** |

The baseline rejected 109 valid programs and accepted 6 invalid ones. Of the 16 runtime cases, 10 matched, 5 were blocked and 1 produced different output. In `array-slice-vec/nested-vec-2.rs` the 0.6 translation omitted destructor output for values in a nested vector.
