# Standalone Rust UI cases

tetanus 0.9.0 and rustc 1.94.1 on `aarch64-apple-darwin`. This expands the [292-case sample](UPSTREAM.md) to every eligible standalone case in the same 15 topics. The original sample is a subset. All 292 compile outcomes and 16 shared runtime outcomes agree across the two runs.

The measured rustc outcome determines the valid and invalid denominators. 4 outcomes differ from the source labels under the standalone settings. The original compiletest flags, source annotations and rustc metadata checks serve different purposes. A matching rejection can have a different diagnostic.

| Topic | Valid accepted | Invalid rejected | False rejections | False acceptances |
| --- | ---: | ---: | ---: | ---: |
| array-slice-vec | 16/46 | 17/17 | 30 | 0 |
| async-await | 25/94 | 132/132 | 69 | 0 |
| borrowck | 15/73 | 261/261 | 58 | 0 |
| closures | 12/91 | 80/80 | 79 | 0 |
| for-loop-while | 28/51 | 14/14 | 23 | 0 |
| generics | 12/36 | 35/35 | 24 | 0 |
| impl-trait | 16/116 | 150/150 | 100 | 0 |
| lifetimes | 9/40 | 100/100 | 31 | 0 |
| match | 13/28 | 40/40 | 15 | 0 |
| moves | 4/15 | 33/33 | 11 | 0 |
| numbers-arithmetic | 17/27 | 2/2 | 10 | 0 |
| pattern | 10/60 | 133/133 | 50 | 0 |
| regions | 13/88 | 104/104 | 75 | 0 |
| traits | 66/210 | 189/189 | 144 | 0 |
| unsafe | 3/12 | 21/21 | 9 | 0 |
| **All topics** | 259/987 | 1311/1311 | 728 | 0 |

## Native execution

The 987 valid cases include 572 run-pass programs. The [reviewed execution list](upstream-runtime.csv) covers 192 of them. Both compilers build separate executables. Each match requires the same exit code, stdout and stderr.

- Nonempty entry points matched in 164/164 cases.
- Empty entry points matched in 28/28 cases. These check build, link and startup only.
- 380 run-pass cases failed translation and 0 accepted cases still need execution review.

See the [case list](upstream-standalone.csv) for all measured outcomes.

Compiler SHA-256 `491edf567aeee98c931569f6010168e94c9aa575de2adce889469a4fab0ef853`

Input digest `d83905c611c95014b1f6911e8b523b881299ddb6a4dbc983ee8a9a18c9b2bf6e`
