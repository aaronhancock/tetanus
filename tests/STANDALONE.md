# Standalone Rust UI cases

tetanus 0.8.0 and rustc 1.94.1 on `aarch64-apple-darwin`. This expands the [292-case sample](UPSTREAM.md) to every eligible standalone case in the same 15 topics. The original sample is a subset. All 292 outcomes agree across the two runs.

The measured rustc outcome determines the valid and invalid denominators. 4 outcomes differ from the source labels under the standalone settings. The original compiletest flags, source annotations and rustc metadata checks serve different purposes. A matching rejection can have a different diagnostic.

| Topic | Valid accepted | Invalid rejected | False rejections | False acceptances |
| --- | ---: | ---: | ---: | ---: |
| array-slice-vec | 15/46 | 17/17 | 31 | 0 |
| async-await | 23/94 | 132/132 | 71 | 0 |
| borrowck | 14/73 | 258/261 | 59 | 3 |
| closures | 12/91 | 79/80 | 79 | 1 |
| for-loop-while | 28/51 | 14/14 | 23 | 0 |
| generics | 12/36 | 35/35 | 24 | 0 |
| impl-trait | 10/116 | 141/150 | 106 | 9 |
| lifetimes | 9/40 | 96/100 | 31 | 4 |
| match | 13/28 | 40/40 | 15 | 0 |
| moves | 4/15 | 33/33 | 11 | 0 |
| numbers-arithmetic | 17/27 | 2/2 | 10 | 0 |
| pattern | 10/60 | 133/133 | 50 | 0 |
| regions | 13/88 | 100/104 | 75 | 4 |
| traits | 53/210 | 183/189 | 157 | 6 |
| unsafe | 3/12 | 21/21 | 9 | 0 |
| **All topics** | 236/987 | 1284/1311 | 751 | 27 |

Only the original 16 reviewed programs were executed. 16 matched. See the [case list](upstream-standalone.csv) for all measured outcomes.

Compiler SHA-256 `e7dcae8a0685c3738bc7f78a972d7522c2aee7ab3000b1ca8f66b7c32e0dff99`

Input digest `d83905c611c95014b1f6911e8b523b881299ddb6a4dbc983ee8a9a18c9b2bf6e`
