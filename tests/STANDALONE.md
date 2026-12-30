# Standalone Rust UI cases

tetanus 0.7.0 and rustc 1.94.1 on `aarch64-apple-darwin`. This expands the [292-case sample](UPSTREAM.md) to every eligible standalone case in the same 15 topics. The original sample is a subset. All 292 outcomes agree across the two runs.

The measured rustc outcome determines the valid and invalid denominators. 4 outcomes differ from the source labels under the standalone settings. The original compiletest flags, source annotations and rustc metadata checks serve different purposes. A matching rejection can have a different diagnostic.

| Topic | Valid accepted | Invalid rejected | False rejections | False acceptances |
| --- | ---: | ---: | ---: | ---: |
| array-slice-vec | 15/46 | 17/17 | 31 | 0 |
| async-await | 6/94 | 132/132 | 88 | 0 |
| borrowck | 13/73 | 249/261 | 60 | 12 |
| closures | 12/91 | 74/80 | 79 | 6 |
| for-loop-while | 28/51 | 14/14 | 23 | 0 |
| generics | 11/36 | 35/35 | 25 | 0 |
| impl-trait | 5/116 | 135/150 | 111 | 15 |
| lifetimes | 8/40 | 87/100 | 32 | 13 |
| match | 12/28 | 38/40 | 16 | 2 |
| moves | 4/15 | 32/33 | 11 | 1 |
| numbers-arithmetic | 17/27 | 2/2 | 10 | 0 |
| pattern | 10/60 | 133/133 | 50 | 0 |
| regions | 12/88 | 93/104 | 76 | 11 |
| traits | 38/210 | 170/189 | 172 | 19 |
| unsafe | 3/12 | 21/21 | 9 | 0 |
| **All topics** | 194/987 | 1232/1311 | 793 | 79 |

Only the original 16 reviewed programs were executed. 16 matched. See the [case list](upstream-standalone.csv) for all measured outcomes.

Compiler SHA-256 `b1579ab9a100f8569843da28b684888c112445089633d269de9e3b1a371db4e4`

Input digest `d83905c611c95014b1f6911e8b523b881299ddb6a4dbc983ee8a9a18c9b2bf6e`
