# Standalone Rust UI cases

tetanus 0.12.0 and rustc 1.94.1 on `aarch64-apple-darwin`. This expands the [292-case sample](UPSTREAM.md) to every eligible standalone case in the same 15 topics. The original sample is a subset. All 292 compile outcomes and 16 shared runtime outcomes agree across the two runs.

The measured rustc outcome determines the valid and invalid denominators. 4 outcomes differ from the source labels under the standalone settings. The original compiletest flags, source annotations and rustc metadata checks serve different purposes. A matching rejection can have a different diagnostic.

| Topic | Valid accepted | Invalid rejected | False rejections | False acceptances |
| --- | ---: | ---: | ---: | ---: |
| array-slice-vec | 21/46 | 17/17 | 25 | 0 |
| async-await | 47/94 | 132/132 | 47 | 0 |
| borrowck | 21/73 | 261/261 | 52 | 0 |
| closures | 27/91 | 80/80 | 64 | 0 |
| for-loop-while | 29/51 | 14/14 | 22 | 0 |
| generics | 14/36 | 35/35 | 22 | 0 |
| impl-trait | 29/116 | 150/150 | 87 | 0 |
| lifetimes | 16/40 | 100/100 | 24 | 0 |
| match | 15/28 | 40/40 | 13 | 0 |
| moves | 6/15 | 33/33 | 9 | 0 |
| numbers-arithmetic | 18/27 | 2/2 | 9 | 0 |
| pattern | 18/60 | 133/133 | 42 | 0 |
| regions | 31/88 | 104/104 | 57 | 0 |
| traits | 102/210 | 189/189 | 108 | 0 |
| unsafe | 9/12 | 21/21 | 3 | 0 |
| **All topics** | 403/987 | 1311/1311 | 584 | 0 |

## Native execution

The 987 valid cases include 572 run-pass programs. The [reviewed execution list](upstream-runtime.csv) covers 260 of them. Both compilers build separate executables. Each match requires the same exit code, stdout and stderr.

- Nonempty entry points matched in 219/219 cases.
- Empty entry points matched in 41/41 cases. These check build, link and startup only.
- 312 run-pass cases failed translation and 0 accepted cases still need execution review.

See the [case list](upstream-standalone.csv) for all measured outcomes.

Compiler SHA-256 `a606f4f096cc650c3070494fef19fb47f7731ab2ad114b8afe89f732a25b4615`

Input digest `d83905c611c95014b1f6911e8b523b881299ddb6a4dbc983ee8a9a18c9b2bf6e`
