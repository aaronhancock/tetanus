# Standalone Rust UI cases

tetanus 0.15.0 and rustc 1.94.1 on `aarch64-apple-darwin`. This expands the [292-case sample](UPSTREAM.md) to every eligible standalone case in the same 15 topics. The original sample is a subset. All 292 compile outcomes and 16 shared runtime outcomes agree across the two runs.

The measured rustc outcome determines the valid and invalid denominators. 4 outcomes differ from the source labels under the standalone settings. The original compiletest flags, source annotations and rustc metadata checks serve different purposes. A matching rejection can have a different diagnostic.

| Topic | Valid accepted | Invalid rejected | False rejections | False acceptances |
| --- | ---: | ---: | ---: | ---: |
| array-slice-vec | 24/46 | 17/17 | 22 | 0 |
| async-await | 55/94 | 132/132 | 39 | 0 |
| borrowck | 23/73 | 261/261 | 50 | 0 |
| closures | 31/91 | 80/80 | 60 | 0 |
| for-loop-while | 32/51 | 14/14 | 19 | 0 |
| generics | 26/36 | 35/35 | 10 | 0 |
| impl-trait | 41/116 | 150/150 | 75 | 0 |
| lifetimes | 18/40 | 100/100 | 22 | 0 |
| match | 15/28 | 40/40 | 13 | 0 |
| moves | 13/15 | 33/33 | 2 | 0 |
| numbers-arithmetic | 19/27 | 2/2 | 8 | 0 |
| pattern | 19/60 | 133/133 | 41 | 0 |
| regions | 39/88 | 104/104 | 49 | 0 |
| traits | 127/210 | 189/189 | 83 | 0 |
| unsafe | 9/12 | 21/21 | 3 | 0 |
| **All topics** | 491/987 | 1311/1311 | 496 | 0 |

## Native execution

The 987 valid cases include 572 run-pass programs. The [reviewed execution list](upstream-runtime.csv) covers 317 of them. Both compilers build separate executables. Each match requires the same exit code, stdout and stderr.

- Nonempty entry points matched in 270/270 cases.
- Empty entry points matched in 47/47 cases. These check build, link and startup only.
- 255 run-pass cases failed translation and 0 accepted cases still need execution review.

See the [case list](upstream-standalone.csv) for all measured outcomes.

Compiler SHA-256 `c8493898ecb60be8c0e2787834b93452a46e0cd7d1d03e66c9f9a0915b9893c4`

Input digest `d83905c611c95014b1f6911e8b523b881299ddb6a4dbc983ee8a9a18c9b2bf6e`
