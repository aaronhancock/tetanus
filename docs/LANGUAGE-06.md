# Rust language support and focused checks

These suites exercise selected Rust 2021 programs. A successful translation means Blood accepted the generated program. For standalone files, use `./tetanus --strict check file.rs` to also run rustc's type and borrow checks. The translator can still reject valid Rust, and its own checks can miss invalid programs.

## Run the comparisons

From the repository root, use Python 3, Make, rustc on PATH and the Blood version pinned in [package.blood](../package.blood). If Blood is installed outside PATH, set `BLOOD` to its absolute executable path.

```sh
export BLOOD_TOOLCHAIN=local BLOOD_CALLS=off
if [ -x .toolchain/bin/blood ]; then
    export BLOOD="$PWD/.toolchain/bin/blood"
fi
make tetanus
python3 tests/lifetime_cases.py
python3 tests/polling_cases.py
python3 tests/trait_cases.py
python3 tests/pointer_cases.py
python3 tests/units_cases.py
```

Each runtime case compares the Rust and translated executables' standard output and standard error. A matching rejection means both compilers rejected the input. The diagnostics can differ.

| Suite | Runtime comparisons | Matching rejections | Tetanus-only checks |
| --- | ---: | ---: | --- |
| [Lifetimes](../tests/lifetime_cases.py) | 9 | 23 | — |
| [Local polling](../tests/polling_cases.py) | 8 | — | 10 translation errors |
| [Traits](../tests/trait_cases.py) | 15 | 14 | — |
| [Pointers](../tests/pointer_cases.py) | 7 | 8 | 5 runtime guards |
| [Conversions and library operations](../tests/units_cases.py) | 9 | 10 | — |

## Borrowed results

A function's signature determines which inputs can lend a returned reference. In this example the return type names only the lifetime of `left`. The caller can clear `right` before printing the result and clear `left` after the last use.

```rust
fn first<'a, 'b>(left: &'a str, _right: &'b str) -> &'a str {
    left
}

fn main() {
    let mut left = String::from("keep");
    let mut right = String::from("discard");
    let result = first(&left, &right);
    right.clear();
    println!("{result}");
    left.clear();
}
```

Save this as `first.rs` and run `./tetanus run first.rs`. It prints `keep`. Change the second parameter to `_right: &'a str` and both compilers reject `right.clear()` because the result can now borrow either input.

[Lifetime analysis](../src/regions.blood) follows named input and output lifetimes, transitive outlives bounds such as `'a: 'b`, and selected `'static` requirements. It tracks shared string, scalar and slice borrows through local bindings, calls, branches and returns. Some references become copies in Blood. Analysis of outer impl lifetimes, references inside containers, mutable aliases and control flow remains incomplete.

The [Cargo build input tests](../tests/build_inputs.py) also exercise private macros, mutable statics and unsafe functions across a crate boundary. They rebuild emitted Blood in a separate project and check that a call to the unsafe function still requires an unsafe block.

## Local futures

[Async lowering](../src/async.blood) can repeatedly poll a local `poll_fn` closure or a concrete struct implementing `Future`. A supported `Pending` path first calls `cx.waker().wake_by_ref()` or `cx.waker().clone().wake()`. Multiple notifications during one poll request one more poll. The tests cover deferred execution, captures, sequential awaits, dropping an unpolled future and field updates through `Pin<&mut Self>`.

The Rust reference uses a small single-task executor supplied by the test harness under several `block_on` import paths. The comparison exercises polling order and results. It does not establish compatibility with those executor crates. Tetanus rejects external wakeups, escaping wakers, generic `Future` implementations and borrowed outputs from custom futures. Some rejected cases are valid Rust that would need a different executor.

## Trait selection

[Bound resolution](../src/trait_bounds.blood) matches the receiver and trait arguments against candidate implementations, then checks their bounds. Tests cover conditional blanket impls, generic wrappers, `where` clauses, supertraits with shared ancestors, and associated-type constraints such as `Source<Item = i32>`. A qualified name such as `<T as Source>::Item` selects a particular trait when multiple traits define `Item`.

The translator diagnoses selected missing bounds, cycles, overlapping implementations and ambiguous projections. It limits recursive searches and checks generic functions on specialization. Full Rust coherence and inference rules remain incomplete.

## Raw pointers

[Pointer operations](../src/pointer_ops.blood) use known storage and checked element ranges. Cases include reading, writing and replacing scalar values, moving a cursor with `add`, `sub` and `offset`, and computing `offset_from` within one allocation. The tests distinguish overlapping `copy` from `copy_nonoverlapping`. Integer addresses alone cannot authorize dereferencing.

The five guard cases exercise out-of-bounds access, invalid offsets and overlapping copies where overlap is forbidden. The suite runs only the bounded Blood translations of these cases. Running the equivalent Rust code would violate unsafe operation preconditions. Tests of `read_unaligned` and `write_unaligned` use typed elements. Arbitrary byte layouts, pointer provenance and aliasing remain outside this model.

## Conversions and library operations

The final suite checks lossless scalar conversions, selected `From` and `Into` bounds, grouped imports and aliases, integer and character ordering, `mem::swap`, enumerated Unicode characters and floating-point arithmetic. Ordinary runtime calls can use selected `const fn` declarations. Compile-time evaluation and enforcement of const restrictions remain incomplete.

The separate [registry suite](../tests/registry_cases.py) exercises callers of `strsim::osa_distance`, six byte-count helpers from `bytesize`, and `xterm-color` RGB construction and lightness calculations. Its scope is the named calls and inputs. The suite needs Cargo and cached dependencies, and it uses `--trusted`, which permits dependency code to execute. Run it only with trusted sources.

```sh
python3 tests/registry_cases.py strsim bytesize xterm-color
```
