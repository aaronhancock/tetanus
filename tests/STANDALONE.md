# Standalone Rust UI cases

tetanus 0.10.0 and rustc 1.94.1 on `aarch64-apple-darwin`. This expands the [292-case sample](UPSTREAM.md) to every eligible standalone case in the same 15 topics. The original sample is a subset. All 292 compile outcomes and 16 shared runtime outcomes agree across the two runs.

The measured rustc outcome determines the valid and invalid denominators. 4 outcomes differ from the source labels under the standalone settings. The original compiletest flags, source annotations and rustc metadata checks serve different purposes. A matching rejection can have a different diagnostic.

| Topic | Valid accepted | Invalid rejected | False rejections | False acceptances |
| --- | ---: | ---: | ---: | ---: |
| array-slice-vec | 16/46 | 17/17 | 30 | 0 |
| async-await | 37/94 | 132/132 | 57 | 0 |
| borrowck | 16/73 | 261/261 | 57 | 0 |
| closures | 24/91 | 80/80 | 67 | 0 |
| for-loop-while | 28/51 | 14/14 | 23 | 0 |
| generics | 12/36 | 35/35 | 24 | 0 |
| impl-trait | 21/116 | 150/150 | 95 | 0 |
| lifetimes | 11/40 | 100/100 | 29 | 0 |
| match | 13/28 | 40/40 | 15 | 0 |
| moves | 5/15 | 33/33 | 10 | 0 |
| numbers-arithmetic | 17/27 | 2/2 | 10 | 0 |
| pattern | 11/60 | 133/133 | 49 | 0 |
| regions | 23/88 | 104/104 | 65 | 0 |
| traits | 71/210 | 189/189 | 139 | 0 |
| unsafe | 4/12 | 21/21 | 8 | 0 |
| **All topics** | 309/987 | 1311/1311 | 678 | 0 |

## Native execution

The 987 valid cases include 572 run-pass programs. The [reviewed execution list](upstream-runtime.csv) covers 212 of them. Both compilers build separate executables. Each match requires the same exit code, stdout and stderr.

- Nonempty entry points matched in 182/182 cases.
- Empty entry points matched in 30/30 cases. These check build, link and startup only.
- 360 run-pass cases failed translation and 0 accepted cases still need execution review.

See the [case list](upstream-standalone.csv) for all measured outcomes.

Compiler SHA-256 `2faa12f6de089b9d0330d3c603fce0acaee1a639e28a2f0f76d2d0ed2704da1b`

Input digest `d83905c611c95014b1f6911e8b523b881299ddb6a4dbc983ee8a9a18c9b2bf6e`
