# Standalone Rust UI cases

tetanus 0.11.0 and rustc 1.94.1 on `aarch64-apple-darwin`. This expands the [292-case sample](UPSTREAM.md) to every eligible standalone case in the same 15 topics. The original sample is a subset. All 292 compile outcomes and 16 shared runtime outcomes agree across the two runs.

The measured rustc outcome determines the valid and invalid denominators. 4 outcomes differ from the source labels under the standalone settings. The original compiletest flags, source annotations and rustc metadata checks serve different purposes. A matching rejection can have a different diagnostic.

| Topic | Valid accepted | Invalid rejected | False rejections | False acceptances |
| --- | ---: | ---: | ---: | ---: |
| array-slice-vec | 16/46 | 17/17 | 30 | 0 |
| async-await | 38/94 | 132/132 | 56 | 0 |
| borrowck | 20/73 | 261/261 | 53 | 0 |
| closures | 26/91 | 80/80 | 65 | 0 |
| for-loop-while | 28/51 | 14/14 | 23 | 0 |
| generics | 12/36 | 35/35 | 24 | 0 |
| impl-trait | 29/116 | 150/150 | 87 | 0 |
| lifetimes | 15/40 | 100/100 | 25 | 0 |
| match | 13/28 | 40/40 | 15 | 0 |
| moves | 6/15 | 33/33 | 9 | 0 |
| numbers-arithmetic | 18/27 | 2/2 | 9 | 0 |
| pattern | 11/60 | 133/133 | 49 | 0 |
| regions | 26/88 | 104/104 | 62 | 0 |
| traits | 88/210 | 189/189 | 122 | 0 |
| unsafe | 9/12 | 21/21 | 3 | 0 |
| **All topics** | 355/987 | 1311/1311 | 632 | 0 |

## Native execution

The 987 valid cases include 572 run-pass programs. The [reviewed execution list](upstream-runtime.csv) covers 234 of them. Both compilers build separate executables. Each match requires the same exit code, stdout and stderr.

- Nonempty entry points matched in 198/198 cases.
- Empty entry points matched in 36/36 cases. These check build, link and startup only.
- 338 run-pass cases failed translation and 0 accepted cases still need execution review.

See the [case list](upstream-standalone.csv) for all measured outcomes.

Compiler SHA-256 `1b65dc83acafe42b2b7439a8036b63f6f525418eac153de53660efa0748badab`

Input digest `d83905c611c95014b1f6911e8b523b881299ddb6a4dbc983ee8a9a18c9b2bf6e`
