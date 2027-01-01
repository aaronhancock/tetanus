# Standalone Rust UI cases

tetanus 0.22.0 and rustc 1.94.1 on `aarch64-apple-darwin`. This expands the [292-case sample](UPSTREAM.md) to every eligible standalone case in the same 15 topics. The original sample is a subset. All 292 compile outcomes and 16 shared runtime outcomes agree across the two runs.

The measured rustc outcome determines the valid and invalid denominators. 4 outcomes differ from the source labels under the standalone settings. The original compiletest flags, source annotations and rustc metadata checks serve different purposes. A matching rejection can have a different diagnostic.

| Topic | Valid accepted | Invalid rejected | False rejections | False acceptances |
| --- | ---: | ---: | ---: | ---: |
| array-slice-vec | 46/46 | 17/17 | 0 | 0 |
| async-await | 87/94 | 132/132 | 7 | 0 |
| borrowck | 67/73 | 261/261 | 6 | 0 |
| closures | 83/91 | 80/80 | 8 | 0 |
| for-loop-while | 51/51 | 14/14 | 0 | 0 |
| generics | 35/36 | 35/35 | 1 | 0 |
| impl-trait | 100/116 | 150/150 | 16 | 0 |
| lifetimes | 34/40 | 100/100 | 6 | 0 |
| match | 27/28 | 40/40 | 1 | 0 |
| moves | 15/15 | 33/33 | 0 | 0 |
| numbers-arithmetic | 27/27 | 2/2 | 0 | 0 |
| pattern | 59/60 | 133/133 | 1 | 0 |
| regions | 84/88 | 104/104 | 4 | 0 |
| traits | 199/210 | 189/189 | 11 | 0 |
| unsafe | 12/12 | 21/21 | 0 | 0 |
| **All topics** | 926/987 | 1311/1311 | 61 | 0 |

## Native execution

The 987 valid cases include 572 run-pass programs. The [reviewed execution list](upstream-runtime.csv) covers 560 of them. Both compilers build separate executables. Each match requires the same exit code, stdout and stderr.

- Nonempty entry points matched in 497/497 cases.
- Empty entry points matched in 63/63 cases. These check build, link and startup only.
- 12 run-pass cases failed translation and 0 accepted cases still need execution review.

See the [case list](upstream-standalone.csv) for all measured outcomes.

Compiler SHA-256 `44106fefbb9b372a0741bf3f73c1a8c27454c302ed8bd687d6fc48db5cffef8a`

Input digest `d83905c611c95014b1f6911e8b523b881299ddb6a4dbc983ee8a9a18c9b2bf6e`
