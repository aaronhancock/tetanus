# How Tetanus measures Rust compatibility

**Tetanus 0.22 supports a subset of stable Rust.** The first reference is rustc 1.94.1, revision `e408947bfd200af42db322daf0fadfe7e26d3bd1`, on `aarch64-apple-darwin`. A result on this host covers only the tested edition, flags, features and target. Rust 2021 is the default for the standalone probes. Other targets and editions need separate measurements.

[Capability matrix](#rust-capability-matrix) · [Results by compiler topic](#compiler-cases-by-topic) · [Registry packages](#registry-results) · [Untested suites](#untested-upstream-suites)

## What counts as a pass

Use the documentation installed with the pinned Rust release as the coverage contract. Track language rules and their interactions, the public APIs in `core`, `alloc` and `std`, and the applicable Cargo behavior. Each documented feature needs a Blood implementation and a comparison that exercises its requirements, including type errors, ownership, side effects and target-specific limits. The official references are the [Rust Reference](https://doc.rust-lang.org/reference/), [standard library documentation](https://doc.rust-lang.org/std/), and [Cargo Reference](https://doc.rust-lang.org/cargo/reference/index.html).

1. **Compilation.** Compare the same input with rustc and the standalone translator. A valid case must produce Blood that validates. An invalid case must be rejected. Report the two denominators separately. A timeout, compiler crash or missing tool fails the measurement. Agreement on rejection alone leaves the diagnostic and underlying reason unverified. Targeted negative tests additionally check the expected cause.
2. **Behavior.** Build both outputs independently. For reviewed, defined-behavior programs, compare exit status, stdout, stderr and applicable side effects under equivalent profiles. Specify any normalization for unordered output, permitted scheduling differences and panic diagnostics. Keep blocked cases and untested executions visible. Never infer runtime success from validation.
3. **Cargo and libraries.** Compare builds, feature resolution, target selection, tests and runtime outcomes under the same lockfile. Track direct source translation, trusted macro expansion and API-specific lowering separately. A Rust precheck, an external macro expansion or a matching application does not prove independent compilation of its dependencies. Track any required native libraries as well.
4. **Completion.** Require 100% on applicable valid, invalid and behavior cases, no known in-scope disagreements and no unmeasured in-scope areas. Publish and justify exclusions. Preserve every previous regression suite. A passing sample is evidence only for that sample. Passing all the current checks would still leave work on the full upstream language, Cargo, library and ecosystem suites.

## Progress since 0.22

Against rustc 1.94.1 on Apple Silicon, Tetanus accepted 926/987 standalone programs that passed rustc metadata checks (+397 since 0.22), rejected 1,311/1,311 invalid ones and matched 560/572 valid run-pass programs (+217). The [reviewed list](../tests/upstream-runtime.csv) includes 497 nonempty and 63 empty entry points. All earlier compile agreements and runtime matches held. The remaining 61 programs failed translation or validation. The [performance rerun](#performance-at-810-valid-programs) covers commit `e370531` and passed all seven targets.

Compile checks on complete `fn main` snippets from the installed Rust Reference accepted 310/508 rustc-valid snippets and rejected all 126 rustc-invalid snippets. The same probe on Rust by Example agreed on all 245 snippets, with 219 accepts and 26 rejections. The Rust Programming Language probe agreed on all 482 listings, with 360 accepted and 122 rejected under default validation. These documentation samples measure compilation. Runtime behavior and API coverage have separate checks. [Snippet selection and comparison](../tests/book.py)

The [edition checks](../tests/edition_cases.py) cover adjacent identifiers, punctuation, literals and lifetimes inside macro inputs. Rust 2018 permits the tested token sequences. Rust 2021 reserves those prefixes and rejects the same inputs. The [module fixture](../tests/pass/modules.rs) checks `self::super` paths in calls and imports. The [array comparisons](../tests/array_cases.py) check element type inference in a fixed array alongside a parenthesized inferred const argument. The [evaluation-order fixture](../tests/pass/order.rs) checks flat tuple and array assignment to initialized mutable scalar variables. The compiler evaluates the right side once, then writes each component in order. The [expression fixture](../tests/pass/expressions.rs) covers adjacent ampersands before a mutable borrow. The [negative cases](../tests/compat.py) reject writes through the resulting shared reference.

Wildcard assignment can discard a temporary in a constant initializer. The [array comparisons](../tests/array_cases.py) exercise this rule together with a computed constant array, inferred index and element types, and fixed-array input to `Box::from`. The array comparisons also exercise lexicographic ordering, with unordered float elements, and converting a borrowed scalar slice into an independent boxed copy, and querying lengths through boxed arrays and slices. The [scalar fixture](../tests/pass/scalars.rs) exercises floating-point constants through the `std` primitive modules and qualified `PartialEq` calls on scalars. The [negative cases](../tests/compat.py) reject temporary borrows that escape a match, a dereferenced nested borrow, or an async block, and reject an invalid token after an expression macro fragment.

The [pointer comparisons](../tests/pointer_cases.py) exercise unsigned range patterns that cover the integer domain and writes to the spare tail of a scalar vector before `set_len`. This lowering stages writes after the initialized prefix, checks that each newly exposed element was written, and traps if the exposed tail contains a hole. A borrowed vector with unknown capacity requires an adjacent reservation. General raw access to spare storage and shrinking through `set_len` remain open.

Block-local unions use the same layout and unsafe access rules as module-level unions. The [native package comparison](../tests/native_calls.py) exercises separate local scopes, reinterpretation through a supported union field, and an unsafe read through a local implementation. Native unions also accept single-field Copy wrappers with compatible layout on the pinned target. A unit member can be constructed, read and assigned without changing an initialized overlapping field. Native scalar matches and let bindings read the selected field without destructuring the storage. Borrowing a unit member, nested union patterns and heterogeneous unions with unsupported aggregate members remain open. [Callback tests](../tests/boxed_cases.py) verify module-local function items in struct fields and local closure shadowing. The [Option fixture](../tests/pass/options_more.rs) checks inference through `Some` and `None` before `?`, including an option nested inside the successful value.

A diverging thread closure can inherit the result type of its `JoinHandle`, including through a record's shorthand field initializer. The [thread fixture](../tests/pass/spawn_expression.rs) checks contextual typing and runs a finite worker. Generic comparisons between values borrowed from a generic slice require the declared comparison bound. The [trait fixture](../tests/pass/traits.rs) exercises `Ord` and the [negative cases](../tests/compat.py) check rejection without that bound.

Concrete `std::io::Write` implementations can define `write`, `flush` and an explicit `write_all` override. Supported `fmt::Write` implementations can override `write_char`. The [standard library fixture](../tests/pass/serde_std_support.rs) exercises direct and generic dispatch and qualified associated results whose associated type is declared after a method. Default `write_all` retries and the full writer trait APIs remain open.

Trait implementations for shared slices retain the receiver type's named lifetime in a `Result<Self, E>` return. The [paired cases](../tests/compat.py) check that the returned slice can borrow the caller's buffer and reject a shorter borrow. Qualified and imported standard `Error` bounds and selected `From` and `Into` supertraits resolve through their corresponding implementations.

Four remaining check-stage disagreements are upstream `build-fail` programs. All four pass `rustc --emit=metadata` and fail full rustc builds. Tetanus rejects them during checking. They remain in the denominator because the stage and diagnostics differ.

Module-level async functions resolve through qualified paths and renamed imports. [Async tests](../tests/async_cases.py) cover same-named functions in sibling modules, import aliases, privacy, and selected standard-library re-exports. [Polling tests](../tests/polling_cases.py) verify that `poll_fn` can call a function item again after it returns `Pending` and wakes the driver. Stored closure arguments still need support.

Manual futures can implement a re-exported `Future` trait using renamed `Pin`, `Context`, and `Poll` types. [Polling tests](../tests/polling_cases.py) compare a future that wakes and returns `Pending` before completing. They also exercise a same-named `ready` function and macro through a shared import. [Async tests](../tests/async_cases.py) exercise cross-module enum variant imports, renamed constructors and patterns, and enum glob re-exports. Unknown variant imports are rejected even when unused.

Borrowed pinned receivers retain their Rust type and use the receiver lifetime for an elided borrowed result. [Lifetime tests](../tests/lifetime_cases.py) compare re-exported `Pin` types, calls through `Pin::new`, and shared and mutable projections. They also cover a block-scoped `Pin` import used by a local trait and implementation. They reject returning a competing argument's borrow, overlapping a mutable pin, reusing a consumed receiver, using an unchecked projection outside `unsafe`, and referring to an import from a sibling block. Stored pin values, owned pin pointers, and general pin reborrowing remain open.

A mutable enum reference can be reborrowed as a shared argument. [Lifetime tests](../tests/lifetime_cases.py) compare repeated shared arguments, conflicts with mutable arguments in both orders, disjoint enum fields, and a shared read during two-phase method borrowing. An enum borrowed by an argument remains borrowed until the call ends. A plain tuple wrapper with one shared enum reference can store a native Blood view of the original enum. The lifetime tests compare formatting through a returned wrapper and reject mutation while the view is live or a return that lets the view escape its local owner.

Boolean and integer atomics lower to Blood's native atomics. [Memory tests](../tests/memory_cases.py) compare scoped imports, wrapping arithmetic, compare-and-exchange, and static atomic operations shared by two joined native threads. The supported methods include `load`, `store`, `swap`, `compare_exchange`, `compare_exchange_weak`, `into_inner`, and selected fetch operations. In the generated LLVM IR, Blood used sequential consistency for a load whose ordering arrived as a parameter. Atomic pointers, general borrows of static atomics, the full ordering lint, and detached threads remain open.

The standalone and Cargo emit commands can write a complete Blood package. `std::hint::spin_loop` uses a generated C shim with a single FFI symbol grant. On the measured ARM64 host, the independently built Blood program emitted the same `isb` instruction as rustc. [Native call tests](../tests/native_calls.py) compare the package's output with Rust and check that emission refuses to replace an existing directory.

Bounded byte pointers support `addr`, casts to `usize`, and immediate aligned or unaligned integer loads after a pointer cast. A bounded mutable byte pointer can also cast to a fixed byte array and pass a mutable view of the original window. Selected functions can take independent pointer pairs and return a pointer into the first pair through an `Option`. The generated package includes a small C shim when it needs a native address. The [native package comparison](../tests/native_calls.py) verifies that the returned pointer retains its backing after assignment to a local and compares the emitted Blood build with Rust.

Shared slice loops support `skip`, `take`, `rev`, `copied`, and a single `enumerate` in a windowed chain. The [iterator fixture](../tests/pass/iterator_adapters.rs) checks reverse order, original enumeration indices, and empty windows. The [integer fixture](../tests/pass/integers.rs) compares wraparound arithmetic and shift counts for native and 128-bit integers.

The three `SeekFrom` variants retain their Rust offset types. `File::seek` uses Blood's native file descriptor seek. [Memory tests](../tests/memory_cases.py) compare all three origins, negative offsets, an out-of-range start offset, and subsequent reads. They also compare `IoSlice` construction, indexing, and read-only views, including Rust's rejection of a view that outlives its backing bytes. Mutable `IoSlice` storage and vectored I/O remain open.

Tetanus supports `thread_local!` keys with supported constant initializers and payloads without custom destructors. Each translated native thread has its own storage. [Cell tests](../tests/cell_cases.py) compare reentrant `with` and `try_with` access, worker isolation and rejection of an escaped borrow. Lazy initialization and thread-local destructors still need support. [Cargo tests](../tests/cargo.py) also verify that reachable mode retains textual macros and restores dependencies referenced by a generated module.

Dot calls can select between synchronous and async methods by the receiver type. Receiver adjustments take precedence over inherent-method preference. [Async tests](../tests/async_cases.py) check a consuming synchronous method, an inherent async method, a synchronous method returning a manual future and ambiguous trait candidates. The tests also check a synchronous destructor declared inside an async function in a module-based build. Storing a selected async method's future and proving that it is `Send` remain open.

A direct call to a supported async function with owned arguments can pass its future to an ordinary generic function. An inline async block can do the same when it has no captures or uses supported owned captures. Argument evaluation and capture moves occur at construction, and the body runs when polled. [Async tests](../tests/async_cases.py) compare forwarding, dropping an unpolled future and resolving functions from the originating module. [Polling tests](../tests/polling_cases.py) check a manual wrapper with a generic child that is dropped unpolled after the wrapper wakes and returns. Shared and mutable captures in forwarded inline blocks and forwarding directly constructed borrowed futures remain open.

A manual `Future` can poll a manual child in a direct record field by using an unsafe `Pin::map_unchecked_mut` projection followed immediately by `.poll(cx)`. The child stays in its slot and receives the parent's context for one poll. [Polling tests](../tests/polling_cases.py) compare the order of parent and child polls through two wrapper levels, including a child that wakes and yields. General pin projections, projected pins that escape the call, and generated async children still need support.

Module resolution preserves associated type equality names when a module item has the same spelling. The pinned `traits/issue-104322.rs` now passes. Async functions and synchronous consumers accept qualified `std::future::Future` and `core::future::Future` bounds in supported calls.

Nested calls preserve eager argument evaluation and defer polling. Size and alignment queries on temporary futures support nonsuspending calls and wrappers whose sole parameter is awaited directly. Layout includes the coroutine state byte and the child slot needed for suspension. The pinned `async-await/future-sizes/future-as-arg.rs` now compiles and matches Rust at runtime. Layout of arbitrary suspended frames and cancellation with custom destructors remain open.

Poll-local values with custom destructors support reassignment, explicit drop, and scope-exit cleanup, including across awaits known to complete on the first poll. The pinned `async-await/drop-and-assign.rs` now builds. Futures that would own custom-drop inputs or captures, or keep those values live across possible suspension, still require cancellation support.

Manual `Future` implementations can use lifetime and type parameters in the local self-waking poll path. The driver keeps the record in one slot and borrows it for each poll. Direct mutable access and `Pin::get_mut` require `Unpin`. By-value reads from generic pinned fields require `Copy`. The [polling tests](../tests/polling_cases.py) cover borrowed state, repeated polls at two concrete types, and futures returned as ordinary data. Delegating a poll through an external context and cancellation of intrusive pinned state remain open.

An unpinned manual future bound to a local can be read, mutated, moved, or returned like any other record. A typed poll can then select its driver when `.await` or `block_on` receives the result of a factory or tuple projection. The polling tests compare construction, copying and polling with Rust and reject reuse of a consumed record. Field access follows ordinary name resolution even when an async method has the same name.

Manual futures and `poll_fn` callbacks can pass a mutable poll context to synchronous helpers. Each poll shares one wake flag with its helpers, and `std::task::ready!` evaluates its operand once and skips the rest of the poll on `Pending`. The local driver only retries after a wake. Owned wakers that outlive the poll, external wake registration, and linked pinned-state cancellation remain unsupported.

Dynamic dispatch supports owning `self: Box<Self>` receivers with a concrete return type. Higher-ranked object casts check repeated lifetime arguments and impl outlives constraints before dispatch. The [trait tests](../tests/trait_cases.py) exercise destructor order, alpha-renamed binders, and rejection of calls through a borrow or after a move. References tied to the receiver retain its loan. The higher-ranked check covers lifetime arguments of the principal trait. Method calls use the instantiated lifetime arguments to check static inputs and results.

Tetanus supports `Any::is` on an erased box or its borrowed trait object and consuming `Box<dyn Any>::downcast` for supported sized, static payloads. Both downcast outcomes preserve the original payload allocation. The pinned `object-one-type-two-traits.rs` test now matches Rust. Function pointers with lifetime-independent signatures or a supported shared-borrow record result retain their Rust type identity when erased and recovered. The record case distinguishes an input-tied result from a static one and checks coercions and calls against that contract. Optional string results preserve the source of the borrow through construction and mapping. Shared downcasts preserve the original allocation for supported function pointers and boxed higher-ranked trait objects. The pinned `any-lifetime-escape-higher-rank.rs` case matches Rust. Mutable downcasts, borrowed downcasts of other payloads, general higher-ranked function pointer identity and erased user destructors remain open.

The upstream `impl-trait/issues/issue-49376.rs` and `impl-trait/dyn-trait-elided-two-inputs-ref-param.rs` now pass checking. Standard operator glob imports expose supported methods in their scope. A shared reference to an opaque result keeps the referent type hidden and follows the declared output lifetime. The pinned `impl-trait/trait_upcasting.rs` case also passes. Coercions in a recursive defining body can determine opaque trait arguments for the same principal trait. Callers retain the opaque type identity, and coercions can remove auto traits when the source provides them.

Tetanus lowers supported `BTreeMap` keys to ordered storage with binary-search lookup. Insertion retains the existing key on replacement and returns the old value. Direct iteration and ranges borrow the stored entries in ascending order. The storage shifts entries during insertion and removal. On a stable map place, `get_mut` can test for a missing key or bind a mutable entry and write through it. The lookup retains the map loan while the option or its bound entry is live. Functions can return supported ranges as opaque iterators, with key and value projections borrowing the original storage. The upstream `impl-trait/issues/issue-52128.rs` RangeMap case passes with its original `deny(warnings)`.

`BTreeSet` shares the ordered storage for supported keys. It deduplicates inserts, implements membership and removal, and yields keys in ascending order through borrowed and owned iteration. `Iterator::fuse` supports `next` on owned custom iterators that do not require Rust destructors for the iterator or its items.

Mutable entry wrappers keep their borrow tied to the original map. Local `iter_mut` and `values_mut` loops update values in place, and consuming loops move keys and values out in order. Mutable cursors currently support loops, `len`, and `count`.

The `warnings` group promotes supported warning-level lints, including dead declarations and explicit late-bound lifetime arguments in direct calls. Specific lint levels still apply. The [lint tests](../tests/loans_cases.py) cover overrides, inherent method reachability and calls inside uninstantiated generic functions. Coverage remains partial. Unused imports and variables, dead fields and nested lint scopes still need work. For receivers whose type is unknown to the reachability scan, methods with the matching name are conservatively treated as potentially live.

The upstream `match/match-ref-mut-stability.rs` program now runs and matches rustc. A whole scalar `ref mut` pattern uses the same storage in its guard and arm. The guard checks read-only access, and a shared reborrow created in the guard can remain live into the arm. Pointer equality resolves known live local places, including the distinct identity of the reference binding itself. General numeric address conversion and initialization that must stay visible after the match remain open. The [pointer tests](../tests/pointer_cases.py) cover mutation after a successful guard, fallback after a false guard, equal-valued distinct places and rejection of escaping loans.

The upstream `impl-trait/issues/issue-104815.rs` case builds. A shared slice cursor over records carries a Blood view, so yielded records keep borrowing the source across `next()` calls and after the cursor is consumed. Argument-position `impl Iterator` can preserve that item lifetime in a returned reference, including the tested opaque result that is subsequently boxed as a trait object. The [iterator tests](../tests/iterator_cases.py) cover these loans, moved cursors, and mapping through a record into an owned collection. Returning a mapped iterator whose items contain a cursor with a separate borrow and running custom destructors for erased records during mapping remain open.

The upstream `regions/issue-24085.rs` case also builds. A recursive record can store an optional shared reference to another record of the same type as a view, keeping the layout finite.

The upstream `async-await/issue-64130-4-async-move.rs` case builds. A synchronous factory can execute setup statements, move supported owned captures into a frame, and return it for polling or cancellation. When the signature omits `Future::Output`, the output stays opaque. The [async tests](../tests/async_cases.py) cover construction order, polling, cancellation before polling, passing the frame through a generic function, and rejecting a non-`Send` capture for a `Send` future. This path currently supports non-generic factories and whole owned captures with known types.

The upstream `traits/issue-38033` program now matches rustc. Stored maps over bounded integer ranges can carry a noncapturing callback and its result type through generic calls. The [iterator tests](../tests/iterator_cases.py) cover lazy construction, partial consumption, early exit, drop, collection and callback effects. The [memory tests](../tests/memory_cases.py) cover `std::mem::replace` on owned locals, fields and indexed places, including evaluation and destructor order. Stored maps with captured state and replacement of storage carrying borrows remain open.

The upstream `traits/issue-43132` program builds and its empty entry point matches rustc. Generic enums can store owned associated-type payloads in tuple and named variants. Nested projections resolve through the selected impl, and a tuple returned by a callback-taking method can carry a noncapturing callback. The [trait tests](../tests/trait_cases.py) exercise matches, drop order, constructor inference, and callback execution. Borrowed associated enum payloads and recursive projected storage remain open.

Trait selection can infer an impl type parameter from an associated-type equality or callback output in the caller's generic bounds. This inference currently needs a bound that does not depend on reference lifetimes. A trait requirement can use its own associated type as an equality when the projection names the same receiver and trait. The [trait tests](../tests/trait_cases.py) exercise these rules and reject mismatched callback inputs, a fixed lifetime where any lifetime is required, different projection sources and ambiguous projections.

The upstream `pattern/move-ref-patterns/move-ref-patterns-closure-captures-pass` case now passes. A closure can repeatedly reborrow a captured mutable reference when a direct call expects `&mut T`, including explicitly typed `drop::<&mut T>`. The [differential tests](../tests/upstream_cases.py) verify repeated calls on a tuple field and reject an `Fn` bound on the reborrow, a move from a reusable closure, use after dropping an inferred mutable reference, and invalid types or lifetimes on typed drops.

The upstream `pattern/bindings-after-at/borrowck-pat-ref-both-sides` program now passes. Shared `@` bindings in local and parameter patterns can project into tuples and fixed arrays, including a borrowed rest range. The [pattern tests](../tests/upstream_cases.py) cover non-Copy elements, destructor order and the rejection of conflicting moves, mutations and escaping references.

Borrowed fixed-array ranges can cross direct calls, trait dispatch and boxed callable boundaries as Blood slices. Tetanus checks the Rust array type at the call and enforces the extent in the callee. Direct functions can return borrowed tuple, record and fixed-array projections from input storage. The [differential tests](../tests/upstream_cases.py) verify that writes through a returned interior-mutable field affect the caller's original record, and reject wrong extents and unrelated input lifetimes. Borrowed results through erased callable signatures and global storage still use the existing owned representation where supported.

The upstream `pattern/bindings-after-at/borrowck-pat-by-copy-bindings-in-at` program passes. Imported generic variants use the same constructor and payload typing as qualified variants. For constructor scrutinees, shared binding types across pattern alternatives can resolve otherwise unknown enum parameters, including in nested variants with explicit reference patterns. The [differential tests](../tests/upstream_cases.py) cover both orders of a shared and copied `@` binding, and check rejection when alternatives supply insufficient type information, disagree on the binding type, or require moving a borrowed payload.

The upstream `lifetimes/elided-lifetime-in-path-in-type-relative-expression` case now passes. Tetanus resolves paths such as `<Owner as Trait>::Item::default()`, including an elided lifetime on the trait. The [resolution tests](../tests/resolution_cases.py) cover calls and constants on the projected type and rejection of missing methods and undeclared lifetimes.

Fixed-array parameters can bind the whole array and its elements with `@`, including named rest patterns and explicit shared reference patterns. The [array tests](../tests/array_cases.py) check copying fields from an owned array, destruction order and rejection of duplicate names or a second move from the same array. The [pattern tests](../tests/upstream_cases.py) also verify that a whole shared reference in a tuple pattern retains the input lifetime.

The upstream `regions/regions-scope-chain-example` program now builds and runs. A forward type alias or chain of aliases can carry the same lifetime on a shared reference and its recursive enum referent. The [region tests](../tests/regions_cases.py) verify elision and outlives bounds, and reject borrows that would escape through a returned reference or a mutable receiver. This path covers aliases that forward one lifetime. General alias substitution and non-lexical lifetime inference remain open.

The upstream `pattern/issue-22546` program matches Rust at runtime. Explicit type arguments on tuple and named record patterns can constrain the initializer, including a generic `Default::default()` call. Qualified associated-type projections are resolved in record patterns, and brace patterns can ignore all fields of a standard `Option` or `Result` variant. A record pattern can move a field while leaving its siblings available. The [differential tests](../tests/upstream_cases.py) check partial moves and reject incorrect type arguments and access to the moved field.

The upstream `impl-trait/not_general_enough_regression_106630` case matches Rust 2018. A free async function used as a generic callback can retain its opaque output identity while its future carries a mutable scalar loan. The [async tests](../tests/async_cases.py) compare argument evaluation, dropping a future before execution, polling through a generic `Future::Output` bound and measuring nonsuspending frame layout. They reject conflicting access to a borrowed owner, a `'static` requirement on a local borrow, a callback output that varies across independently higher-ranked inputs and assigning an opaque output to its concrete representation. Opaque lifetime captures, other borrowed arguments, layout and auto-trait proofs across suspension remain incomplete in this path.

Named, nongeneric records can carry a mutable borrow of an eligible scalar local through a return and by-value forwarding. Blood stores a view of a caller-owned cell, so writes through the field update the original local. The [memory tests](../tests/memory_cases.py) check direct and forwarded construction, reborrowing in a helper, moving the borrowed field out, and rejection of conflicting owner access and use after a move. Tuple records and records with custom destructors still need separate lowering.

Trait inference revisits unresolved bounds when another bound supplies a type. A blanket implementation can infer a callback's return type from `FnOnce` and use a trait on that return type to determine the callback's associated output. The [trait resolution tests](../tests/resolution_cases.py) verify the result at runtime and reject a mismatched output.

The upstream `regions/regions-lifetime-nonfree-late-bound` program matches Rust at runtime. Generic calls infer noncapturing closures inside `Box<F>` or `Option<Box<F>>` from a concrete `Fn` or `FnMut` bound. The [boxed closure tests](../tests/boxed_cases.py) call through the option and pass references with distinct lifetimes to a higher-ranked trait object. They reject a callback limited to `'static` and calls through an immutable `FnMut` box. Captured environments still need separate lowering in this path.

The upstream `impl-trait/in-trait/opaque-in-impl` case passes checking. Independently built Rust and Blood executables agree on its output. Trait methods accept explicit type arguments, including the tested generic `Default` and `Debug` bounds, and `type_name` supports selected standard types. A direct opaque `(self,)` return uses a native Blood view and keeps the Rust receiver borrowed through destruction of the opaque value. The [opaque result tests](../tests/opaque_cases.py) cover generic bounds at the definition, borrowed temporaries and mutation after an explicit drop. General aggregate captures and path-sensitive destruction across branches remain incomplete.

The upstream `impl-trait/in-trait/nested-rpitit` program passes checking. Independently built Rust and Blood executables produce the same output. Trait implementations can refine `Deref<Target = impl Trait>` to a concrete reference or box, with `?Sized` permitting targets such as `str`. When a return signature keeps the target opaque, shared dereferencing preserves its declared bounds and type identity. The [opaque type tests](../tests/opaque_cases.py) cover the implicit size requirement, target trait obligations and dereferencing a returned opaque value. Mutable dereferencing of opaque results and arbitrary lifetime bounds on nested targets remain incomplete.

The upstream `impl-trait/example-st` case matches Rust at runtime. Tetanus specializes generic move-closure factories, preserves opaque type identity across concrete arguments and infers the signature of a returned callback for immediate invocation. Inlined closures can use `?` with a concrete owned `Option` or `Result`. The [opaque type tests](../tests/opaque_cases.py) cover callback evaluation order, independent mutable copies and early failure that leaves the caller running. Escaping higher-order environments, propagation across nested loops and generic factory arguments requiring lifetime or destructor tracking remain incomplete.

Upstream borrow-checking issue 10876 passes checking. A mutable local cursor can advance through directly boxed children of an enum with unit terminal variants. The lowering temporarily takes the current node and keeps the original ancestor boxes on a stack. It restores the path on loop exit, preserving writes to the selected nodes. The [memory tests](../tests/memory_cases.py) exercise two recursive variants, depth 256, early return, a value-bearing break and conflicting access to the root. Reuse of the descended cursor after the loop and control transfer before a child reborrow remain incomplete.

The upstream `borrowck/borrowck-multiple-borrows-interior-boxes` program now builds and runs its empty entry point. Mutable patterns can borrow separate `Some` payloads from writable record or tuple fields, including fields reached through mutable boxes. Blood moves each selected payload into a local and restores it at arm exit, including on early return. The [memory tests](../tests/memory_cases.py) verify writes at two levels of a recursive record and reject access through an overlapping owner. Guarded extraction and escaping payload loans remain open.

The upstream `borrowck/borrowck-slice-pattern-element-loan-rpass` case matches Rust at runtime. Tetanus can return an optional mutable element and slice from one backing slice. It checks that the array pattern lends disjoint ranges and that the input outlives both results. The caller can bind the option locally and recover the two mutable places through a match. The [array tests](../tests/array_cases.py) compare writes to both ranges and reject an invalid lifetime or mutation of the backing array during the loan. Optional splits carried through other aggregates and computed backing places remain unsupported.

The related `array-slice-vec/subslice-patterns-const-eval-match` case also matches Rust at runtime. Tetanus can store an optional shared slice in a constant and construct it through `if let` or `match`. Blood stores an owned payload for supported element types while Tetanus retains the Rust loan across branches and calls. The [array tests](../tests/array_cases.py) compare copying the option, using either arm and rejecting an escaping slice or a mutation during a live borrow.

The upstream `array-slice-vec/subslice-patterns-const-eval` case now matches Rust at runtime. Generated declarative macros can forward the tested pattern tokens, and block-local constants and const functions work inside parenthesized operands. Tetanus lowers promoted literal arrays of tuple and unit structs to constant backing storage and supports moving owned subarrays and binding borrowed fields from the tested fixed-array patterns. The [array](../tests/array_cases.py) and [macro](../tests/cfg_cases.py) suites cover owned values, promoted borrows and shadowed bindings. Generated macros still reject forwarded locals whose bindings change.

Upstream trait issue 58344 now passes. Tetanus can infer opaque payloads in the arms of a generic enum and preserve each slot's declared trait bounds through specialization and forwarding calls. The [opaque type tests](../tests/opaque_cases.py) run both enum arms and check that callers cannot name an opaque payload's concrete type. Payloads with borrowed data and general validation of unused generic bodies remain incomplete.

The upstream `borrowck/alias-liveness/higher-ranked` case now builds. A trait can require `Self: 'a`, and a higher-ranked bound over that trait requires an implementation that works for every bound lifetime. Tetanus currently proves these erased obligations for static owners and rejects implementations restricted to one lifetime. The [opaque type tests](../tests/opaque_cases.py) exercise trait dispatch, a static consumer, and rejection of borrowed opaque results. [Region tests](../tests/regions_cases.py) cover object lifetime bounds and a subset of direct generic calls with an invariant input. General lifetime inference remains incomplete.

The upstream `lifetime-in-associated-trait-bound` case now passes. Tetanus recognizes associated `'static` bounds and elided outlives bounds in return types with a known receiver or input lifetime. It currently accepts these constraints when it can establish that the associated type is static. The [opaque type tests](../tests/opaque_cases.py) cover trait dispatch, missing or ambiguous elision, and a nonstatic associated reference.

Upstream issue 72408 now builds. A factory can consume an owned `Fn` callback and return a closure that calls it, retaining supported immutable captures in the caller's scope. The [callback tests](../tests/boxed_cases.py) compare nested wrappers, Copy and move behavior, and the rejection of mutable captures. Escaping these environments through arbitrary containers and transferring destructible resources remain unsupported.

Upstream issue 84434 now passes. Constants can contain noncapturing function pointers in struct literals and fixed slices of records. Ordinary fields still use Blood constant evaluation. Tetanus can also carry the input loan through POSIX `Path::parent` and the tested `Option::and_then` path callback. Callable aggregates requiring stable static storage and callbacks that need the panic diagnostic service remain unsupported.

Upstream issue 46742 now builds. Qualified primitive operator methods can coerce to function pointers in typed bindings and in matches that select and call a function. The [regression tests](../tests/upstream_cases.py) compare operator dispatch, noncapturing closure arms, numeric argument inference and incompatible signatures. The current implementation requires one common scalar operand and result type.

Upstream issue 41366 now passes. An explicit shared `Fn` cast can supply parameter types to a noncapturing closure. For higher-ranked casts, Tetanus checks that the associated type is available for every bound lifetime before resolving it to a scalar. The [callback tests](../tests/boxed_cases.py) exercise the resulting dispatch and reject lifetime bounds that require `'static`. Capturing closures and richer type inference through lifetime-dependent projections remain unsupported in this cast path.

The upstream `edition-2015-not-async-bound` case now builds. Module loading uses the declaring crate's edition, including for dependencies in mixed-edition Cargo workspaces. Raw module identifiers resolve to ordinary file names. The [configuration tests](../tests/cfg_cases.py) exercise Rust 2015 and 2021 module lookup and a Rust 2015 dependency imported by a Rust 2021 application.

The upstream `async-closure-matches-expr` case now builds. Macro expansion can check and discard simple expressions, including zero-argument async closures with simple bodies, without resolving names or evaluating the discarded code. Arbitrary discarded expression and item syntax still requires a fuller Rust grammar.

The upstream `rpit-static` case now passes. A bare nested block can initialize an outer binding with a final assignment of an owned scalar or a scalar represented by an opaque return type. The [opaque type tests](../tests/opaque_cases.py) check destructor order and rejection of a borrow that outlives a local. Initialization across conditional or multiple writes still requires separate analysis.

Rust 2015 and 2018 can omit `dyn` for supported shared and boxed callable types. The boxed callback suite checks equivalent output in both editions and rejection in Rust 2021 and 2024. Nested mutable callable traits and callable objects in some associated bounds remain unsupported.

The upstream `impl-subtyper2` and issue 108580 cases now pass. Tetanus can infer an opaque iterator from a typed `None` and check a trait method’s nested item bound against the iterator returned by its implementation. The [opaque type tests](../tests/opaque_cases.py) also exercise `count()` without exposing the hidden item type. Tetanus rejects unresolved generic iterator returns when it cannot prove the hidden type and item lifetimes. General borrowing through slice iterators and open-ended boxed ranges remain limited.

The upstream `regions-copy-closure` program now matches Rust at runtime. Tetanus specializes direct calls to local boxed `FnMut` closures with borrowed scalar captures, including calls through a single-field record returned by a simple constructor. The [boxed callback tests](../tests/boxed_cases.py) check repeated mutation, moves, receiver mutability and exclusive access through drop. Escaping borrowed boxes and arbitrary record constructors remain unsupported.

Upstream lifetime issue 13323 now matches Rust at runtime. Tetanus handles explicit `eq`, `ne`, `lt`, `le`, `gt` and `ge` calls on supported comparable types. The [trait tests](../tests/trait_cases.py) cover generic and borrowed receivers, argument evaluation order, custom comparison methods, NaN and missing bounds. Comparisons between different types remain limited.

Tetanus now accepts the upstream raw lifetime equality test and trait issue 36839. In Rust 2021 and 2024, a raw lifetime such as `'r#a` refers to the same region as `'a`. Macro matching and `stringify!` retain the original spelling. Method bounds on associated types now apply at direct and dynamic calls, including checks on generic parameters in unused functions. The [trait tests](../tests/trait_cases.py) cover those calls and check that a blanket implementation can be used as a trait object without calling a restricted method. Both upstream cases are compile-only.

Tetanus now accepts upstream match issue 41213. Tuple variant constructors of nongeneric enums can be selected by a match and called through a function pointer. The [regression tests](../tests/upstream_cases.py) exercise both branches, explicit pointer assignment, distinct constructor types and moves of owned strings. The upstream case is compile-only. The [macro tests](../tests/cfg_cases.py) also cover repetition inside a generated macro definition. The two upstream subslice const-evaluation cases still fail during expansion.

Upstream regions issue 6157 now matches Rust at runtime. Tetanus can infer a noncapturing closure’s signature from a blanket implementation when borrowing it as a shared or mutable trait object. The [trait tests](../tests/trait_cases.py) cover dispatch, reborrowing, overlapping loans, immutable bindings and incorrect return types. This conversion still excludes closures with captured state.

Upstream closure issue 42463 now matches Rust at runtime. Field-based `Deref` and `DerefMut` implementations can run assertions before returning a reference. The [memory tests](../tests/memory_cases.py) compare callback order on vector access and scalar assignment, check that a failed assertion stops execution and reject mutations during a live shared borrow. Automatic method lookup through these wrappers covers selected vector and string operations. Arbitrary dereference bodies and general method lookup through nested wrappers remain incomplete.

Generic functions can take several distinct callback types. The compiler checks shared type arguments, overlapping captures and each callback’s call permissions. It can infer a callback input from a later boxed, noncapturing closure. Nested tuple patterns accept partial type annotations. An initial match on a binding can constrain the result of a generic zero-argument function, including a byte array inside `Option`. The [regression tests](../tests/upstream_cases.py) compare executable examples and invalid calls. Recursive wrappers with multiple callbacks, boxed captures in this path and general inference across control flow remain incomplete.

A trait method can return a boxed object of its own trait when a supertrait fixes the associated type. The compiler follows intermediate supertraits and treats an explicit repetition of the inherited type as equivalent to omitting it. Upstream issue 57156 passes checking. The [trait tests](../tests/trait_cases.py) call the method through a box and reject a conflicting output type.

Borrowed slices support enum alternatives with whole-element `@` bindings and shared scalar payloads. The upstream slice example matches at runtime. For pairs of integers whose bounds fit in `i64`, Tetanus checks whether unguarded literal ranges cover every pair. The [regression tests](../tests/upstream_cases.py) exercise all 65,536 `i8` pairs and reject a single uncovered pair. Nested ranges, arbitrary bindings and non-scalar payloads still have gaps.

Associated constants can select enum variants in match arms, including when an inactive variant owns a vector. Numeric range patterns can infer a literal's type from a qualified constant. Upstream issue 110508 matches at runtime. The [regression tests](../tests/upstream_cases.py) compare branch outputs and reject missing structural equality and unused constants with the same name on different types. General constant evaluation in patterns and method reachability under `deny(dead_code)` remain incomplete.

The [lifetime tests](../tests/loans_cases.py) compare denied `impl_trait_overcaptures` diagnostics across Rust 2021 and 2024, including explicit outlives bounds and shared versus mutable receivers. For tuple elements hidden behind `impl Trait` in an associated type, Tetanus checks the concrete implementation and, under `deny(opaque_hidden_inferred_bound)`, checks whether the exposed bounds suffice. Two upstream compile checks now pass. Deeply nested variance and general associated type constraints remain incomplete.

An opaque return value can expose methods from a declared trait and its supertraits. A method returning `Self` preserves the opaque type. The [regression tests](../tests/upstream_cases.py) call both branches of a function that selects a callback, reject ambiguous methods and prevent access to a trait outside the public bounds. The upstream `inverse-bounds` check passes for a record whose lifetime appears only in callback inputs. General variance, nested `Self` results and method arguments involving `Self` remain incomplete.

Upstream async issue 112225 now passes checking. A synchronous generic function can accept a supported future as its first argument, infer the associated output for a later callback and either discard the future or drive it through a supported `block_on` call. The [async tests](../tests/async_cases.py) verify eager argument order, deferred polling and rejection of ordinary closures supplied as futures. Escaping futures, indirect calls and synchronous consumers that take a future in a later argument remain open.

Generic future factories can prove that a shared reference is `Send` from a `Sync` bound on its target. The [async tests](../tests/async_cases.py) exercise a static reference across a nested await and reject a missing `Sync` bound. Upstream issue 64477 passes checking. A boxed factory whose entire body is `unimplemented!()` fails at construction, even when the caller never polls it. Capture checks still conservatively consider all parameters of a returned async block.

A function item can carry explicit early-bound lifetimes through a local copy or a callback. The generated Blood calls share the same function body. The [regression tests](../tests/upstream_cases.py) verify a copied generic function, a callback, invalid lifetime arguments and a borrowed input that cannot satisfy a static requirement. Opaque return types can infer a tuple struct from a constructor with explicit lifetime arguments and check those arguments against a precise capture list. Both new upstream cases are compile checks. General higher-ranked inference and variance remain incomplete.

Array and slice patterns can read named struct fields, including from a borrowed tail. Flat tuple bindings track moves and borrows separately for each selected field. The upstream `vec-tail-matching` program runs its assertions. The `borrowck-move-ref-pattern-pass` case only checks compilation, so [local runtime tests](../tests/upstream_cases.py) also exercise disjoint moves and mutations. Moving non-Copy fields out of nested record patterns and general destructor handling remain incomplete.

Closures can destructure arrays and slices of strings with shared or mutable bindings. Flat array patterns that move owned strings consume the closure. Swaps between disjoint pattern bindings use the original array or slice. The [regressions](../tests/upstream_cases.py) check repeated calls, element order, conflicting borrows and a second call after a move. Nested patterns and arbitrary element types remain incomplete.

A single-field named wrapper can borrow a mutable slice of a local array or vector. Direct scalar assignments update the original elements, including through subslices with computed bounds. A shared element reference keeps the wrapper frozen through its last use, including when returned by a helper. Tests cover reads, writes, evaluation order and conflicting loans. This does not cover arbitrary mutations through methods or multiple aliased fields.

Named structs can store mutable borrows of other records for nested construction and debug printing. A single-field wrapper around a known local record also propagates direct scalar field assignments to the owner. Tests reject conflicting reads and writes through shared receivers. The mutable trait object example checks construction in an unused function with an empty main. It does not exercise dynamic calls. Named fields of type `&mut &T` and general write-back through aliases remain unsupported. Three invalid variance cases still fail at the field declaration. Their rejection does not verify variance inference.

A free function can return a move closure that borrows one mutable callback. The wrapper calls the original callback and preserves its captured state. Tests exercise named and anonymous callback types, repeated calls, immediate invocation and discarded results. Stored wrappers keep the exclusive borrow through the enclosing scope. Multiple borrowed callbacks and general escaping closure environments remain unsupported.

Local raw slice pointers can retain the length and offset of a named array or slice, including a subslice. A same-element cast such as `&mut array as *mut [u8] as *mut u8` keeps that backing storage for checked reads and writes. Tests cover length, empty slices, element access, mutability and bounds. Cross-element reinterpretation, arbitrary addresses and raw slice pointers crossing function boundaries remain outside this support.

A function can return an exclusive borrow of a whole input when the compiler identifies one matching source and verifies the body returns that place. Writes through the result update the caller’s value. For nested references such as `&'a mut &'static i32`, Tetanus checks the inner lifetime separately when passing, returning and writing the reference. Selecting between multiple possible backing inputs remains unsupported.

Trait selection now checks a projected associated type against its required bound using the concrete implementation. This includes higher-ranked predicates such as `for<'a> T::Item<'a>: Debug` for the tested families. Standard `Result` and `Option` paths can be qualified through `std` or `core`, including in extension traits with an `Error` bound. Custom formatters support chained `debug_tuple(...).field(...).finish()` and enum patterns using `Self::Variant`. The runtime tests cover compact formatting. Alternate formatting and independent lifetimes across arbitrary associated type families remain unverified.

A synchronous function taking a single `impl Fn() -> T`, `FnMut` or `FnOnce` callback can accept a zero-argument `async || { ... }` when each call immediately discards its result and the function does not inspect `T`. The compiler checks the body without polling it and rejects mutable loans from reusable callbacks. This leaves callbacks that store or return the future outside this path. Tetanus also accepts `#[track_caller]` directly before `fn` or `pub fn`. Observing caller locations through `Location::caller` remains unsupported.

Unary callbacks can take an associated type from a trait they implement, including through a higher-ranked supertrait. Tetanus can infer the input from a matching argument or an unambiguous blanket implementation, then checks the callback signature and trait bounds. A generic body cannot pass a literal directly to an unconstrained associated input. Nested projections on the left side of an impl predicate still have gaps. For example, both compilers reject `traits/issue-52893.rs`, but Tetanus stops at `Self` in the predicate before reaching the argument mismatch reported by rustc.

A local fixed array can borrow distinct mutable scalars or records with scalar fields and no destructor. Indexing can reborrow an element for a function or method call even when the array binding is immutable. The owners stay reserved until the final use, when the updated values are written back. Rust rejects moving an exclusive reference out of an indexed slot. Tetanus also cannot yet reassign a slot to a different owner. A generic function returning its argument type can infer the numeric type of an unsuffixed argument from the expected result, including `usize` for an index.

A function can return `impl DoubleEndedIterator<Item = T>` directly from a vector's `into_iter()`. Alternating `next()` and `next_back()` consumes the same remaining interval. Stored integer ranges also support `next_back()`. An opaque `impl Iterator` exposes only forward iteration. Returning arbitrary double-ended adapter chains remains unsupported.

For tuple items with shared references, Tetanus checks the lifetimes of the input vector against the returned iterator. It keeps the owner borrowed until the opaque iterator is consumed or dropped, and tracks references extracted from a tuple after the iterator is dropped.

Tuple matches can infer the type of a bare `None` from `Some(CONST)` in the same column. Record constants can contain string slices. For a Rust `Copy` record containing a string slice, Tetanus clones the owned Blood text when passing the record by value. Derived `Ord` checks the required comparison traits and field bounds.

Enum constants can hold null raw pointers and participate in patterns with derived `PartialEq`. The static data check still rejects raw pointer payloads, including inactive variants.

A local can borrow one of two mutable scalars through `if` with a direct borrow in each arm. Tetanus evaluates the condition once, reserves both owners and writes changes back to the selected one. Passing the reference to an inferred by-value type parameter consumes it.

Tuple struct patterns can borrow fields from indexed `HashMap` records with scalar fields. Tetanus evaluates the lookup once and preserves the map borrow when a match arm returns the field references in a tuple.

Boxed callbacks support elided input lifetimes inside record fields and can return a shared reference directly or through `Option`. Tetanus checks the source argument of the returned borrow and enforces static inputs. Record lifetimes used by the callback signature remain invariant across moves, separate from the lifetime of the box. Signatures that return a reference tied to a record lifetime parameter or inside `Result` have declaration support only. Both additional upstream region programs have empty entry points. Separate runtime tests exercise callbacks with borrowed results and field access.

Shared constants can reference scalar records, fixed arrays of optional values and other shared references. Match arms can use those constants to constrain a diverging expression. A single-element array of Copy options can match a borrowed constant alongside explicit variant patterns.

In Rust 2021 and later, a returned closure that reads through a shared `'static` record field can retain that reference independently of the surrounding record. Tetanus checks direct non-move closure returns in nongeneric free functions even when the function is unused.

Fixed arrays can return opaque elements directly or inside a wrapper. A shared slice annotation can constrain the hidden element type in a recursive call while preserving the fixed length. Shared slice views also work through a single-field wrapper with a `T: ?Sized` field. Comparisons on opaque scalar values require the corresponding public comparison bound.

Unsafe `std::mem::transmute` and `core::mem::transmute` support equal-width scalar conversions and shared references with the same type. Scalar results behind `impl Trait` use their concrete layout while moves follow the public bounds. Pointer and aggregate reinterpretation remain unsupported. Borrowed iterators over records and boxes support `any`, `all`, `position` and short-circuiting `find` when the result is discarded or tested with `is_some` or `is_none`. Tetanus also checks whether a typed closure parameter escapes through a captured vector.

The `matches!` macro evaluates its subject once and uses the ordinary match compiler for guards and alternatives. An `@` binding can keep the whole record or enum while copying fields, including nested record bindings inside `Some`. Complex refutable subpatterns and guards on mutable whole bindings remain incomplete. Forwarded `stmt` macro fragments retain their statement identity for simple bindings and literal or identifier expressions.

Array lengths can use immutable scalar locals, shared references to them and concrete local structs in layout queries. The evaluator checks noncapturing closure bodies without calling them when discarded or matched by a single irrefutable binding. Named struct patterns accept field lint attributes. Tetanus does not yet reproduce rustc's lint diagnostics for those fields.

Rust 2021 move closures can copy individual scalar fields of a non-Copy record. For supported tuple and record fields with destructors, Tetanus tracks which fields still need cleanup after a move. The upstream `precise_no_migrations` run matches Rust's destructor order. General partial moves, nested captures and borrowed closure results remain incomplete. Tuple equality evaluates each operand once and compares fields in order. Unused generic boxed callback signatures are checked without emitting an uninstantiated dispatch function.

Methods can take ordinary function pointers as runtime arguments, including function items, noncapturing closures and pointers selected by a match. A unique `Index` implementation supplies the expected function signature or integer key type for bracket expressions. Lifetime-qualified method pointer parameters and signatures requiring destructor transfers remain limited.

Slice patterns support bounded scalar ranges. For one-byte slices the compiler combines literal byte constants and ranges to check coverage, excluding guarded arms. It checks `deny(unreachable_patterns)` for repeated patterns, simple variant and boolean coverage, slice prefixes and suffixes, and overlapping one-byte patterns that are fully shadowed. General pattern subsumption, multi-element range coverage and nested lint overrides remain incomplete. `deny(non_camel_case_types)` checks ASCII type names, variants and generic type parameters.

On the 64-bit target, layout queries track how many invalid payload values remain available to encode `None` in nested `Option` types. Tests cover references, arrays, wrappers, `MaybeUninit`, `String` and `Vec`. Mixed-field record sizes remain unsupported. The crate recursion limit applies to layout queries up to depth 256. Macro expansion and trait solving still have separate limits. Type annotations and identity casts now accept paths such as `Foo::<i32>`.

The upstream `no_migrations` program matches Rust, including destructor output. [Edition tests](../tests/edition_cases.py) check that Rust 2015 and 2018 borrow the whole variable for a closure using one field. In 2021 and 2024, two closures can borrow disjoint fields mutably. Tetanus accepts the inactive `rust_2021_incompatible_closure_captures` migration lint in those newer editions. It still rejects requests to enforce that lint in older editions because the drop-order and auto-trait analysis is incomplete.

The upstream `capture-enum-field` run-pass program matches Rust. Closures can independently borrow scalar fields of a single-variant tuple enum. Tetanus writes each modified field back after its last use, including uses through local reborrows and stored callbacks. A deferred write handles early exits. [Regression tests](../tests/upstream_cases.py) cover updates by nested callbacks, shadowing initializers, loop exits, moves after mutation and overlapping mutable captures. The analysis releases fields between statements in the declaring block. It can still reject valid uses within the same statement or on separate branches.

Two additional lifetime checks pass, `elided-lifetime-in-param-pat` and `elided-lifetime-in-path-in-pat`. Function parameters can destructure named and tuple structs, including nested patterns, explicit generic arguments and trailing `..`. Shared reference fields retain their declared lifetimes. [Paired tests](../tests/regions_cases.py) verify that returning the wrong field fails when the input lifetimes are independent. General moves from types with destructors and mutable reference fields remain limited.

The upstream `match/issue-36401` and `regions/regions-lifetime-static-items-enclosing-scopes` programs now match Rust at runtime. Constants and immutable statics support nested arrays, tuples and enums with scalar payloads. Inline block modules support scoped paths and shadowing, and mutable borrows of temporary `None` values work for Copy options. [Regression tests](../tests/upstream_cases.py) check dynamic indexing, visibility, duplicate names, invalid unused modules and moves from statics.

The upstream `issue-51348-multi-ref-mut-in-guard` case now matches Rust at runtime. Guarded alternatives can bind different scalar fields by `ref mut` in a Copy `Option` or `Result`. Guards can read the selected fields. On exit from the selected arm, the generated code writes changes back to the original variant. [Regression tests](../tests/upstream_cases.py) cover failed guards, reordered bindings, early returns, argument evaluation order and invalid borrows. Nested payloads beyond flat scalar tuples, escaping pattern loans and general non-Copy variants remain open.

The upstream large-array pattern check now passes, and the driftsort regression matches Rust at runtime. The latter checks successful completion when sorting 127 arrays of 125,001 bytes. [Array tests](../tests/array_cases.py) also check lexicographic order, repeated keys, array layout and first and last elements. Tetanus uses Blood's sort with a slice comparator. Fixed arrays of primitive scalars can now hold up to one MiB. The 65,536-element cap remains for aggregate elements and unresolved types. Larger arrays remain a compatibility gap.

The upstream `impl-trait/issues/issue-49579` Fibonacci example now passes checking. Independently built Blood and Rust executables also printed the same ten numbers. This is a check-pass case and does not change the run-pass count. [Iterator tests](../tests/iterator_cases.py) exercise `scan` with owned Copy state, tuple projections, mutable captures, early termination on `None`, and evaluation order. Direct consumers use a single loop. Returned sequences still materialize their items, so timing of evaluation, including overflow, can differ from lazy Rust iterators. The compiler rejects detected effects in returned scans. General lazy storage and resumption after `None` remain open.

The upstream `rcvr-borrowed-to-region` program now matches Rust at runtime. A trait method implemented for `&T` can constrain an integer literal through a shared reference or a box. [Method lookup tests](../tests/trait_cases.py) check repeated shared calls and the priority of a method on the box itself. General receiver inference through arbitrary smart pointers remains open.

Two more upstream async closure programs pass checking. Free async functions can take an inline async closure through one `impl AsyncFn`, `AsyncFnMut` or `AsyncFnOnce` parameter. The compiler also handles a callback returning an inferred `Fut: Future` when that type appears only in the bound and callback result. [Async tests](../tests/async_cases.py) cover deferred execution, discarded futures, nested awaits, mutable captures and invalid calls. Named callback arguments and general lifetime inference remain open.

The upstream `callback-trait-implementation-73229` program passes checking. Generic structs constructed with explicit type arguments can store noncapturing closures behind a boxed custom trait with an `Fn` supertrait. The compiler resolves associated input types when the caller supplies the concrete type. The upstream program has a deliberately nonterminating helper, so [callback tests](../tests/boxed_cases.py) exercise dispatch with two distinct closures and check output against rustc. Captured environments behind these custom traits remain unsupported.

[Constructor tests](../tests/lifetime_cases.py) check explicit lifetime counts for struct and enum constructors. Borrowed tuple fields must satisfy the lifetime in the corresponding argument position, including when the other argument is inferred.

Shared `&dyn Fn` bindings can dispatch through function parameters. A callback accepting an arbitrary borrow can be used where the caller promises a static reference. [Callback tests](../tests/boxed_cases.py) check the reverse conversion is rejected, along with short-lived arguments and missing trait implementations. The upstream `trait-object-lifetime-conversion` program now runs. The check-only `deduce-from-object-supertrait` program also passes. Local noncapturing closures can infer their arguments from a custom trait’s `Fn` supertrait. This support does not cover general boxed supertrait dispatch or all borrowed captures.

The upstream `vec-matching-fold` program now runs. Recursive generic functions can pass a noncapturing closure or function item back into the same specialization. Both left and right folds borrow the same array. [Local tests](../tests/upstream_cases.py) compare results for different callbacks and check that direct calls through an immutable `FnMut` parameter are rejected. Recursive callbacks with captured state and `FnOnce` remain unsupported.

Five more upstream programs pass checking. Four exercise lifetime parameters on associated types, including async methods that return a borrow from their receiver and higher-ranked bounds on projected types. One uses the same method name for synchronous and async methods in separate traits. [Trait tests](../tests/trait_cases.py) and [async tests](../tests/async_cases.py) compare borrowed results and qualified calls with rustc. The five upstream cases have no run-pass directive. Generic associated types with type or const parameters, general higher-ranked lifetime inference and unqualified calls with mixed synchronous and async candidates remain open.

Two additional programs match Rust at runtime. Reassigning a scalar `*const T` preserves references to its previous target. The second upstream program checks pointer constants in closure patterns and has an empty entry point. [Pointer tests](../tests/pointer_cases.py) execute both matching and nonmatching branches and check that borrowing the pointer itself still prevents reassignment. Numeric addresses support selected comparisons and constant patterns. Functions that need both a numeric address and access to its backing storage remain unsupported.

Four additional upstream programs pass checking. Closures can read scalar bindings from different fields in parenthesized or-patterns. Nested byte-array patterns can bind a borrowed tail, and scalar bindings on either side of `@` can be independently mutable. [Local comparisons](../tests/upstream_cases.py) check field order, slice lengths, mutation and inconsistent bindings. These four upstream cases are check-only. Moving non-copy payloads, projecting mutable references and proving coverage across multiple range patterns remain limited.

Five more upstream programs match Rust at runtime. Tetanus supports a first scalar assignment after intervening statements in the declaring block and a first assignment in every arm of selected matches. Shared scalar references extracted from enums retain the original borrow. A copied scalar can outlive the temporary borrow used to read it. Type inference now uses selected later assignments, comparisons and swaps. [Local comparisons](../tests/upstream_cases.py) check early reads, repeated assignments, missing writes, shadowing and mutation during a loan. General control-flow analysis for delayed initialization remains incomplete.

Three more upstream trait-object programs match Rust at runtime. They cover excluding methods that require `Self: Sized`, dispatch with a projected implementation and upcasting to a supertrait whose function pointer accepts any input lifetime. Three more programs pass checking, including generic associated constants and a trait with a `'static` supertrait bound in an async signature. [Local comparisons](../tests/upstream_cases.py) exercise default method predicates, explicit lifetime arguments and a generic `From` implementation used to select an integer constant through `Into`. Static lifetime checks cover selected direct and nested references. General higher-ranked inference and arbitrary constant expressions remain open.

Two more async programs pass checking. Function parameters support nested tuple patterns with `mut`, `ref` and `ref mut`, including bindings that shadow async functions. Tuple fields containing references still require independent lifetime tracking. Explicitly denied `unused_mut` and `unreachable_code` cover selected parameter, local and statement cases. The new runtime match checks `UnwindSafe` bounds on `std::task::Context` and a shared reference to it. This exercises type checking only. When checking for overlapping implementations, Tetanus conservatively treats standard unwind bounds as potentially satisfied, including through recursive associated types. [Async regressions](../tests/async_cases.py) also compare mutations and returned values against Rust.

A program passing returned `FnMut` closures to a generic `Send` consumer now matches Rust at runtime. Two more programs pass checking, covering raw addresses in forwarded callbacks and 96 nested closures. [Callback tests](../tests/iterator_cases.py) check captured state, moves, loan conflicts, wrapper side effects and copied `FnOnce` environments. Direct factory calls support selected non-generic functions returning move closures. Forwarding a closure through a generic wrapper currently requires a single callback parameter and a local result binding. Borrowed captures and captures requiring explicit cleanup remain limited.

Two more programs match Rust at runtime. Immutable local `Rc` and `Arc` handles to supported scalars can now coerce to trait objects and upcast to a supertrait without changing the allocation or strong count. [Trait tests](../tests/trait_cases.py) check dispatch, cloning, dropping, moved handles and invalid downcasts. Reassignment and arbitrary shared payloads remain open.

Tetanus can infer a unique `Into` destination from opaque return bounds, including generic arrays. [Opaque result tests](../tests/opaque_cases.py) check inference and ambiguity. [Array tests](../tests/array_cases.py) cover block-local integer constants, forward references, shadowing, duplicate definitions and cycles.

Closures can mutate a value through nested mutable references, and a struct update can replace an exclusively borrowed field while reading its unborrowed siblings. [Borrow tests](../tests/collections_cases.py) check the resulting values and reject conflicting reads and writes. A third program passes checking for raw reborrows of scalar pointers created from literals. [Pointer tests](../tests/pointer_cases.py) exercise a promoted literal and reject unsafe access outside an unsafe block. Retargeting exclusive aliases and general pointer provenance remain unsupported.

All 65 standalone loop inputs now agree with rustc at check time, and all 50 valid run-pass programs in that topic match at runtime. The two new executions cover labeled and nested `while let` loops over a priority queue and destruction of boxed temporaries in `if` and `while` tests. Tetanus uses Blood’s native `std.BinaryHeap` for supported integers up to 64 bits, booleans, characters and strings. [Collection tests](../tests/collections_cases.py) cover duplicate priorities, sorted extraction, loans from `peek` and drop order. Custom ordering implementations and general temporary lifetime analysis remain incomplete.

Two additional upstream programs match Rust at runtime. One passes tuples through a trait object and casts functions taking a shared trait object to pointers. The other converts an opaque result to a higher-ranked function pointer and invokes it. [Callback tests](../tests/iterator_cases.py) also cover capture rejection, moved values and destructor order. Tetanus lowers `std::hint::black_box` to Blood’s optimizer barrier for native integers, floats and booleans. Other supported values are evaluated once and passed through without an optimizer barrier.

Two more upstream trait programs compile. A return type can promise `Borrow` of a concrete associated type. A call taking `&dyn Trait<T>` can infer `T` from a unique implementation and dispatch an inherited `AsRef` method with a projected target. Both programs also matched Rust when executed separately. Their upstream directive is `check-pass`, so they do not increase the runtime count. [Trait tests](../tests/trait_cases.py) cover opaque string and slice views, mismatched projections, temporary lifetimes and ambiguous implementations. Inference still requires a unique candidate at the coercion site.

Two additional loop programs pass. One moves a value with a destructor and reinitializes it before continuing. The other has an empty entry point and checks an unreachable assignment after a loop without a break. [Local regressions](../tests/upstream_cases.py) compare drop order with Rust and cover reachable immutable writes, missing reinitialization and type errors in unreachable code. This covers direct moves of local values with deferred destructors and no borrowed roots. General path-sensitive move analysis remains incomplete.

Two more upstream programs match Rust at runtime. A loop body can infer unit for `unsafe { std::mem::zeroed() }`, and a named scalar reference can be cast through `*const _` to `*const ()`. This conversion supports passing the unit view without exposing an address. It does not support recovering the original pointer. Zero initialization covers primitive scalars, selected tuples and arrays, and inhabited empty storage. [Memory tests](../tests/memory_cases.py) also compare the length and emptiness of repeated unit arrays, including at `usize::MAX`. The initializer runs once without materializing the array. The upstream large-array program is a build check and stays outside the run-pass count.

The upstream `closure-upvar-trait-caching` program now passes. It creates an unused `inspect` adapter over an optional value. [Iterator tests](../tests/iterator_cases.py) check that constructing the adapter evaluates its source once, that its callback runs only for requested items and that overlapping mutable captures are rejected. Supported uses include direct chains, partially consumed inputs and for loops. Returning a lazy `inspect` adapter and arbitrary storage of the adapter for later use remain unsupported.

Three additional upstream pattern checks pass. A scalar range can use a trait constant declared as `Self` when the subject determines its type. A qualified constant from a generic implementation can be used when the scalar literal is independent of the type parameter. Destructuring a shared reference to a Copy tuple now gives each simple binding a shared reference, including when the field is already a reference. These are compile checks. [Local comparisons](../tests/upstream_cases.py) exercise the code at runtime and check invalid bounds, descending ranges and escaping tuple borrows.

The compiler now resolves associated types in supertrait constraints before checking the implementation. The upstream `assoc-type-in-supertrait` program folds a vector iterator through a generic trait whose key must equal the iterator item. [Trait tests](../tests/trait_cases.py) cover partially consumed iterators, borrowed items, ambiguous projections and incompatible keys. Trait objects must explicitly name inherited types when the parent equality depends on a projection through `Self`.

Methods that return their mutable receiver directly can chain mutations on an owned temporary or a mutable local. The upstream `borrowck-rvalues-mutable` assertions pass. [Memory tests](../tests/memory_cases.py) verify single evaluation, aliasing and rejection of borrows that outlive the temporary. This does not cover arbitrary mutable reference returns. The upstream `issue-63832-await-short-temporary-lifetime-1` checks an immediately awaited method on a temporary. Its main is empty, so a separate [async test](../tests/async_cases.py) runs a chain and compares the output with Rust.

Three additional async trait cases pass. The upstream `async-default-fn-overridden` program dispatches from a default method to the override and matches Rust at runtime. The two `async-example-desugared` checks cover methods returning concrete futures and opaque futures with a `Clone` bound. Their empty entry points do not exercise polling. [Polling tests](../tests/polling_cases.py) drive both forms through two suspensions and verify the resulting output. Support is limited to direct record construction and local drivers. Manual polling requires a no-op waker, an empty `Pending` arm and a `Ready` arm that breaks the loop. A valid program with observable work in the pending arm is still rejected.

The upstream `issue-51446` check and `check-trait-object-bounds-2-ok` execution now pass. Generic wrappers can return records containing a noncapturing closure or function item behind a call trait. Tetanus checks the declared callback signature before specialization and tracks which higher-ranked trait lifetime supplies a function pointer result. [Trait tests](../tests/trait_cases.py) exercise returned callbacks, associated type projections on trait objects and invalid bounds. Captured environments in generic fields and arbitrary higher-ranked projections remain unsupported.

The upstream iterator cases `issue-49556` and `issue-49685` now pass, including execution of the latter. Shared scalar references can pass through identity maps. Tetanus lowers `flat_map` over scalar arrays, vectors, options, integer ranges and supported iterators. [Regression tests](../tests/iterator_cases.py) cover early termination, unused callbacks, nested maps and invalid captures. Arbitrary borrowed outputs and non-Copy move captures remain unsupported.

The upstream `slice-patterns-nested` and `slice-array-infer` checks now pass. Fixed-width patterns can constrain array conversions inside a generic struct constructor and supply the missing length in `[T; _]` or `&[T; _]`. Nested struct bindings cover fixed arrays of scalar copies. [Runtime and rejection tests](../tests/upstream_cases.py) cover distinct owned and borrowed results, explicit `Into` selection, duplicate names, incorrect lengths and refutable patterns.

The upstream `pattern-match-arc-move` program now matches Rust at runtime. Tetanus tracks an `Arc` moved through an option, a pattern binding and a by-value function argument. Borrowed patterns leave the option available. [Regression tests](../tests/upstream_cases.py) check reference counts across extraction, callbacks and scope exits, and reject reuse of moved handles.

The earlier print-before-drop probe now matches Rust on stdout and stderr. When a shared handle is live, the generated code traps on a failed print or unhandled I/O failure. Rust `Result` values remain available to the caller. Panic diagnostics, unwinding, and cleanup across arbitrary branches still need verification.

Two additional closure programs now match Rust at runtime. Tetanus can read scalar values through `Arc`, transfer a handle to a closure and release it on explicit drop or at scope exit. Locally inferred boxed closures use the existing specialized call path. [Regression tests](../tests/upstream_cases.py) compare strong counts after repeated calls, an unused callback and a thread join. They also check moves and shared borrows.

Generic struct fields can now hold noncapturing closures. Calls in the defining function preserve the closure's identity and signature through destructuring and copying. Upstream issue 22864 now matches Rust at runtime. [Local tests](../tests/upstream_cases.py) exercise direct field calls, callback arguments, type inference, conflicting calls and unused bodies. Captured environments in generic fields and calls across function boundaries still need work.

Two additional region tests now match rustc at runtime. Both use a generic record named `Box` and a trait bound that constrains a borrowed integer. Tetanus can infer the integer type through a single-field wrapper passed directly to a generic function in the next statement. It also preserves a shared reference when cloning a field through a `T: Clone` bound on the receiver. The [trait tests](../tests/trait_cases.py) cover tuple fields, concrete cloning and mismatched result types. General inference across statements and full name resolution remain incomplete.

Four more region tests match rustc. Two exercise early-bound trait lifetimes at runtime, including dispatch through a borrowed trait object and a local record named `Box`. Two check recursive enum constructors but have empty entry points. The [trait suite](../tests/trait_cases.py) separately builds and traverses a tree. [Region checks](../tests/regions_cases.py) reject escaping nodes and mismatched child lifetimes, including references to temporary variants in unused generic functions.

The recursive enum implementation supports one lifetime, immutable child links and scalar fields. Blood stores boxed copies of children. Shared subtrees can therefore use more memory, and pointer identity is unsupported.

The upstream `for-loop-while/label_break_value.rs` program now matches Rust at runtime. Labeled blocks accept values from explicit breaks and normal fallthrough. A scalar match guard can exit an enclosing block or run the next arm after a failed guard. [Control-flow tests](../tests/iterator_cases.py) cover these paths, invalid jump targets and borrows escaping the block. Returning exclusive references through a labeled break remains unsupported.

The upstream `impl-trait/question_mark.rs` compile check now passes. Tetanus infers owned opaque payloads in `Result` and `Option` from constructors, branches and explicit returns. It checks `?` conversions against the inferred error type and keeps distinct opaque types separate at call sites. [Opaque return tests](../tests/opaque_cases.py) exercise both outcomes of a conversion and consumption of a returned vector iterator. Borrowed payloads and general inference across generic functions remain incomplete.

Two more trait-object programs match Rust at runtime. Tetanus converts strings into boxed errors with either no marker bounds or both Send and Sync. Inherent methods on trait objects use the full set of bounds, accounting for aliases and duplicates. [Trait tests](../tests/trait_cases.py) cover formatting, moves, borrowed inputs and attempts to add missing bounds. Erased errors store a message. General downcasting and preservation of arbitrary error payloads remain unsupported.

Three more upstream programs match Rust at runtime. These cover jumps out of nested loop expressions, integer inference for an empty vector used in a for loop and writes to a scalar in a loop that may never execute. [Loop tests](../tests/iterator_cases.py) exercise labeled values, jumps from match arms, repeated copies of an option and rejection of potentially uninitialized reads. General path-sensitive initialization remains incomplete.

Two additional upstream compile checks pass for a borrowed field returned through `std::iter::once` and a vector iterator returned through `Option::map_or`. The [iterator tests](../tests/iterator_cases.py) compare single evaluation, cursor exhaustion, explicit drop, borrowed items and empty or populated `Option` and `Result` iterators with rustc. Returned opaque iterators retain their loans until consumed or dropped. The new stored iterators support scalar items and shared scalar references. Arbitrary adapter chains and general non-Copy items remain incomplete.

Two upstream programs now match Rust at runtime for a generic function selected with explicit type arguments and for methods stored in local variables. [Trait tests](../tests/trait_cases.py) also check that copies of a method share the implementation chosen by the first call, generic mappers respect type bounds and unsafe functions cannot serve as safe mappers. Inference remains limited when a method needs a receiver type from a later callback or a function has a mix of explicit and inferred parameters.

Two upstream programs now match Rust at runtime for mutable array callbacks inside `Option::map` and a boxed integer cloned before closure capture. A third passes compilation for a wildcard match that leaves its subject unread. [Collection tests](../tests/collections_cases.py) cover repeated mutable calls, conflicting borrows, chained maps and UTF-8 byte conversions. Mutable arguments require a stable local place. Indexed expressions, temporaries and mutable references returned from these closures remain unsupported.

Two more upstream programs match Rust at runtime. One calls a trait method on a function pointer and the other uses a blanket `FnOnce` implementation for a closure. Two more pass compilation checks for a function item returning an opaque type in a trait obligation and for noncapturing closures passed to an async function. [Trait tests](../tests/trait_cases.py) exercise callback output inference, repeated calls, argument and result mismatches, unsafe functions and static input lifetimes. The new generic closure path handles typed noncapturing closures with owned results. Captures, borrowed results and propagation of I/O requirements through arbitrary trait calls remain incomplete.

An upstream program matching arrays of pairs inside tuples now agrees with Rust at runtime. Two more pass compilation checks for borrowed string keys in `is_sorted_by_key` and matches on diverging calls. [Collection tests](../tests/collections_cases.py) check guarded array suffixes, floating-point patterns, duplicate names, exhaustiveness, sortedness and projection counts. Nested array bindings currently require fixed arrays and scalar copies. Some reference-returning callbacks and nested or-patterns still fail. Borrowed string keys are copied during comparison.

Two more upstream borrow-checker programs match Rust at runtime. One accumulates integers through a boxed field and the other exercises independent moves and loans of fields in nested boxes. [Collection tests](../tests/collections_cases.py) check the written values, disjoint mutable scalar arguments, reborrows, evaluation order, conflicting loans and reuse of moved references. Blood opens the mutable view at the point of use. Some calls that implicitly reborrow a field and read it in a later argument still fail validation.

Two more upstream programs match Rust at runtime. One passes a mutable trait object to a shared method. The other compares integer conversion results containing `TryFromIntError`. [Trait tests](../tests/trait_cases.py) also check mutable methods on borrowed and boxed receivers, argument order, overlapping borrows and moved references. Mutable dispatch copies the payload and writes back the updated value. Rebinding a mutable trait object to another owner remains unsupported, as do indexed loans and loans of payloads with destructors.

Three more upstream programs match Rust at runtime. They index and update boxed arrays, slice through nested shared references and search records by a borrowed string key. [Collection tests](../tests/collections_cases.py) check duplicate keys, insertion positions, empty input, callback counts, evaluation order for boxed writes and rejection of conflicting borrows. Nested lifetime tracking covers direct shared inputs with an explicit inner lifetime. General lifetime inference and mutable subslices through boxes remain open.

Two additional upstream lifetime cases compile. One covers elided lifetimes in function signatures. The other assigns a wrapped higher-ranked function pointer to a more specific destination. [Region tests](../tests/regions_cases.py) reject the reverse assignment and check borrowed receivers in generic methods. [Callback tests](../tests/iterator_cases.py) execute returned functions and calls through record fields. [Trait tests](../tests/trait_cases.py) reject unsatisfied derived `Copy` and `Clone` bounds. The assignment check covers direct parameters with a single tracked callback input lifetime. General nested variance and callable storage with destructors remain open.

Two more upstream programs match Rust at runtime. One calls a trait method on a vector through a shared slice and sums its elements with `Iterator::fold`. The other chooses between references from two vectors and clones the selected value. [Iterator tests](../tests/iterator_cases.py) cover evaluation order, empty ranges, partially consumed iterators, mutable captures, owned strings and lifetime errors in `or_else`. Borrowed fold accumulators and general receiver coercion remain open.

Two upstream compile-only tests now pass for inherited `Index` bounds. One uses an associated output in a default method. The other requires three different index types on the same object. [Trait resolution tests](../tests/resolution_cases.py) execute default methods, dispatch on distinct key types, project array and vector element types, and use `IndexMut` declared before `Index`. Checks on unused generic bodies cover direct indexing with declared keys. Inferred keys and complex expressions still need broader checking.

Two more upstream programs compile. One checks that a function returning a static reference can satisfy a higher-ranked pointer type with a shorter result lifetime. The other creates and drops an async future with three function pointer arguments. Its runtime match covers construction and drop only. [Callback tests](../tests/iterator_cases.py) also execute calls through pointers, distinguish input loans from static results and reject invalid lifetime extensions. Mutable returns, nested reference results and general lifetime constraints on function pointers remain open.

Four additional pattern programs match Rust at runtime. A top-level `name @ pattern` can retain an enum, struct or tuple while matching its fields. Alternatives must bind the same names with consistent types and binding modes. [Pattern tests](../tests/upstream_cases.py) check single evaluation, shadowing, conflicting moves, borrowed fields and equality for Option and Result. Nested whole-value bindings and mutable whole-value bindings in match arms remain incomplete.

Four more upstream programs match at runtime. They exercise generic functions passed as callbacks, local functions, wrappers that return a function item and closures inside parentheses or blocks. [Callback tests](../tests/boxed_cases.py) compare returned functions and borrowed arguments with Rust. Copies of a generic function binding share one inferred type. Inference across arbitrary control flow and general higher-ranked callback bounds remain incomplete.

Five more upstream programs match at runtime. They cover arithmetic supertraits, compound assignments, trait objects with multiple `PartialEq` implementations, recursive `Send` bounds and integer inference through nested records. A sixth program checks an `AddAssign` implementation at compile time. [Trait resolution tests](../tests/resolution_cases.py) cover associated outputs, operator side effects and invalid implementations. Operator selection still has gaps for complex places, overlapping generic implementations and inference across multiple statements.

Six additional upstream programs match at runtime. They cover signed and mixed-width shifts, enum discriminants, integer operator methods, float casts and block-scoped statics. [Numeric tests](../tests/units_cases.py) compare negative and oversized counts, compound assignment, and saturation at the limits of 128-bit integers. The upstream float test checks compilation and execution without printing the converted values. The numeric tests also compare the values with Rust. General constant evaluation and implicit format captures of renamed local items remain incomplete.

Three more upstream programs compile. One checks recursive calls with annotated return types and another checks equivalent lifetimes in hidden types. The third matches at runtime when a function returns its own function item. [Opaque result tests](../tests/opaque_cases.py) check layout, copying, callback invocation, composite annotations and invalid lifetime captures. Stored callbacks support scalar and shared scalar inputs with scalar results. Borrowed callback results and general inference of hidden types remain open.

Three more upstream programs match at runtime. They cover vector macro evaluation, absolute standard library paths and consuming iterators over borrowed values. [Lifetime tests](../tests/lifetime_cases.py) check vectors and fixed arrays of shared scalar references, boxed slice conversion, references retained by a push and references extracted by a pop. Blood stores scalar copies. Tetanus tracks their owners and conservatively combines element lifetimes. This can keep a borrow active longer than Rust requires. Mutable reference arrays and general aliasing remain open.

Two additional upstream programs match at runtime. They destructure fixed arrays in function parameters, including generic arithmetic and selecting a record with a destructor. [Array tests](../tests/array_cases.py) compare destructor output, borrowed parameters, rest bindings and string lifetimes. The compiler checks generic array lengths and borrowed moves before specialization. For records with destructors, array parameters currently require scalar fields and a separate owned binding for each element. General partial moves and cleanup across arbitrary control flow remain open.

Three more upstream programs match at runtime. They exercise unit struct patterns behind references, borrowed arrays of boxed tuples and indexing a borrowed slice through `Option::as_ref`. [Lifetime tests](../tests/lifetime_cases.py) cover repeated unwrapping, temporary strings and mutation while a loan is live. Tetanus can store a copy of the referent in Blood. This does not establish pointer identity. Borrowed payloads with custom destructors and constant indexing through nested slice references remain unsupported.

Three additional upstream programs compile. Two match at runtime, covering a mutable field passed as a shared slice and an option restored after moving its payload. The third checks disjoint closure captures in tuple patterns under Rust 2024. [Callback tests](../tests/iterator_cases.py) exercise independent field updates, overlapping loans and consuming a captured option. Mutable field patterns currently support flat, irrefutable tuples and records. Option restoration requires a direct first assignment in the payload arm. More general control flow and nested enum patterns remain open.

Three additional upstream programs compile with denied lints. Two check async signatures and visibility. The third matches at runtime using character constants as range endpoints. [Lint comparisons](../tests/loans_cases.py) cover lifetime uses in free functions, public types with derived Debug, and unused functions in flat crates. Dead code analysis follows names across free functions, constants and statics. It does not resolve all shadowing patterns, fields or module exports. [Range comparisons](../tests/resolution_cases.py) cover integer and character constants initialized by literals, including reversed bounds.

Three more upstream programs match at runtime. They exercise a one-element repeat of a boxed value, repeated nested arrays and a first assignment followed by an unconditional loop exit. [Array tests](../tests/array_cases.py) check evaluation and destructor order at lengths zero and one. [Borrow tests](../tests/borrow_cases.py) check moves, temporary strings and initialization across branches. Repeated string slices use owned Blood copies, so generated code grows with the array length. Moving a named record with a destructor into a singleton array currently supports plain scalar fields.

Four more upstream programs match at runtime with borrowed constants, byte strings and guarded slice patterns. [Array tests](../tests/array_cases.py) cover slice aliases, constant indexing, empty byte strings, failed guards and type mismatches between fixed arrays and slices. These checks cover scalar elements. They do not establish address identity or general constant evaluation.

Seven more upstream loop programs compile and match at runtime, one with an empty entry point. They cover diverging loops, `break` in call arguments, a mutable reference pattern over `iter::once`, borrowed pairs and resuming a map iterator. [Iterator tests](../tests/iterator_cases.py) check the values after resumption, loan conflicts and reuse after a move. Map iteration order can differ from Rust. These comparisons use order-independent sums. Reinitializing a moved value only on paths that repeat a loop remains unsupported in some cases.

Two more upstream async programs pass compilation checks for conversions to boxed trait objects and slices. [Async tests](../tests/async_cases.py) compare polling and dropping futures that return a boxed value or a static slice of strings. [Lifetime tests](../tests/lifetime_cases.py) check early returns, branches with different array lengths, shared views of mutable slices and invalid references to temporary arrays. Static slice results use owned Blood vectors, which can allocate and copy elements on return. This representation does not guarantee Rust pointer identity.

Five more upstream cases compile. Four match at runtime, including a generic vector mapping method, two programs that map over `None` and one with an empty entry point. The fifth checks a record with an optional borrowed field. [Lifetime tests](../tests/lifetime_cases.py) exercise `Some` with scalar references, `|&x|` copies and `|&ref x|` reborrows. They check the loan after mapping and reject invalid returns and escapes through captured variables. General closure lifetime inference and borrowed payloads beyond the supported types remain open.

One additional upstream program runs with `impl IntoIterator<Item = impl Display>` across seven array and vector inputs. [Opaque type tests](../tests/opaque_cases.py) cover multiple item bounds, integer ranges, borrowed array iterators and the distinction between a promoted literal and a local array for `Item = &'static i32`. Nested opaque item bounds with explicit lifetimes remain unsupported.

A match or let-else pattern on a dereferenced mutable slice can bind its head and tail and reverse the tail in place. The array tests compare the original array after mutation and reject reversal while a shared reference into the tail is live. Returning these loans together inside an option remains unsupported.

Two upstream borrow checks now accept disjoint array and slice patterns. [Array tests](../tests/array_cases.py) exercise writes through scalar elements and rest bindings, overlapping loans, shadowing and read-only match guards. Preserving the source of a reborrow also unlocks one upstream region program with an empty entry point. A separate [lifetime test](../tests/lifetime_cases.py) calls the function and reads its result.

Seven additional upstream region programs match at runtime. The compiler infers numeric element types from direct calls borrowing a box, vector or fixed array. A borrowed vector can supply a shared slice argument, including when the callee infers the element type. [Lifetime tests](../tests/lifetime_cases.py) check that the owner stays borrowed through the last use, that a returned view cannot escape a local vector and that borrowing a temporary directly in a binding differs from passing it through a function. More complex lifetime and control flow constraints remain open.

Five more upstream closure programs compile, including three checked at runtime. A match or fixed array can select among named functions and noncapturing closures using a native Blood function pointer. The current implementation requires scalar inputs and outputs and functions without Blood effects. If any candidate is unsafe, calling the selected function requires an unsafe context. Inlined closure bodies use the safety context at their definition. [Callback tests](../tests/iterator_cases.py) cover selection order, signatures, captures, discarded closures and unsafe calls.

Three upstream trait upcasting programs now pass compilation checks. These cases cover `Deref` implementations with a trait object target. Warning parity remains unmeasured. One additional upstream program matches at runtime when a loop returns a boxed trait object borrowing from its input. [Trait tests](../tests/trait_cases.py) compare explicit and implicit dereferencing, method priority, attempted mutation of the borrowed owner, and rejection of a boxed reference to a local. The compiler still treats loops with nested breaks conservatively.

Four more upstream programs match at runtime. They cover signed range conditions, integer limits in tuple patterns, full-domain integer and character bindings, and overlapping patterns with guards. The last program also matches a one-element array of enums with scalar payload bindings. [Paired tests](../tests/upstream_cases.py) check evaluation counts in `if let` and `while let`, guard retries, reversed ranges and incomplete coverage in ordinary `let` bindings. Guards with side effects on range alternatives are supported at the start of a match. Later arms still require a guard Blood accepts as read-only.

Five additional upstream async programs and one closure program pass compilation checks. A seventh program matches at runtime when a closure updates records from a local and a field. [Async tests](../tests/async_cases.py) exercise nested functions, nested implementations, unit keys, derived defaults and evaluation order. They check that dropping an unpolled future skips its body. [Collection tests](../tests/collections_cases.py) check that copying string slices into Blood storage preserves Rust lifetime restrictions. Temporary struct update bases with custom destructors remain unsupported.

Five more upstream programs match at runtime. A sixth passes compile checks for disjoint borrows of boxed fields. [Boxed callback tests](../tests/boxed_cases.py) cover conversion from `Fn` to `FnMut` and `FnOnce`, stateful calls through a boxed record, and rejection of stronger auto traits or lifetimes. Boxed closures still require owned captures for nonempty environments. Assignment to nested fields through a mutable box now evaluates the right side before borrowing the destination.

Four additional upstream `impl Trait` programs pass compile checks. [Opaque type tests](../tests/opaque_cases.py) cover conditional and recursive returns, const arguments alongside anonymous type parameters, and shared references passed through generic identity functions. Branch inference still rejects records when it cannot establish a shared lifetime for the hidden result. These four upstream cases are compile-only.

Five more upstream programs exercise trait arguments, default methods, blanket implementations and generic aliases. [Trait resolution tests](../tests/resolution_cases.py) check that two parameters with the same concrete type retain distinct bounds, that nested default calls retain the selected trait arguments and that an explicit trait argument must match the implementation even when the method has its own type parameters.

Three additional upstream programs match at runtime and one more passes compilation checks. [Lifetime tests](../tests/lifetime_cases.py) cover shared `ref` bindings in closure parameters and borrowed tuple structs, reborrows of slices and rejection of references escaping a callback. [Record pattern tests](../tests/borrow_cases.py) distinguish writes to a borrowed field from writes to its siblings. These changes do not cover general `ref mut` patterns.

Six more upstream programs match at runtime. Integer literals can take their type from a later generic call, a callback signature or a typed assignment involving negation. [Regression tests](../tests/upstream_cases.py) cover signed limits, conflicting suffixes and nested type arguments. A [boxed `FnMut`](../tests/boxed_cases.py) returned by a function can be called immediately. The factory runs once, before its callback arguments.

[`Iterator::for_each`](../tests/iterator_cases.py) now works with ranges, common adapter chains, stored iterators and selected functions returning `impl Iterator`. The callback can update borrowed variables or keep its own moved state between calls. Two additional upstream closure programs pass compilation checks. Local execution tests compare the remaining items after `next()` and check that empty ranges skip the callback.

Trait methods and generic argument bounds can now determine the integer type in nested `Some` expressions and `vec!` lists. Two additional upstream programs match at runtime, including recursive trait dispatch through `Option`. Unwrapping a borrowed `Option` or `Result` copies the value when Rust permits it. The [borrow checks](../tests/borrow_cases.py) also verify rejection of a move out of a shared `Option<String>`.

Matching a string slice borrowed from a `String` now preserves the owner through a catch-all binding. [Lifetime tests](../tests/lifetime_cases.py) cover views into fields, mutations during a borrow and attempts to return a view into a dropped value. Numeric literals can take their type from a borrowed argument or field, and [trait selection](../tests/resolution_cases.py) distinguishes integer and floating-point candidates. Six additional upstream programs match at runtime and three more pass compilation checks.

Trait implementations can specify concrete return types for selected declarations such as `impl Display` and `Box<impl Sized>`. The [opaque type tests](../tests/opaque_cases.py) check bounds, wrapper types, generic callers and implementation order. Five additional upstream `impl Trait` cases validate. An additional closure case with `#[expect(dead_code)]` matches Rust at runtime. Tetanus parses simple lint expectations without checking whether each lint fired. General nested opaque type inference and lifetime capture remain incomplete.

Methods with shared or owned receivers can take a callback and infer a result inside `Option` or `Vec`. Three more upstream programs now exercise generic mapping, chained callbacks and iteration over vectors and slices. A fourth constructs and drops a future without polling it. The [method tests](../tests/trait_cases.py) also check short-circuiting, mutation of captured state and conflicting borrows. Mutable receivers, multiple independent callbacks and general higher-ranked lifetime inference remain open.

Generic structs can store associated types such as `T::Item` and `<T as Source>::Item`. The compiler resolves these fields for each concrete implementation, including inside generic wrappers. [Differential tests](../tests/trait_cases.py) cover multiple implementations, patterns, destructor order, conflicting bounds and missing trait requirements. Of the two upstream runtime matches added with that change, one checks that a copied record keeps its original field value. The other has an empty entry point and provides no runtime evidence about its generic function.

All five standalone `impl-trait/in-ctfe` cases now compile. These are compile checks. Three [local runtime comparisons](../tests/upstream_cases.py) exercise associated constants, array lengths, enum discriminants, promoted integer expressions, function pointer result layouts and exhaustive matches. Constant evaluation supports single-expression scalar calls with checked `usize` arithmetic. General control flow and arbitrary Rust constant functions remain open.

[Local tests](../tests/upstream_cases.py) check that discarded closures constrain types without executing, including an empty vector whose element type comes from a closure. They also cover capture conflicts, moves in loops and invariant lifetimes in opaque cell results. Discarding closures that own non-Copy captures still requires destructor support.

## Performance at 810 valid programs

Commit `e370531` passed all seven targets on the Apple M4. Fresh builds took 10.96% less time than 0.6 and 2.25× as long as rustc 1.94.1. With a warm toolchain cache, Tetanus builds used 1.911× the CPU time and 1.435× the peak memory of rustc. Cold builds took 5.668× the wall time, 6.202× the CPU time and 2.386× the peak memory. These are geometric means across the five checked-release workloads. No build reused a project cache.

All five workloads produced byte-identical Blood source and native executables compared with the [800-program measurement](#performance-at-800-valid-programs). Each Tetanus executable linked only macOS libSystem. Recheck the thresholds with `python3 benchmarks/targets.py benchmarks/810-results --require-complete`.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9066× | 2.5776× | 0.9365× | 0.9878× | 0.9716× | 0.9600× | 0.3451× |
| collatz | 0.9096× | 2.5088× | 0.9447× | 1.0147× | 1.0154× | 0.9400× | 0.3451× |
| recursion | 0.9066× | 2.6356× | 0.9370× | 0.7825× | 0.7815× | 0.9400× | 0.3452× |
| sieve | 0.8613× | 2.0907× | 0.9033× | 0.9961× | 0.9944× | 0.9947× | 0.3455× |
| strings | 0.8691× | 1.6183× | 0.9089× | 0.3816× | 0.3745× | 0.9515× | 0.3817× |
| Geometric mean | 0.8904× | 2.2500× | 0.9260× | 0.7850× | 0.7791× | 0.9570× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The original 0.6 driver re-prepared its installation store. All query records matched the archived store. The installation identity, preparation process ID and scratch paths differ. The 0.6 comparisons use twelve rounds of the [interleaved control](../benchmarks/810-results/seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](../benchmarks/810-results/samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

### Timing variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 61.24 (60.08–63.59) | 387.00 (386.38–388.51) | 61.38 (60.16–63.53) | 158.21 (155.78–160.52) | 1.20 (1.18–1.24) | 1.19 (1.17–1.23) |
| collatz | 61.38 (61.01–61.83) | 379.84 (378.72–380.55) | 60.23 (60.11–60.49) | 151.11 (150.26–152.62) | 69.62 (68.91–72.25) | 70.64 (69.70–73.05) |
| recursion | 58.98 (58.71–59.47) | 387.41 (384.41–388.85) | 59.06 (58.31–59.72) | 155.67 (154.39–157.25) | 85.88 (84.27–86.59) | 67.20 (66.90–67.83) |
| sieve | 67.03 (66.89–67.63) | 376.97 (374.91–380.60) | 67.82 (67.09–68.37) | 141.78 (140.36–143.31) | 35.21 (34.84–35.57) | 35.08 (34.55–35.73) |
| strings | 94.22 (92.46–96.13) | 381.63 (378.23–384.81) | 93.89 (92.93–95.36) | 151.94 (150.86–153.24) | 35.65 (35.41–35.88) | 13.60 (13.45–13.71) |

### CPU, memory and executable size

Each cell gives Rust followed by Tetanus. CPU is user plus system time in milliseconds. RSS is peak resident memory in MiB. Sizes are unstripped KiB. The builds use a warm toolchain cache and fresh project directories.

| Workload | Build CPU | Build RSS | Run CPU | Run RSS | Binary |
| --- | ---: | ---: | ---: | ---: | ---: |
| functions | 104.55 / 222.01 | 85.88 / 131.34 | 0.86 / 0.84 | 1.56 / 1.50 | 431.1 / 148.8 |
| collatz | 99.80 / 208.99 | 89.66 / 129.12 | 69.09 / 70.15 | 1.56 / 1.47 | 431.0 / 148.7 |
| recursion | 101.74 / 213.33 | 85.42 / 128.53 | 85.42 / 66.75 | 1.56 / 1.47 | 430.8 / 148.7 |
| sieve | 114.10 / 198.77 | 95.27 / 127.70 | 34.55 / 34.36 | 17.58 / 17.48 | 430.8 / 148.8 |
| strings | 141.38 / 222.04 | 100.22 / 137.08 | 35.26 / 13.21 | 1.61 / 1.53 | 432.1 / 164.9 |

### Blood compilation stages

The prepared installation store reduced fresh build time by 27.35% compared with disabling it in the same compiler. The [stage profile](../benchmarks/810-results/blood-stages.json) isolates Blood using identical generated input and alternating installation stores. Six measured rounds per store followed two warmups. Each build produced the expected output and the same executable as the control. Values below are geometric means of workload medians in milliseconds.

| Blood stage | 0.6 store | Current store |
| --- | ---: | ---: |
| stage | 12.92 | 13.04 |
| check | 45.51 | 20.63 |
| emit | 29.22 | 26.85 |
| link | 27.99 | 27.58 |
| dispatch | 18.44 | 19.02 |
| close | 8.54 | 22.33 |
| wall | 156.84 | 140.71 |

Checking saved about 25 ms, while closing the build took about 14 ms longer. The next optimization to investigate is reducing work during Blood's close stage while retaining the prepared queries. Blood rejected an experimental read-only store because the fresh project differed from the stored checkout. The measured builds used the normal writable store.

## Performance at 800 valid programs

The five checked-release workloads emitted the same Blood source as the [previous measurement](#performance-with-integer-formatting-prepared). Relative to rustc, cold builds took 5.611× the wall time. Fresh builds with a warm toolchain cache used 1.918× the CPU time and 1.434× the peak memory. These ratios are geometric means. No build reused a project cache. Recheck with `python3 benchmarks/targets.py benchmarks/800-results --require-complete`.

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9197× | 2.5680× | 0.9373× | 1.0019× | 0.9977× | 0.9600× | 0.3451× |
| collatz | 0.9090× | 2.4403× | 0.9365× | 1.0114× | 1.0122× | 0.9400× | 0.3451× |
| recursion | 0.9125× | 2.5968× | 0.9379× | 0.7824× | 0.7811× | 0.9400× | 0.3452× |
| sieve | 0.8503× | 2.1164× | 0.9032× | 1.0004× | 0.9986× | 0.9947× | 0.3455× |
| strings | 0.8825× | 1.6111× | 0.9089× | 0.3758× | 0.3698× | 0.9515× | 0.3817× |
| Geometric mean | 0.8944× | 2.2327× | 0.9246× | 0.7850× | 0.7814× | 0.9570× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The original 0.6 driver re-prepared its installation store. All query records matched the archived store. The installation identity, preparation process ID and scratch paths differ. The 0.6 comparisons use twelve rounds of the [interleaved control](../benchmarks/800-results/seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](../benchmarks/800-results/samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

### Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 63.61 (62.96–64.96) | 398.50 (391.22–470.39) | 61.90 (60.60–64.63) | 158.97 (156.89–168.20) | 1.20 (1.16–1.25) | 1.21 (1.17–1.26) |
| collatz | 62.50 (61.39–64.21) | 388.11 (383.00–397.42) | 62.33 (61.01–64.07) | 152.09 (150.85–153.72) | 71.82 (71.21–72.41) | 72.64 (72.15–72.94) |
| recursion | 59.81 (58.78–60.28) | 386.14 (384.74–387.38) | 58.73 (58.04–60.94) | 152.50 (151.31–154.42) | 86.73 (85.05–88.89) | 67.86 (67.47–68.62) |
| sieve | 67.10 (66.35–68.08) | 369.64 (368.39–371.10) | 68.22 (66.72–70.04) | 144.37 (143.45–145.83) | 34.15 (33.83–34.65) | 34.16 (33.77–34.55) |
| strings | 94.35 (93.46–95.29) | 379.25 (378.21–384.38) | 94.69 (93.21–95.29) | 152.56 (151.58–153.43) | 36.04 (35.63–36.40) | 13.54 (13.33–13.77) |

## Performance with integer formatting prepared

The installation program now formats signed and unsigned integers so Blood can reuse standard library queries during fresh builds. It receives no project data. Fresh builds took 11.27% less time than 0.6 by geometric mean. All five workloads generated the same Blood source and byte-identical binaries as [the previous run](#performance-at-793-valid-programs). Fresh builds used 1.917× the CPU time and 1.433× the peak memory of rustc by geometric mean. Recheck with `python3 benchmarks/targets.py benchmarks/793-format-results --require-complete`.

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9353× | 2.6666× | 0.9388× | 0.9920× | 0.9877× | 0.9600× | 0.3451× |
| collatz | 0.9068× | 2.5321× | 0.9386× | 0.9965× | 0.9964× | 0.9400× | 0.3451× |
| recursion | 0.8921× | 2.6228× | 0.9388× | 0.7982× | 0.7976× | 0.9400× | 0.3452× |
| sieve | 0.8402× | 2.1859× | 0.9006× | 0.9990× | 0.9998× | 0.9947× | 0.3455× |
| strings | 0.8653× | 1.6128× | 0.9093× | 0.3759× | 0.3693× | 0.9515× | 0.3817× |
| Geometric mean | 0.8873× | 2.2860× | 0.9251× | 0.7841× | 0.7806× | 0.9570× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The original 0.6 driver re-prepared its installation store. All query records matched the archived store. The installation identity, preparation process ID and scratch paths differ. The 0.6 comparisons use twelve rounds of the [interleaved control](../benchmarks/793-format-results/seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](../benchmarks/793-format-results/samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

### Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 61.17 (59.83–172.12) | 427.36 (419.60–432.91) | 60.71 (59.88–62.91) | 161.88 (160.81–165.21) | 1.16 (1.14–1.20) | 1.15 (1.11–1.20) |
| collatz | 61.01 (58.96–75.60) | 391.97 (391.45–392.68) | 61.13 (59.58–61.95) | 154.80 (151.78–156.55) | 70.15 (68.83–72.40) | 69.91 (68.90–73.18) |
| recursion | 57.49 (56.44–59.67) | 403.36 (399.43–408.05) | 58.56 (57.57–59.60) | 153.60 (151.89–156.74) | 84.90 (83.69–86.95) | 67.76 (67.24–68.99) |
| sieve | 71.93 (70.34–86.42) | 426.75 (409.14–441.08) | 68.85 (66.51–72.17) | 150.49 (143.32–164.16) | 34.77 (34.47–37.08) | 34.73 (34.29–35.21) |
| strings | 100.40 (96.81–112.98) | 426.94 (419.46–429.99) | 94.47 (92.61–96.23) | 152.36 (151.79–155.00) | 35.70 (35.44–36.05) | 13.42 (13.25–13.66) |

### CPU, memory and size

Each pair shows Rust first and Tetanus second. CPU time is median user plus system time. Memory is median peak RSS. Sizes are unstripped.

| Workload | Build CPU (ms) | Build RSS (MiB) | Run CPU (ms) | Run RSS (MiB) | Binary (KiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| functions | 102.26 / 217.72 | 85.88 / 131.44 | 0.85 / 0.84 | 1.56 / 1.50 | 431.1 / 148.8 |
| collatz | 106.57 / 213.07 | 89.66 / 128.88 | 69.70 / 69.45 | 1.56 / 1.47 | 431.0 / 148.7 |
| recursion | 101.33 / 214.85 | 85.45 / 128.62 | 84.40 / 67.32 | 1.56 / 1.47 | 430.8 / 148.7 |
| sieve | 117.68 / 207.11 | 95.27 / 126.99 | 34.10 / 34.09 | 17.58 / 17.48 | 430.8 / 148.8 |
| strings | 136.71 / 222.66 | 100.23 / 136.98 | 35.32 / 13.05 | 1.61 / 1.53 | 432.1 / 164.9 |

## Performance at 793 valid programs

All five workloads generated identical Blood source to the 777-program compiler. Fresh builds used 1.881× the CPU time and 1.432× the peak memory of rustc by geometric mean. Recheck with `python3 benchmarks/targets.py benchmarks/793-results --require-complete`.

Fresh builds took 9.77% less time than 0.6, missing the 10% target by 0.23 percentage points. All other performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9126× | 2.7008× | 0.9384× | 0.9543× | 0.9518× | 0.9600× | 0.3451× |
| collatz | 0.9652× | 2.4995× | 0.9351× | 1.0097× | 1.0098× | 0.9400× | 0.3451× |
| recursion | 0.9151× | 2.7137× | 0.9359× | 0.7855× | 0.7852× | 0.9400× | 0.3452× |
| sieve | 0.8713× | 2.1063× | 0.9008× | 0.9906× | 0.9919× | 0.9947× | 0.3455× |
| strings | 0.8515× | 1.6403× | 0.9090× | 0.3795× | 0.3724× | 0.9515× | 0.3817× |
| Geometric mean | 0.9023× | 2.2923× | 0.9237× | 0.7777× | 0.7746× | 0.9570× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The original 0.6 driver re-prepared its installation store. All query records matched the archived store. The installation identity, preparation process ID and scratch paths differ. The 0.6 comparisons use twelve rounds of the [interleaved control](../benchmarks/793-results/seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](../benchmarks/793-results/samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

### Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 62.52 (61.34–63.38) | 422.27 (418.74–424.27) | 62.04 (60.65–65.26) | 167.55 (161.32–172.32) | 1.25 (1.18–1.40) | 1.19 (1.18–1.33) |
| collatz | 70.35 (67.66–77.11) | 423.31 (406.83–441.79) | 64.88 (64.05–67.21) | 162.17 (160.16–164.68) | 72.03 (71.05–72.70) | 72.73 (71.92–73.53) |
| recursion | 58.81 (58.29–60.18) | 433.42 (423.64–450.58) | 61.18 (59.87–63.38) | 166.01 (156.89–174.45) | 86.53 (85.50–87.18) | 67.97 (67.59–69.62) |
| sieve | 74.39 (70.43–90.01) | 425.37 (417.43–433.84) | 70.49 (67.26–73.87) | 148.48 (146.52–157.67) | 35.74 (35.04–36.51) | 35.40 (34.67–35.85) |
| strings | 99.26 (97.53–109.63) | 430.24 (426.30–433.95) | 101.09 (97.91–102.54) | 165.82 (161.32–168.31) | 36.05 (35.71–36.27) | 13.68 (13.42–13.78) |

### CPU, memory and size

Each pair shows Rust first and Tetanus second. CPU time is median user plus system time. Memory is median peak RSS. Sizes are unstripped.

| Workload | Build CPU (ms) | Build RSS (MiB) | Run CPU (ms) | Run RSS (MiB) | Binary (KiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| functions | 104.89 / 223.27 | 85.86 / 131.21 | 0.92 / 0.88 | 1.56 / 1.50 | 431.1 / 148.8 |
| collatz | 117.60 / 224.33 | 89.71 / 128.91 | 71.58 / 72.28 | 1.56 / 1.47 | 431.0 / 148.7 |
| recursion | 110.92 / 219.81 | 85.45 / 128.32 | 86.03 / 67.55 | 1.56 / 1.47 | 430.8 / 148.7 |
| sieve | 113.30 / 211.51 | 95.25 / 127.42 | 35.04 / 34.75 | 17.58 / 17.48 | 430.8 / 148.8 |
| strings | 149.46 / 234.39 | 100.22 / 136.94 | 35.63 / 13.27 | 1.61 / 1.53 | 432.1 / 164.9 |

## Performance at 777 valid programs

All five workloads produced the same Blood source as the 765-program compiler. Fresh builds used 1.937× the CPU time and 1.432× the peak memory of rustc by geometric mean. Preparing Blood’s empty-project store at installation reduced fresh build time by 26.9% compared with disabling it. Recheck with `python3 benchmarks/targets.py benchmarks/777-results --require-complete`.

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9072× | 2.5465× | 0.9400× | 0.9682× | 0.9842× | 0.9600× | 0.3451× |
| collatz | 0.9013× | 2.5168× | 0.9372× | 1.0121× | 1.0121× | 0.9400× | 0.3451× |
| recursion | 0.9240× | 2.6761× | 0.9362× | 0.7980× | 0.7961× | 0.9400× | 0.3452× |
| sieve | 0.8581× | 2.1180× | 0.9023× | 0.9977× | 0.9974× | 0.9947× | 0.3455× |
| strings | 0.8647× | 1.6121× | 0.9091× | 0.3805× | 0.3728× | 0.9515× | 0.3817× |
| Geometric mean | 0.8907× | 2.2569× | 0.9248× | 0.7843× | 0.7833× | 0.9570× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The original 0.6 driver re-prepared its installation store. All query records matched the archived store. The installation identity, preparation process ID and scratch paths differ. The 0.6 comparisons use twelve rounds of the [interleaved control](../benchmarks/777-results/seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](../benchmarks/777-results/samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

### Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 63.04 (60.81–67.41) | 395.40 (390.81–401.93) | 63.23 (62.52–64.93) | 161.02 (159.49–162.76) | 1.28 (1.23–1.32) | 1.24 (1.22–1.30) |
| collatz | 62.96 (62.61–63.45) | 391.95 (389.51–393.63) | 64.22 (63.77–68.07) | 161.63 (158.93–167.93) | 72.94 (72.64–73.06) | 73.83 (73.57–74.07) |
| recursion | 60.32 (59.64–61.77) | 397.34 (393.88–403.16) | 61.73 (59.16–65.45) | 165.21 (156.00–168.69) | 88.95 (86.83–91.70) | 70.98 (69.43–73.41) |
| sieve | 69.43 (69.02–69.92) | 387.55 (383.12–393.30) | 69.56 (68.75–71.13) | 147.33 (145.95–148.59) | 35.74 (35.31–37.13) | 35.65 (34.99–37.36) |
| strings | 96.15 (95.36–96.99) | 393.68 (389.44–399.58) | 98.40 (96.35–99.36) | 158.63 (157.21–161.32) | 37.13 (36.70–37.52) | 14.13 (13.79–14.31) |

### CPU, memory and size

Each pair shows Rust first and Tetanus second. CPU time is median user plus system time. Memory is median peak RSS. Sizes are unstripped.

| Workload | Build CPU (ms) | Build RSS (MiB) | Run CPU (ms) | Run RSS (MiB) | Binary (KiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| functions | 112.82 / 223.07 | 85.99 / 131.72 | 0.92 / 0.91 | 1.56 / 1.50 | 431.1 / 148.8 |
| collatz | 109.22 / 229.71 | 89.70 / 128.94 | 72.41 / 73.29 | 1.56 / 1.47 | 431.0 / 148.7 |
| recursion | 106.63 / 233.05 | 85.52 / 128.19 | 88.51 / 70.46 | 1.56 / 1.47 | 430.8 / 148.7 |
| sieve | 113.75 / 210.62 | 95.43 / 127.56 | 35.11 / 35.02 | 17.58 / 17.48 | 430.8 / 148.8 |
| strings | 146.66 / 237.69 | 100.26 / 136.91 | 36.65 / 13.66 | 1.61 / 1.53 | 432.1 / 164.9 |

## Performance at 765 valid programs

All five workloads produced the same Blood source as the 748-program compiler. Fresh builds used 1.944× the CPU time and 1.432× the peak memory of rustc by geometric mean. Preparing Blood’s empty-project store at installation reduced fresh build time by 26.4% compared with disabling it. Recheck with `python3 benchmarks/targets.py benchmarks/765-results --require-complete`.

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9156× | 2.6072× | 0.9414× | 0.9917× | 0.9916× | 0.9600× | 0.3451× |
| collatz | 0.9216× | 2.4497× | 0.9360× | 1.0123× | 1.0105× | 0.9400× | 0.3451× |
| recursion | 0.8823× | 2.6267× | 0.9352× | 0.8006× | 0.7989× | 0.9400× | 0.3452× |
| sieve | 0.8584× | 2.1482× | 0.8976× | 0.9831× | 0.9828× | 0.9947× | 0.3455× |
| strings | 0.8879× | 1.6900× | 0.9066× | 0.3864× | 0.3785× | 0.9515× | 0.3817× |
| Geometric mean | 0.8929× | 2.2748× | 0.9232× | 0.7888× | 0.7848× | 0.9570× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The original 0.6 driver re-prepared its installation store. All query records matched the archived store. The installation identity, preparation process ID and scratch paths differ. The 0.6 comparisons use twelve rounds of the [interleaved control](../benchmarks/765-results/seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](../benchmarks/765-results/samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

### Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 61.32 (60.76–61.75) | 401.31 (395.83–406.35) | 60.15 (58.66–60.83) | 156.82 (156.19–157.35) | 1.17 (1.15–1.21) | 1.16 (1.13–1.27) |
| collatz | 60.69 (60.25–61.19) | 374.30 (372.59–379.31) | 64.32 (61.76–65.13) | 157.56 (157.00–162.23) | 72.09 (71.02–72.86) | 72.98 (72.18–73.57) |
| recursion | 61.20 (60.21–63.46) | 406.44 (399.88–411.81) | 57.87 (57.03–60.89) | 152.00 (151.80–153.43) | 85.87 (85.24–89.46) | 68.75 (68.01–69.98) |
| sieve | 67.50 (66.96–68.60) | 380.82 (377.63–388.75) | 67.64 (66.34–70.76) | 145.30 (144.76–151.22) | 34.31 (33.86–34.54) | 33.73 (33.49–33.97) |
| strings | 95.66 (95.22–96.95) | 401.78 (388.28–415.54) | 93.45 (93.04–98.52) | 157.93 (155.13–163.94) | 36.28 (35.92–37.63) | 14.02 (13.81–14.37) |

### CPU, memory and size

Each pair shows Rust first and Tetanus second. CPU time is median user plus system time. Memory is median peak RSS. Sizes are unstripped.

| Workload | Build CPU (ms) | Build RSS (MiB) | Run CPU (ms) | Run RSS (MiB) | Binary (KiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| functions | 103.14 / 219.72 | 85.86 / 131.59 | 0.84 / 0.83 | 1.56 / 1.50 | 431.1 / 148.8 |
| collatz | 102.68 / 215.25 | 89.68 / 128.52 | 71.57 / 72.32 | 1.56 / 1.47 | 431.0 / 148.7 |
| recursion | 102.80 / 212.65 | 85.44 / 128.12 | 85.37 / 68.20 | 1.56 / 1.47 | 430.8 / 148.7 |
| sieve | 114.51 / 211.79 | 95.23 / 127.42 | 33.67 / 33.09 | 17.58 / 17.48 | 430.8 / 148.8 |
| strings | 140.39 / 228.18 | 100.22 / 136.96 | 35.84 / 13.57 | 1.61 / 1.53 | 432.1 / 164.9 |

## Performance at 748 valid programs

Compiler `fd2e457` produced the same Blood source as the 737-program compiler for all five checked-release workloads. Fresh builds used 1.913× the CPU time and 1.432× the peak memory of rustc by geometric mean. Preparing Blood’s empty-project store at installation reduced fresh build time by 27.2% compared with disabling it on the same compiler. All three build modes in the control produced identical binaries for each workload. Recheck with `python3 benchmarks/targets.py benchmarks/748-results --require-complete`.

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9223× | 2.7092× | 0.9381× | 0.9943× | 0.9710× | 0.9600× | 0.3451× |
| collatz | 0.9081× | 2.5259× | 0.9363× | 1.0112× | 1.0121× | 0.9400× | 0.3451× |
| recursion | 0.8859× | 2.6240× | 0.9377× | 0.7892× | 0.7885× | 0.9400× | 0.3452× |
| sieve | 0.8631× | 2.1776× | 0.9051× | 0.9932× | 0.9919× | 0.9947× | 0.3455× |
| strings | 0.8697× | 1.6507× | 0.9062× | 0.3826× | 0.3748× | 0.9515× | 0.3817× |
| Geometric mean | 0.8895× | 2.3013× | 0.9246× | 0.7868× | 0.7797× | 0.9570× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The original 0.6 driver re-prepared its installation store. All query records matched the archived store. The installation identity, preparation process ID and scratch paths differ. The 0.6 comparisons use twelve rounds of the [interleaved control](../benchmarks/748-results/seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](../benchmarks/748-results/samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

### Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 60.15 (59.77–64.76) | 402.29 (398.97–404.95) | 62.37 (60.15–64.60) | 168.97 (161.05–188.84) | 1.22 (1.21–1.26) | 1.22 (1.18–1.27) |
| collatz | 64.70 (63.14–80.22) | 424.15 (414.66–433.20) | 63.41 (62.14–64.60) | 160.16 (159.17–161.31) | 72.35 (72.14–73.07) | 73.16 (72.83–73.96) |
| recursion | 62.18 (59.14–65.25) | 394.10 (390.97–398.33) | 58.84 (58.00–59.38) | 154.39 (153.74–155.30) | 86.09 (84.93–89.02) | 67.94 (67.39–68.17) |
| sieve | 67.22 (66.94–84.38) | 373.83 (371.61–388.51) | 67.60 (66.43–68.92) | 147.20 (145.90–148.56) | 33.99 (33.73–34.48) | 33.75 (33.45–34.11) |
| strings | 94.92 (92.65–104.84) | 384.59 (379.14–396.21) | 94.52 (93.83–96.22) | 156.03 (155.10–161.29) | 36.53 (36.23–36.73) | 13.98 (13.74–14.18) |

### CPU, memory and size

Each pair shows Rust first and Tetanus second. CPU time is median user plus system time. Memory is median peak RSS. Sizes are unstripped.

| Workload | Build CPU (ms) | Build RSS (MiB) | Run CPU (ms) | Run RSS (MiB) | Binary (KiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| functions | 103.64 / 221.17 | 85.91 / 131.66 | 0.91 / 0.89 | 1.56 / 1.50 | 431.1 / 148.8 |
| collatz | 107.21 / 215.06 | 89.66 / 128.75 | 71.84 / 72.71 | 1.56 / 1.47 | 431.0 / 148.7 |
| recursion | 103.25 / 212.84 | 85.42 / 128.26 | 85.29 / 67.25 | 1.56 / 1.47 | 430.8 / 148.7 |
| sieve | 113.81 / 205.88 | 95.26 / 127.42 | 33.35 / 33.08 | 17.58 / 17.48 | 430.8 / 148.8 |
| strings | 140.01 / 224.80 | 100.23 / 136.76 | 35.98 / 13.49 | 1.61 / 1.53 | 432.1 / 164.9 |

The previous [737-program samples](../benchmarks/737-results/samples.json) and [0.6 control](../benchmarks/737-results/seed-control.json) remain available. Earlier measurements for the 730-program compiler remain available in the [original samples](../benchmarks/730-results/samples.json) and [0.6 comparison](../benchmarks/730-results/seed-control.json).

## Performance at 723 valid programs

Compiler `37af2c3` took 0.8881× the fresh build time of 0.6 and 2.2746× the fresh build time of rustc. Compared with Rust, fresh builds used 1.989× the CPU time and 1.432× the peak memory. The five checked-release workloads ran on the same Apple Silicon host with alternating Rust and Tetanus runs. Recheck the seven targets with `python3 benchmarks/targets.py benchmarks/37af2c3-results --require-complete`.

All performance thresholds passed.

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9245× | 2.6936× | 0.9392× | 0.9944× | 0.9842× | 0.9600× | 0.3451× |
| collatz | 0.9165× | 2.4409× | 0.9356× | 1.0133× | 1.0132× | 0.9400× | 0.3451× |
| recursion | 0.8969× | 2.6949× | 0.9350× | 0.7984× | 0.7970× | 0.9400× | 0.3452× |
| sieve | 0.8497× | 2.1324× | 0.9009× | 0.9961× | 0.9963× | 0.9947× | 0.3455× |
| strings | 0.8555× | 1.6115× | 0.9075× | 0.3777× | 0.3713× | 0.9515× | 0.3817× |
| Geometric mean | 0.8881× | 2.2746× | 0.9235× | 0.7874× | 0.7828× | 0.9570× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

The original 0.6 driver re-prepared its installation store. All query records matched the archived store. The installation identity, preparation process ID and scratch paths differ. The 0.6 comparisons use twelve rounds of the [interleaved control](../benchmarks/37af2c3-results/seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](../benchmarks/37af2c3-results/samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

### Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 63.14 (62.52–111.73) | 401.99 (397.76–451.92) | 60.65 (60.23–60.92) | 163.38 (162.23–166.02) | 1.25 (1.21–1.28) | 1.24 (1.21–1.26) |
| collatz | 63.82 (63.25–78.57) | 400.10 (391.02–409.93) | 65.48 (62.37–67.11) | 159.82 (158.60–162.23) | 72.79 (72.59–72.94) | 73.76 (73.43–73.89) |
| recursion | 60.10 (59.70–60.59) | 394.36 (390.94–648.77) | 59.48 (58.93–60.51) | 160.30 (159.06–163.96) | 87.43 (86.33–89.27) | 69.80 (69.13–71.04) |
| sieve | 70.56 (69.81–88.73) | 391.66 (386.45–399.49) | 68.53 (68.37–69.34) | 146.13 (140.34–149.93) | 36.49 (35.54–36.94) | 36.35 (35.71–37.03) |
| strings | 98.76 (96.91–111.67) | 400.55 (395.73–406.44) | 94.51 (93.45–95.01) | 152.31 (149.38–156.98) | 36.14 (35.71–36.81) | 13.65 (13.47–13.85) |

## Performance at 719 valid programs

Compiler `f098844` passed all seven [performance targets](../benchmarks/targets.py) on the five checked-release workloads. Fresh builds took 10.69% less time than 0.6 and 2.27 times as long as rustc. Compared with Rust, Tetanus used 1.99 times the build CPU time and 1.43 times the peak build memory. Native programs took 0.787 times the elapsed time and 0.781 times the CPU time. Collatz was the slowest relative to Rust at 1.0251×.

Ratios divide the Tetanus median by the indicated baseline. Aggregate ratios are geometric means across workloads. The [0.6 control](../benchmarks/f098844-results/seed-control.json) rotated all six build orders twice using the verified, re-prepared 0.6 installation store. The [Rust comparison](../benchmarks/f098844-results/samples.json) alternated execution order against rustc 1.94.1 on the same Apple Silicon host. Both experiments checked outputs and excluded project cache hits. Run `python3 benchmarks/targets.py benchmarks/f098844-results --require-complete` to evaluate the recorded samples.

| Workload | Fresh / 0.6 | Fresh / Rust | Build RSS / 0.6 | Run / Rust | Run CPU / Rust | Run RSS / Rust | Binary / Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 0.9131× | 2.6119× | 0.9414× | 0.9925× | 0.9810× | 0.9600× | 0.3451× |
| collatz | 0.9180× | 2.4659× | 0.9347× | 1.0251× | 1.0220× | 0.9400× | 0.3451× |
| recursion | 0.9141× | 2.7050× | 0.9360× | 0.7908× | 0.7909× | 0.9400× | 0.3452× |
| sieve | 0.8519× | 2.1528× | 0.9014× | 0.9931× | 0.9919× | 0.9947× | 0.3455× |
| strings | 0.8706× | 1.6183× | 0.9055× | 0.3778× | 0.3692× | 0.9515× | 0.3817× |
| Geometric mean | 0.8931× | 2.2732× | 0.9237× | 0.7870× | 0.7809× | 0.9570× | 0.3522× |
| Mean limit | 0.9000× | 2.5000× | — | 1.0000× | 1.0000× | — | — |
| Per-case limit | — | 3.0000× | 1.1000× | 1.1000× | — | 1.1000× | 1.0000× |

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Cold builds used empty XDG caches (4 samples). Fresh builds used warm toolchain caches (8 samples). Native runs include launch time (24 samples). The OS page cache was uncontrolled. The first cold Rust build of functions took 588.8 ms. All four observations are included.

| Workload | Cold Rust | Cold Tetanus | Fresh Rust | Fresh Tetanus | Run Rust | Run Tetanus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| functions | 58.64 (56.97–192.28) | 388.43 (383.89–477.94) | 59.26 (58.70–60.15) | 154.77 (153.16–157.60) | 1.22 (1.18–1.26) | 1.21 (1.18–1.26) |
| collatz | 60.48 (60.01–75.42) | 375.00 (374.74–388.08) | 61.14 (60.08–62.70) | 150.77 (149.73–152.38) | 70.05 (69.83–72.44) | 71.81 (70.59–73.16) |
| recursion | 59.39 (58.44–61.61) | 386.74 (384.57–387.71) | 57.07 (56.29–58.71) | 154.38 (150.88–157.53) | 86.17 (84.51–88.02) | 68.14 (67.22–69.95) |
| sieve | 66.84 (65.46–84.14) | 381.78 (374.85–386.90) | 66.88 (65.55–67.65) | 143.98 (141.45–145.98) | 33.91 (33.81–34.08) | 33.67 (33.36–33.89) |
| strings | 91.00 (90.48–102.82) | 381.51 (374.85–399.98) | 93.79 (92.58–94.57) | 151.77 (150.29–153.26) | 37.22 (36.50–39.07) | 14.06 (13.74–14.19) |

Each cell shows Rust followed by Tetanus. CPU time is in milliseconds, median peak RSS in MiB and unstripped size in KiB. Build measurements use fresh projects with warm toolchain caches.

| Workload | Build CPU | Build RSS | Run CPU | Run RSS | Binary size |
| --- | ---: | ---: | ---: | ---: | ---: |
| functions | 100.57 / 220.06 | 85.86 / 131.75 | 0.90 / 0.88 | 1.56 / 1.50 | 431.1 / 148.8 |
| collatz | 99.62 / 212.93 | 89.69 / 128.90 | 69.63 / 71.16 | 1.56 / 1.47 | 431.0 / 148.7 |
| recursion | 99.61 / 213.38 | 85.43 / 128.43 | 85.62 / 67.72 | 1.56 / 1.47 | 430.8 / 148.7 |
| sieve | 105.01 / 202.61 | 95.21 / 127.40 | 33.32 / 33.05 | 17.58 / 17.48 | 430.8 / 148.8 |
| strings | 136.85 / 219.06 | 100.22 / 136.98 | 36.65 / 13.53 | 1.61 / 1.53 | 432.1 / 164.9 |

### Blood compilation stages

Using the prepared installation store cut fresh build time by 26.64% versus the same driver with the store disabled. The [stage profile](../benchmarks/f098844-results/blood-stages.json) isolates the effect of the installation stores on stock Blood using identical generated sources. Each cell gives median milliseconds with the 0.6 store followed by the current store across six alternating rounds after two warmups. Stage times can overlap and exclude some work, so they do not sum to wall time.

| Workload | Check | Emit | Link | Close | Blood wall |
| --- | ---: | ---: | ---: | ---: | ---: |
| functions | 46.6 / 23.3 | 29.8 / 31.5 | 28.6 / 29.4 | 8.8 / 21.0 | 160.4 / 148.8 |
| collatz | 43.2 / 20.1 | 28.7 / 26.5 | 29.1 / 27.5 | 8.4 / 21.8 | 155.6 / 139.5 |
| recursion | 42.1 / 19.6 | 28.6 / 26.3 | 29.6 / 27.8 | 8.4 / 21.6 | 152.7 / 138.6 |
| sieve | 48.4 / 20.7 | 29.4 / 27.1 | 28.5 / 28.2 | 8.8 / 22.5 | 154.4 / 132.8 |
| strings | 52.0 / 26.7 | 30.4 / 27.4 | 28.8 / 29.1 | 9.4 / 22.2 | 162.6 / 144.9 |

The check stage saved 22–28 ms per workload. The Close stage, which finds definitions needed for linking, cost 12–14 ms more. In a follow-up experiment, a separate Blood build disabled Close cache writes. After two warmups and six alternating fresh builds per configuration, median Close time increased on all five workloads and median wall time increased on four. Only sieve improved overall (138.11 to 136.10 ms). Outputs and executable hashes matched the controls. We kept the stock compiler. All five workloads produced identical Blood source to the earlier 709-program snapshot. The profiled executables matched the control hashes. Rebuilding under both experiment filenames (`program` and `tetanus`) reproduced each recorded hash. Only the Mach-O UUID and code signature differed between names.

## Coverage at 0.22

| Corpus | Compile or integration result | Execution and limits |
| --- | --- | --- |
| [Rust By Example](../tests/COVERAGE.md) | 219/219 valid, 26/26 rejected | 203/219 exercised. The remaining 16 gate out x86-64 assembly here. |
| [Rust Book](../tests/LANGUAGE.md) | 360/360 valid, 122/122 rejected | 17/17 reviewed comparisons. The other 343 valid listings lack a runtime comparison in this suite. |
| [Expanded Rust UI](https://github.com/aaronhancock/tetanus/blob/345d3a5bebd2d1626f040f642bc9de1ec096c0ae/tests/STANDALONE.md) | 529/987 valid, 1,311/1,311 rejected | 343/572 valid run-pass programs matched. Of these, 294 ran nonempty entry points and 49 tested build, link and startup. The other 229 remain blocked. |
| [Rust UI sample](../tests/UPSTREAM.md) | 98/150 valid, 142/142 rejected | The small run matches all 16 reviewed cases out of 96 valid run-pass inputs. The expanded run includes the same inputs. |
| [Cargo regressions](../tests/cargo.py) | 85/85 project cases | Selected offline fixtures. The upstream Cargo suite is inventoried separately. |
| [Registry callers](../tests/registry_cases.py) | 10/10 callers, including 4 using specific API implementations | Each emitted application also builds and runs in a fresh Blood package. Five extra callers each use three different inputs. |
| Standard library | Targeted operations exercised by the suites above | The upstream library test directories remain unexecuted. Stable public API coverage is unknown. |
| Wider ecosystem | Ten pinned dependencies | Whole-crate builds, the crates.io population and arbitrary build scripts remain unmeasured. |

The large probe includes the small sample. It covers 2,298 of 19,763 files. Within the 3,990 files in the topic frame, 1,692 are filtered out. The other 15,773 files fall outside the selected topics. The [selection rules](../tests/UPSTREAM.md) account for exclusions. There is no aggregate Rust compatibility percentage. Book examples, compiler diagnostics and Cargo applications measure different things.

## Rust capability matrix

The reference is stable Rust with rustc 1.94.1 and Cargo on Apple Silicon macOS. See the [Rust Reference](https://doc.rust-lang.org/reference/), [standard library](https://doc.rust-lang.org/std/) and [Cargo commands](https://doc.rust-lang.org/cargo/commands/cargo.html) for the broader toolchain. The counts below come from the pinned local comparisons. Each row describes a capability and its limits.

**Tested** means the specified workflow passes. **Partial** means some forms work and others remain unsupported. **External** means the Rust toolchain supplies part of the operation. **Unavailable** means Tetanus lacks that general capability. **Unverified** means the tests do not establish support.

### Language and type system

| Stable Rust capability | Tetanus | Working scope and limits |
| --- | --- | --- |
| [Editions](../tests/edition_cases.py) | Partial | Select 2015, 2018, 2021 or 2024. Tests cover keywords, raw identifiers, mixed targets and disjoint closure captures. General edition migration is untested. |
| Source and literals | Partial | UTF-8 text, ASCII identifiers, raw strings, byte and character literals, nested comments. Full Unicode identifier support is missing. |
| [Numbers and arithmetic](../tests/units_cases.py) | Partial | Integers through 128 bits, 64-bit pointer-sized integers, floats, saturating float-to-integer casts, mixed-width shifts and checked operations. Counts of set, clear, leading and trailing bits cover every integer width. Wide integers use two words. Cast, overflow and ABI edge cases remain. |
| Control flow | Partial | Blocks, branching, ranges, loop values, `while let`, `if let`, `let else` and selected delayed initialization. |
| Patterns and matching | Partial | Enum payloads, guards, alternatives, top-level `@` bindings, tuple rest, struct parameter patterns, shared slice patterns and explicit `ref mut` bindings on scalar arrays and dereferenced mutable slices. General mutable destructuring and full exhaustiveness checking remain open. |
| [Arrays and slices](../tests/array_cases.py) | Partial | Fixed arrays, shared slice coercions from vectors, selected const lengths and indexing. A local `&mut [_]` annotation infers the element type from the borrowed array and preserves access to its backing storage. Arbitrary const evaluation remains open. |
| Records, enums and unions | Partial | Named and tuple structs, payload enums, explicit discriminants, selected derives, native default-layout unions over supported integers, floats and nonempty fixed arrays of those types on the pinned host. Native `repr(C)` unions also support booleans and nested C-layout Copy structs. Cross-crate matches on `#[non_exhaustive]` enums require an unguarded fallback. General layout equivalence is unverified. |
| Functions and methods | Partial | Forward calls, recursion, inherent methods and known function pointers, including selected shared reference results. Complex inference can require annotations. |
| Modules and visibility | Partial | Inline and file modules, aliases, reexports and selected grouped imports. Module globs support chained reexports, visibility checks, explicit overrides and selected standard library paths. Enum variant globs and general macro imports remain incomplete. |
| Generics and constraints | Partial | Specialization, selected defaults, associated types with lifetime parameters, const parameters and where clauses. Selected local types implement `From<[T; N]>` with an inferred `usize` length. A record and its inherent methods can use a single `const N: u64` parameter, with explicit or inferred constructor arguments. General const generics, inference and coherence remain open. |
| [Trait resolution](../tests/resolution_cases.py) | Partial | Selected blanket implementations, defaults, supertraits, indexing, binary and compound assignment operators, and associated type inference. Some valid implementations fail to resolve. |
| [Opaque types](../tests/opaque_cases.py) | Partial | Selected `impl Trait` bounds, nested iterator arguments, nested results and precise captures. General hidden type and lifetime solving remain open. |
| Dynamic dispatch | Partial | Selected shared and mutable methods on borrowed and boxed trait objects, shared methods through `Deref` wrappers and local `Rc` or `Arc` handles to scalars, upcasts through multiple supertraits, formatting and equality. Arbitrary trait object combinations remain open. |
| [Closures](../tests/boxed_cases.py) | Partial | Local, moving, shared and boxed callbacks, disjoint captures of scalar tuple variant fields, recursive folds with noncapturing callbacks, selected function pointer arrays and matches, and selected `FnMut` and `FnOnce` forms. Boxed captures need supported owned types. |
| [Declarative macros and configuration](../tests/cfg_cases.py) | Partial | Token trees, scoped rules, first matching arm, selected repetitions, patterns, `cfg` and built-ins. Supported macro expansion respects crate `recursion_limit` values up to 128. Cargo supports selected exported rules, reexports, `$crate` and `local_inner_macros`. Full hygiene and arbitrary macro expansion remain open. |
| [Procedural macros](../tests/build_inputs.py) | External | Trusted Cargo plus cargo-expand can expand a selected target. The resulting Rust still has to translate. |

### Ownership, safety and concurrency

| Stable Rust capability | Tetanus | Working scope and limits |
| --- | --- | --- |
| [Moves and loans](../tests/borrow_cases.py) | Partial | Local initialization, move and alias checks plus Blood validation. Rust-invalid programs may still pass. Use `--strict` for a rustc precheck. |
| [Lifetimes and regions](../tests/regions_cases.py) | Partial | Named relationships, elision, borrowed fields and selected higher-ranked bounds. No general Rust region solver. |
| [Mutable views and indexing](../tests/memory_cases.py) | Partial | Disjoint slices, selected `DerefMut`, `IndexMut`, returned subslices and element loans. Requires a traceable backing input. |
| [Raw pointers and unsafe operations](../tests/pointer_cases.py) | Partial | Bounded operations on known storage, selected casts and initialization checks. Integer addresses alone cannot authorize dereferencing. |
| Layout and initialization | Partial | Selected size, alignment and `MaybeUninit` operations. Do not assume Rust ABI compatibility. |
| [Reference counting and interior mutability](../tests/cell_cases.py) | Partial | Selected `Cell`, `Rc`, `Weak` and `RefCell` operations with shared storage and dynamic `RefCell` borrow checks. The shared object store is single-threaded. |
| Destruction and unwinding | Partial | Selected local destructors, shared fields and explicit drops work. General drop analysis and panic unwinding remain unsupported. |
| [Async functions](../tests/async_cases.py) | Partial | Blocks, closures, selected methods, boxed futures, lazy factories, free function items with owned arguments and conservative `Send` checks. |
| [Futures and executors](../tests/polling_cases.py) | Partial | Ready futures, self-waking polling, selected `block_on` calls and simple `pin!` loops with a no-op waker. External wakeups and a general Tokio executor are unsupported. |
| Threads and synchronization | Partial | Selected threads, channels, local scalar mutex guards and native boolean and integer atomics. Dedicated workers can share tested static atomics and join. |
| [Foreign functions](../tests/native_calls.py) | Partial | Explicit Unix math symbols and C integer `abs` with checked signatures. Independent builds need Blood permissions and native libraries. |
| Assembly and CPU intrinsics | Partial | AArch64 vector operations cover bounded loads and stores, lane selection, table lookup, comparisons, reinterpretation, narrowing, widening shifts and selected signed multiply operations. General inline assembly and other CPU intrinsics remain open. Target-gated x86 assembly is excluded from runtime results. |

### Libraries and tools

| Stable Rust capability | Tetanus | Working scope and limits |
| --- | --- | --- |
| Options, results and errors | Partial | Variants, `?`, selected conversion methods and borrowed payloads. Some errors retain only display text. |
| Strings and formatting | Partial | Parsing, UTF-8 operations, selected display and debug output, named arguments and precision. Unicode formatting and panic text can differ. |
| [Collections](../tests/collections_cases.py) | Partial | Selected vector, hash map, entry and hash set operations. No complete standard library API inventory. |
| [Iterators](../tests/iterator_cases.py) | Partial | Common chains, generic iterator parameters, selected user-defined iterators and callbacks. Stored `Vec::IntoIter` values support `len`, `next` and `next_back` for selected owned items. Front removal of non-Copy items shifts storage. Some chains materialize early, which can change evaluation order. |
| Files, processes and networking | Partial | Selected paths, file and process operations, standard input, IP parsing and [loopback TCP](../tests/network_cases.py). General OS support is unverified. |
| Standalone compilation | Tested | Check, emit readable Blood, build and run supported programs with `fn main()`. The native backend is Blood. |
| [Cargo projects](../tests/cargo.py) | Partial | Workspace and package selection, targets, examples, tests, features, patches and lockfiles. Libraries support check and test. General Cargo command parity remains open. |
| Dependency resolution and build scripts | External | Cargo supplies metadata and resolution. Trusted checks execute scripts and supply generated inputs. Offline operation is the default. |
| Test harness | Partial | Sequential zero-argument tests, filters, ignored tests and selected panic expectations. Execution stops on first failure. Full libtest and doctest parity are unverified. |
| [Registry packages](#registry-results) | Partial | Ten pinned applications. Four use Rust source directly, two use expanded source and four use API-specific Blood implementations. Whole-crate support remains unverified. |
| Build reuse | Tested | Private installation seed, project reuse and selected rebuilds. See the [timing study](../benchmarks/V18.md) for cache conditions. |
| Cross-compilation, embedded and bare metal | Unverified | Evidence covers only the named macOS host. Reading selected `no_std` dependencies does not demonstrate bare-metal execution. |
| Diagnostics, IDE and tooling | Unverified | Rejection agreement measures verdicts only. No parity claim for diagnostics, rustfmt, Clippy, rustdoc, rust-analyzer or Miri. |

### Compiler cases by topic

These results cover the current compiler. The runtime denominator includes valid run-pass programs that Tetanus cannot yet translate. The [current per-case report](../tests/upstream-standalone.csv) records every verdict.

| Rust UI topic | Valid accepted | Invalid rejected | Runtime matched | Valid blocked |
| --- | ---: | ---: | ---: | ---: |
| array-slice-vec | 46/46 | 17/17 | 43/43 | 0 |
| async-await | 87/94 | 132/132 | 10/12 | 7 |
| borrowck | 67/73 | 261/261 | 43/45 | 6 |
| closures | 83/91 | 80/80 | 55/57 | 8 |
| for-loop-while | 51/51 | 14/14 | 50/50 | 0 |
| generics | 35/36 | 35/35 | 33/33 | 1 |
| impl-trait | 100/116 | 150/150 | 19/19 | 16 |
| lifetimes | 34/40 | 100/100 | 8/8 | 6 |
| match | 27/28 | 40/40 | 22/22 | 1 |
| moves | 15/15 | 33/33 | 15/15 | 0 |
| numbers-arithmetic | 27/27 | 2/2 | 27/27 | 0 |
| pattern | 59/60 | 133/133 | 31/32 | 1 |
| regions | 84/88 | 104/104 | 61/63 | 4 |
| traits | 199/210 | 189/189 | 137/140 | 11 |
| unsafe | 12/12 | 21/21 | 6/6 | 0 |
| Total | 926/987 | 1311/1311 | 560/572 | 61 |

## Language changes in 0.22

Five more upstream programs compile and match Rust at runtime. Three exercise borrowing, one checks loop cleanup and one checks destruction through nested ownership.

- [Cell tests](../tests/cell_cases.py) cover shared reads and writes, replacement, swapping, taking the default value, independent clones and transferring ownership between bindings and function arguments. Custom destructors inside `Cell` payloads remain unsupported.
- Cleanup descends through selected records, enums, tuples, boxes and collections. Direct `for` loops over `std::iter::once` keep the item alive until the body exits, including wildcard bindings. Recursive destructor graphs, partial moves and unwinding still need work.
- A typed borrow can constrain an empty vector's element type. [Regression cases](../tests/upstream_cases.py) also check field moves from types implementing `Drop` and the hidden types of single-field tuple constructors returned as `impl Trait`.
- [Cargo tests](../tests/cargo.py) exercise exported macros through renamed dependencies, reexports, glob imports and nested helpers. The compiler selects the first matching arm and preserves the defining crate for `$crate`. General macro hygiene and arbitrary generated declarations remain open.

## Language changes in 0.21

Four additional programs compile, including the last valid case in the selected unsafe topic. Two run nonempty entry points. The [regression tests](../tests/iterator_cases.py) also check that a discarded closure never executes.

- Constant array lengths can contain discarded noncapturing closures. The compiler checks their bodies, including calls to later declarations and the need for an unsafe block.
- `std::iter::empty` and `core::iter::empty` support explicit or contextually inferred item types. A `for` loop can consume a boxed sequence with a concrete owned Copy item. Arbitrary dynamic dispatch and borrowing iterators remain open.

## Language changes in 0.20

The same 2,298 inputs yielded six additional valid translations. Four exercise disjoint moves and borrows. Two more run nonempty programs and compare their output with rustc.

- [Fixed arrays](../tests/array_cases.py) track moves by index range and tuple field in selected `let` and `match` patterns. Moving one string leaves other fields available. Reusing that field or the entire array fails. This support is limited to scalar and string elements and flat tuples of them. General partial moves in loops and guards remain open.
- `Default` constructs supported arrays of up to 32 elements and tuples of up to 12 fields. Empty arrays require no element constructor.
- [Function pointers](../tests/iterator_cases.py) can bind known functions and noncapturing closures to typed locals. Wrappers can invoke multiple callbacks with distinct signatures. Each argument is checked separately. Runtime selection of arbitrary targets and general higher-ranked coercions remain open.

## Language changes in 0.19

- [Destructors](../tests/upstream_cases.py) keep borrowed locals protected through cleanup. Selected guards can write back one mutable scalar, be dropped explicitly and be reinitialized in a loop. Replacing a live local evaluates the new value before dropping the old one.
- Generic calls can distinguish type arguments on the receiver from method arguments. Selected array implementations resolve associated types and trait functions.
- [Pointer operations](../tests/pointer_cases.py) support address-only `NonNull` construction and conversion. This grants no right to dereference an integer address or reclaim an allocation.
- Union patterns can ignore a field with a different type. The remaining valid unsafe case at this release required closures in constant array lengths.

## Language changes in 0.18

Three more valid upstream programs compile and match Rust. Two run nonempty entry points and one tests startup.

- [Iterators](../tests/iterator_cases.py) support selected owned and borrowed arguments, generic `Iterator` and `DoubleEndedIterator` implementations, and owned `IntoIterator` loops. Custom iterator loops with destructors still need cleanup on early exits.
- [Comparison tests](../tests/upstream_cases.py) cover custom `PartialOrd` and `Ord` methods, unordered values, reversed ordering, enum equality and scalar comparisons. This release also checks single-field `repr(transparent)` layouts and resolves module names after explicit mutable borrow lifetimes.
- The compiler checks selected generic `Hash` signatures and bounds. Executing custom hashers and iterating through arbitrary borrowed slice implementations remain outside this coverage.

## Language changes in 0.17

Eleven more valid programs compile. All eight newly exercised programs have nonempty entry points and match Rust. The comparison retains every previous agreement.

- [Method lookup](../tests/resolution_cases.py) can borrow a receiver for selected by-value implementations on shared references. A blanket implementation can specialize to a reference. Inherent methods on trait objects retain priority over dynamic dispatch.
- Repeated supertraits can select distinct implementations from a typed local or suffixed integer argument. Dynamic dispatch keeps those implementations separate. More complex argument expressions still need inference.
- Callback inputs and results can use associated types. The expected result can constrain `Self` in selected trait constructors, including those producing an `Option` or `Result`. Numeric `Add` bounds now check the output type.

## Language changes in 0.16

The compiler accepts six more valid programs in the same 2,298 cases. All 1,311 invalid programs still fail. The five additional runtime matches include four nonempty entry points and one startup check.

- [Generic records](../tests/upstream_cases.py) support selected implementations of `Debug`, `Display`, `Default`, `PartialEq`, `Eq` and `Drop`. Equality operators can compare different types. Named locals and collections can use generic destructors. Records with declared lifetimes and async programs still have restrictions on destructors.
- [Custom collections](../tests/iterator_cases.py) support selected `FromIterator` and `Extend` methods. Translation of a chain ending in a custom `collect` buffers the items in a vector. This can change side effects or termination if the implementation stops consuming items early.
- Lifetime checks distinguish shared references, function arguments and mutable pointers in simple `PhantomData` fields. Nested types and general variance inference remain incomplete.

## Language changes in 0.15

The same 2,298 inputs yielded 16 more valid translations. All 1,311 invalid programs were rejected. All 304 previous runtime matches were preserved. Ten new comparisons exercised nonempty entry points and three checked build, link and startup.

- [Trait resolution](../tests/resolution_cases.py) can infer the type of `Default::default()` from a unique trait implementation and check selected conditional `Copy` and `Clone` implementations on generic records. An implementation cannot prove its own `Copy` obligation.
- [Anonymous arguments](../tests/opaque_cases.py) can occur inside a parameter such as `&Vec<impl Display>`. Multiple anonymous types in one parameter remain unsupported.
- [Field borrows](../tests/borrow_cases.py) now distinguish nested paths. A closure can read one field while another field is mutably borrowed. Overlapping uses remain invalid.
- [Lifetime checks](../tests/regions_cases.py) cover explicit lifetime arguments with transitive bounds and selected `for<'a>` function pointers and callbacks. Higher-ranked associated type projections still require additional checking.

## Language changes in 0.14

Tetanus accepts 32 additional valid programs on the same 2,298 inputs. All 1,311 invalid programs still fail to compile. The 294 previous runtime matches were preserved and ten more programs with nonempty entry points matched Rust.

The changes cover trait object upcasts, associated type constraints, boxed futures, macro patterns, mutable slice returns, generic indexing and borrowed option and result payloads. The same four registry callers still require API implementations.

## Language changes in 0.13

On the same 2,298 inputs, Tetanus accepts 40 more valid programs, including 13 trait cases and 12 generic cases. All 1,311 invalid programs still fail to compile. All 260 previous runtime matches were preserved. Of the 34 additional matches, 31 ran nonempty entry points.

- The [pinned `itoa` callers](../tests/registry_cases.py) now translate the crate's reachable Rust source. The previous API implementation was removed. The tests cover signed and unsigned integer formatting, including the minimum signed and maximum unsigned 128-bit values.
- [Integer operations](../tests/units_cases.py) include checked arithmetic, shifts, conversions and formatting for `u128` and `i128`. The generated Blood uses two 64-bit words. Wider integer library coverage and native ABI compatibility remain unverified.
- [Memory checks](../tests/pointer_cases.py) cover mutable slice conversion into fixed array references, selected pointer casts and UTF-8 reads from initialized storage. Generated code checks bounds and initialization. This covers a subset of unsafe operations.
- [Trait resolution](../tests/resolution_cases.py) covers additional supertrait conversions, generic defaults and nested associated types. [Borrow checks](../tests/borrow_cases.py) cover more cases of initialization after declaration. [Macro tests](../tests/cfg_cases.py) cover generated modules and debug assertions in Cargo builds.

## Language changes in 0.12

Tetanus accepts 48 additional valid programs on the same 2,298 inputs, including 14 trait cases and nine async cases. It rejects all 1,311 invalid programs. All 234 previous runtime matches were preserved. Of 26 new matches, 21 ran nonempty entry points.

- [Trait objects](../tests/resolution_cases.py) support more generic and boxed receivers. Specialization retains more lifetime bounds and rejects escapes through boxed objects. [Trait implementations](../tests/trait_cases.py) can refer to inherited associated types. General trait resolution and lifetime inference remain incomplete.
- [Arrays and patterns](../tests/array_cases.py) support selected function `const N: usize` parameters, inferred widths, shared slice patterns with guards and tuple rest patterns. General const evaluation and mutable slice patterns remain open.
- [Async functions](../tests/async_cases.py) can take a single statically known future or call a factory returning a direct async block. Arbitrary suspension and scheduling remain open.
- [Unsafe operations](../tests/pointer_cases.py) support selected scalar `MaybeUninit` writes and reads. Reading uninitialized nonempty storage remains unsupported. Constant records and [iterators](../tests/iterator_cases.py) cover additional library code, including bounded `repeat` and selected `next_back` calls.

## Language changes in 0.11

On the same 2,298 standalone inputs, Tetanus accepts 46 more valid programs. Traits account for 17 of those gains, `impl Trait` for eight and unsafe code for five. All 1,311 invalid programs still fail compilation. All 212 previous runtime matches were preserved and another 22 matched.

- [Traits](../tests/resolution_cases.py) support more inherited methods on trait objects, generic bounds and associated type equalities. [Opaque types](../tests/opaque_cases.py) support selected combinations of bounds. General trait resolution remains incomplete.
- [Borrow checks](../tests/regions_cases.py) track more loans through record fields, shared slices and returned references. These checks still cover a subset of lifetime relationships.
- [Unsafe code](../tests/pointer_cases.py) includes calls inside unsafe functions, raw addresses without loads and selected zero-sized initializations. Native C-layout union storage supports overlapping reads and writes for the tested scalar and aggregate field types. The [native fixture](../tests/native_calls.py) compares an integer and a nested C-layout struct in the same storage. The native comparisons also cover explicit integer representations on ordinal enums and C layout on enums with scalar payloads, including size, alignment, and union fields. Aggregate reads from thread workers and general Rust-layout unions remain unsupported.
- [Macro matching and imports](../tests/cfg_cases.py) cover more literal tokens, typed captures, nested groups and selected `alloc` paths. Concrete records can declare [associated constants](../tests/array_cases.py) for expressions and array sizes.

## Language changes in 0.10

Tetanus accepts 50 more valid programs on the same 2,298 inputs. The biggest gains are in async code (12), closures (12) and lifetime regions (10). All 1,311 invalid cases still fail compilation. All 192 previous runtime matches were preserved and another 20 matched.

- [Closures](../tests/boxed_cases.py) can move between local bindings. Copying a move closure with copyable state gives each copy its own state. Generic wrappers infer more callback types. Capturing a moved closure inside another closure remains unsupported.
- [Async functions](../tests/async_cases.py) support more stored futures, mutable receivers, local async closures with block bodies and selected recursive calls through `Box::pin`. General suspension, cancellation and escaping futures remain open.
- [Trait resolution](../tests/resolution_cases.py) checks selected higher-ranked bounds such as `for<'a> Fn(&'a T)`, associated type obligations and relationships between lifetimes. General variance and lifetime inference remain incomplete.
- [Macro expansion](../tests/cfg_cases.py) respects textual scope and supports more token trees, repetitions and `#[macro_use]` modules. Conditional compilation now skips disabled implementations containing array lengths. Nested matchers and general macro hygiene remain open.

## Language changes in 0.9

On the same 2,298 inputs, Tetanus accepts 23 more valid programs and rejects all 27 invalid programs that passed in 0.8. No previous compile agreement or runtime match was lost. The edition setting now follows each source file's directive in the upstream comparison.

- [Edition selection](../tests/edition_cases.py) applies to standalone inputs, strict rustc checks and individual Cargo targets. It covers selected keyword and temporary lifetime rules. Full edition semantics remain open.
- [Loan checks](../tests/loans_cases.py) catch additional moves in loops, conflicting captures and lifetime errors. General control flow and nested projections remain incomplete.
- [Trait resolution](../tests/resolution_cases.py) checks more operator bounds, default methods and relaxed size bounds. [Opaque types](../tests/opaque_cases.py) retain distinct identities for selected return types. Complex hidden types and higher-ranked lifetime reasoning remain incomplete.
- [Constant array lengths](../tests/array_cases.py) accept checked arithmetic, casts and named constants up to 65,536 elements. Layout queries cover selected arrays, pointers, slices and `MaybeUninit`. General constant evaluation and arbitrary unsafe operations remain unsupported.

## Language changes in 0.8

On the same 2,298 inputs, 0.8 fixes 94 disagreements with rustc. It accepts 42 additional valid programs and rejects 52 additional invalid ones. Every compile agreement and reviewed runtime match from 0.7 is preserved. The largest gains in valid programs are in async code (6 to 23 of 94) and traits (38 to 53 of 210).

The additional checks run in Tetanus without the optional rustc precheck. The links below lead to paired Rust and Tetanus tests.

- [Async calls](../tests/async_cases.py) can use type parameters, explicit type arguments, shared reference arguments and simple named receivers. Captures and arguments are evaluated when the future is created. Awaiting the future runs its body. A discarded future still needs valid argument types. Mutable receiver calls require immediate execution. Trait defaults support empty bodies and literal results. Dispatch with conflicting synchronous and asynchronous method names is unsupported.
- [Lifetimes](../tests/regions_cases.py) cover more relationships between parameters, record fields, enum payloads and returned borrows. Checks include selected uncalled generic bodies, branches and borrowed errors. A borrowed local captured by a callback can also conflict with a static lifetime requirement.
- [Traits](../tests/bounds_cases.py) cover more declaration bounds, generic methods, associated names and object safety. Tetanus checks selected calls when it can identify the receiver and a single applicable method. Higher-ranked bounds, ambiguous calls and general opaque type inference remain open.
- [Borrowing and moves](../tests/borrow_cases.py) now cover more closure loans, loop transfers, indexed collection elements, borrowed slice patterns and partially moved parameters. Generic checks operate on selected expression shapes. Nested projections, shadowing and arbitrary control flow still need a full analysis.
- [Pattern checks](../tests/upstream_cases.py) distinguish a constant from a new variable binding, including when the constant appears after the match. The compiler also checks more derived Clone bounds and preserves the special case of an empty PhantomData marker.

With the [pinned archive](../tests/UPSTREAM.md#reproduce) in place, run `make progress` before updating the published measurements. It checks each case against the current CSV and fails if a previous compile agreement or runtime match is lost. `make upstream` remains the stricter target for agreement on the whole selected set.

### Priorities

Of the 61 current false rejections, 27 are in the traits and `impl Trait` topic directories. All 12 valid unsafe examples in the filtered corpus pass. Preserve the [per-case comparisons](../tests/upstream-standalone.csv) while extending coverage to more unsafe Rust, the remaining source-only dependency cases and the upstream suites outside the current 15 topics.

### Untested upstream suites

The [source inventory](../tests/inventory.csv) pins file counts and digests. None of the following upstream suites has been run through Tetanus yet. A file count includes fixtures and helpers. It is distinct from the number of runnable tests.

| Area | Files checked / Rust source files in these directories |
| --- | ---: |
| Rust UI tests requiring full dependencies | 0/73 |
| Rust run-make and run-make-cargo | 0/1,206 |
| Core, alloc and std test directories | 0/220 |
| Cargo `tests/testsuite` | 0/951 |

The Cargo directory contains 4,112 lines beginning with a `#[cargo_test]` attribute or its parameterized form. That is a source count only. Platform filters, external tools and required features still need a test-by-test inventory. Library unit tests embedded in implementation files, doctests, rustdoc behavior and custom targets are also unmeasured.

To reproduce the file counts with the [Rust archive](../tests/UPSTREAM.md#reproduce) already in place, fetch the matching Cargo 1.94.1 revision and run the inventory offline.

```sh
curl --fail --location --proto '=https' --proto-redir '=https' \
  -o .toolchain/upstream07/cargo.tar.gz \
  https://codeload.github.com/rust-lang/cargo/tar.gz/29ea6fb6a5db279426f4cc4e17aa385f05a0cfbc
python3 tests/inventory.py
```

## Registry results

The trusted path uses Cargo for resolution and validation. The executable in each of these tests is generated from Blood. None links its Rust dependency as a native implementation. The standalone rebuild gets only the Blood package manifest and emitted source. Two callers require `cargo-expand`. Four others use the [registry integration](../src/library.blood) and [typed operations](../src/library_calls.blood) below.

| Dependency | Tested Blood behavior | Limit or first source-only obstacle |
| --- | --- | --- |
| strsim 0.11.1 | Optimal string alignment distance for ASCII, Unicode, adjacent transpositions and empty inputs | Direct source for this function. Other distance algorithms are unverified. |
| bytesize 1.3.3 | Decimal and binary conversions for kilo, mega and giga units with several integer widths | Direct source for six conversion functions. |
| xterm-color 1.0.2 | RGB construction, component access and perceived lightness | Direct source for three input colors. The comparison uses integer projections of lightness. |
| cfg-if 1.0.4 | Conditional function selection by pointer width | Requires expansion. Only the 64-bit branch runs on this host. |
| rustversion 1.0.23 | Select a function using compiler version attributes | Requires expansion. The tested compiler takes the branch for 1.70 or newer. |
| itoa 1.0.19 | Buffer formatting with signed and unsigned integers | Both callers pass from Rust source, including a separate build of the emitted Blood. The full upstream test suite remains unmeasured. |
| memchr 2.8.4 | Forward, reverse and substring byte searches, missing and empty matches | The base caller builds from Rust source and runs as a standalone Blood package with a generated C address shim. The extended caller also passes its three changing inputs as a standalone Blood package. It exercises bounded byte pointers, checked slice ranges and paired function-pointer and union dispatch. The normal registry run also tests the scalar API lowering. |
| smallvec 1.16.7 | Typed creation, append, indexing, reversal, pop and conversion | The base and extended callers pass with `--source-only --extended smallvec` and rebuild as standalone Blood. The extended caller exercises the inline-to-heap transition, reversal, pop and conversion into `Vec`. The normal registry run tests the Blood API path, and the full upstream SmallVec suite remains unmeasured. |
| serde_json 1.0.157 | Decode typed integers, booleans and integer vectors, encode a vector, reject malformed input | Uses Blood JSON and its error type. Source translation in trusted reachable Cargo mode gets through recursive values, ordered map iterators, cloning, equality and formatting. It translates entry wrappers, shared and mutable iterator delegation, owning iteration over a map field, and forwarding through `fmt::Result`. Source translation also handles borrowed `IntoIterator` dispatch in the value deserializer and shared enum payload bindings. The array arms now return mutable vector element references through an enum payload. A caller can test whether an element exists or bind the reference and write through it. The index error path now stores a shared enum view in its formatting wrapper. Mutable lookup and entry insertion now translate for the object variant. A caller can bind a named mutable reference to the original map value. The `String` implementation now forwards the mutable borrow to the `str` implementation. Source translation also handles shared enum reborrows through nested mutable references and inferred boolean casts in numeric comparisons. Source translation now handles `Option::filter` for supported payloads, direct `chunks_exact` loops over shared scalar slices, and fallible copies from shared scalar slices into fixed arrays. Signed and unsigned integers can read explicit little- and big-endian byte arrays. Chunk pointers preserve the original allocation and offset for supported shared slices, including named const pointers while a disjoint sibling field changes. Source translation resolves module-local function items passed as callbacks. Generic callbacks can return borrowed string and slice data through early exits and result enums. Named record fields can narrow a borrowed slice while retaining its backing. Source translation now gets through the spare vector tail writes and the constant hex lookup tables. It also infers an integer accumulator from a boxed-array element and copies a borrowed byte slice into an owned box. The source translator handles memchr’s paired union dispatch and stored `DebugTuple` and `DebugStruct` builders in the formatter’s tail. The formatter also accepts an extra shared reference to text. A custom `fmt::Write` adapter can receive a single default-formatted float, preserving Rust’s output fragments and stopping at the first write error. The adapter can copy text into its original borrowed byte buffer and read the written prefix. Lossy UTF-8 conversion distinguishes borrowed valid bytes from owned replacement text and supports `into_owned`. Display and Debug handle both borrowed and owned lossily decoded strings. A named borrowed payload still needs a byte-backed string view. `zmij`’s trait defaults use the associated type’s declared `Into<u64>` before casting. Raw reads preserve the backing of its constant arrays. A returned record field can infer a repeated array’s element type during constant evaluation. Reassigned read-only cursors must keep the same backing array. Comment-only inline assembly with one supported register operand preserves its value and an optimization barrier. The shuffle-table record retains a checked cursor into its original array for immediate scalar reads and NEON loads. The compiler infers the table’s byte values from indexed assignments and associated integer constants. The compiler can copy a 16-bit value directly from an aligned static byte table when every caller immediately dereferences it. It supports integer endian conversion and checked unaligned scalar and NEON stores into initialized and uninitialized byte storage. Checked mutable byte cursors now preserve their backing storage across supported raw-pointer calls, returns and forwarding through traits. Checked raw cursor assignments write one byte and update the original initialization state. The source build supports qualified `std::io::Error::new` with a literal message and supported error kind, and can reborrow a stored mutable formatter for a call. Literal `concat!` calls can combine text, characters, booleans and supported integers after macro expansion. Captured `format_args!` operands can defer rendering until a supported direct `T: Display` consumer calls `.to_string()`. A borrowed trait object can use an explicit `Display` implementation declared for the anonymous object lifetime. Generic match arms can consume the same input in separate branches. Trait-qualified static calls can infer `Self` from an expected result while the call still checks associated types against the actual arguments. Owned vector and shared slice cursors report exact remaining lengths through shared references. Enum paths distinguish value constructors from associated conversion calls. A map closure can return an owned enum, and a subsequent variant constructor can supply the expected collection type for a local `collect` result. Formatter delegation accepts borrowed strings and a formatter supplied as the method receiver. Shared `BTreeMap::get` lookups can return a borrowed enum tied to the originating map. The compiler supports byte cursor writes into a fixed `MaybeUninit<u8>` record field and computes offsets only between cursors into the same backing storage. Supported fixed byte fields can expose an initialized shared prefix and retain the original buffer loan. UTF-8 conversion reports the start of an invalid sequence and distinguishes an incomplete sequence from an invalid byte. The raw-address macros reuse raw-borrow checks and allow shared addresses of immutable aggregate statics. Associated-type `From` calls check the declared conversion bounds. Integer ranges support membership queries. The source build reaches the inference of an unsigned buffer offset in the floating-point formatter. Combining custom and native I/O error values remains unsupported. Custom Serde implementations and exact error details are unverified. |
| tokio 1.55.0 with `sync` | Send, try to receive, close, handle a failed send and drop endpoints | The standard and extended one-shot callers pass directly from Rust source with `--source-only --extended tokio` and rebuild in isolated Blood packages. The normal registry run also exercises the Blood API path. Tokio's executor and broader crate coverage remain unverified. |

Eligibility for API lowering requires `--trusted --reachable`, the crates.io identity, a pinned version, the local Cargo registry source directory, and matching fingerprints for the manifest, build script if present and every file under `src`. The emitter labels these operations. Local modules and imports take precedence over dependency aliases. [Guard tests](../tests/registry_guards.py) cover changed vendor sources, patches, local names, Cargo rejection and opt-out behavior. Configuration queries for target CPU features and supported atomic widths can invoke `rustc --print cfg`. Projecting items from a dependency using `#![no_std]` does not establish bare-metal support.

The [standard-library comparison](../tests/pass/serde_std_support.rs) exercises qualified hash collection types with the default hasher, integer `NonZero` aliases, wrapping and saturating arithmetic, and integer `Reverse` keys. It also checks `CString` termination and the original bytes returned by an interior-NUL error. Supported C string borrows require a named backing place.

The same comparison covers ordered-map equality with a user-defined `PartialEq` inside option, tuple and vector values. It checks ordered-set equality, compact map and set Debug output, and pretty map output forwarded through `Debug::fmt`. Entry wrapper tests cover vacant and occupied keys, a borrowed occupied value, replacement, removal, and rejection of a key borrow that escapes a local enum.

Shared and owning ordered-map cursors can step from either end. The comparison holds earlier shared items across later steps, checks Rust's non-exact size hint on a mapped range, and consumes owned values in order. Owning forward steps currently remove the first stored entry and shift the rest. Mutable cursors step within disjoint bounds. The comparison holds two mutable entries at once, advances from opposite ends, and checks their writes before consuming the map field. It also checks a queued `ValuesMut` result. Pattern matching directly on a mutable cursor's optional item remains open.

Formatter delegation preserves `fmt::Result`, partial text on error, and the alternate flag through borrowed formatter fields. The comparison exercises nested `write!` recovery and dispatch through qualified `std::io::Write` calls. Dynamic formatting and interleaved standard output still need separate coverage.

`VecDeque` uses Blood's double-ended queue. `LinkedList` keeps elements in individual boxes and supports insertion, removal and borrowing at either end. The comparison also covers constant string slice arrays. Linked-list iterators and elements with custom Rust destructors remain unsupported.

Shared `BinaryHeap<T>` receivers can use selected observers such as `len`, `is_empty` and `peek` without a `T: Ord` bound. Operations that require ordering still need a provable bound.

On Unix, supported `OsString` operations preserve arbitrary bytes, including embedded NUL and invalid UTF-8. Byte views borrow stable named storage. The Unix conversion methods require the corresponding extension traits in scope.

The compiler supports unshared scalar `RwLock` values with immediate reads, exclusive `get_mut` access and consuming `into_inner`. Shared locks, retained guards and poisoning behavior require additional runtime support. `Duration` preserves Rust's seconds and nanoseconds through the supported arithmetic. The supported `SystemTime` values start at the Unix epoch. Integer range fields and constructors work for the tested half-open, inclusive and one-sided ranges.

Generic trait methods can refer to associated types declared on traits that appear later in the source. The compiler compares renamed method parameters and deduplicates equivalent paths through supertraits. Two instantiations of a trait with different arguments can still make a projection ambiguous.

Literal-only `format_args!` values can be reused and passed as `fmt::Arguments`. Captured operands still need deferred formatting support. The [standard-library comparison](../tests/pass/serde_std_support.rs) checks that a custom `fmt::Write` implementation returns its error without advancing its byte count.

For scalar vectors with tracked capacity, `Vec::into_raw_parts` transfers the allocation and `Vec::from_raw_parts` consumes that transfer once. The [memory comparisons](../tests/memory_cases.py) cover multiple outstanding allocations, unchanged pointer identity after recovery, growth, aligned pointers for empty vectors and a trap on double recovery.

For native integers up to 64 bits, `alloc`, `alloc_zeroed`, `realloc` and `dealloc` use a checked byte arena with logical addresses and byte-level initialization tracking. Bounded pointers can switch from inline storage to an allocation, and copies between those two kinds of storage preserve initialization for entire elements. A detached integer vector and a direct allocation can both be recovered through `Vec::from_raw_parts` with the matching layout. Allocation failure as a null pointer, exposed provenance, partial element initialization on the inline side, and general raw slices over allocations remain open.

The compiler can check a shared or mutable slice returned through a pointer wrapper and tuple against the receiver's active inline or allocated storage. The checked paths support slice length, indexing and writes through a mutable slice. The source-only SmallVec build declares the platform's `abort` symbol for `handle_alloc_error`. The normal allocation paths were compared with rustc. The abort path remains unmeasured.

Source implementations of `IntoIterator` can yield owned elements into `Vec` through `collect`, with the iterator's destructor running after iteration. `mem::forget` can suppress cleanup for an intact owner carried in plain storage. Owning native resources and general raw-pointer escape through forgotten values remain open.

Full-range indexing invokes `IndexMut` and `DerefMut` on the original storage. For an enum whose variants hold fixed arrays or vectors of the same Copy scalar type, mutable slices support element access and non-escaping single-slice calls through the active variant. Fixed-array slices also support `ptr::drop_in_place` for selected element types, with destructors visiting the selected elements in order.

For `MaybeUninit` arrays of integers up to 64 bits, Tetanus tracks which elements are initialized. Copies preserve that information and slice creation checks the selected range. A cursor returned from an enum's inline array keeps that storage as its backing.

A function can return a Copy value paired with a mutable scalar field reference from a checked enum match. Destructuring the result keeps the reference tied to the enum. A mutable reference binding can switch from a local scalar field to that enum-backed field at runtime. Stored or escaping tuples and references retargeted across loop iterations remain open.

```sh
make compare
make book
make language
make registry
python3 tests/registry_cases.py --source-only
make upstream
```

The source-only run passes nine of ten pinned base callers, including the two that require macro expansion. The extended `memchr` caller passes with independent Blood compilation. Source-only `serde_json` remains incomplete. The [upstream setup](../tests/UPSTREAM.md) identifies the pinned archive, and the [standalone results](../tests/upstream-standalone.csv) record the current disagreements.

## Performance criteria

These are project targets for the five pinned checked-release workloads. They are independent of correctness. Compare medians from interleaved trials on the same host, with identical Rust inputs, verified outputs and no project cache hits. A geometric mean weights each workload equally. A ratio of 1 means equal measurements.

| Metric | Geometric mean limit | Per-workload limit |
| --- | ---: | ---: |
| Fresh compile wall time relative to 0.6 | 0.90× | — |
| Fresh compile wall time relative to rustc | 2.50× | 3.00× |
| Compile peak RSS relative to 0.6 | — | 1.10× |
| Native wall time relative to Rust | 1.00× | 1.10× |
| Native CPU time relative to Rust | 1.00× | — |
| Native peak RSS relative to Rust | — | 1.10× |
| Unstripped executable size relative to Rust | — | 1.00× |

Version 0.22 passed all seven performance targets on this host. Fresh compilation took 0.8940× the time of 0.6 and 2.2311× the time of rustc. The worst ratio against rustc was 2.6705×. The 0.6 control reused the installation store prepared during the 0.21 study and the query data matched its archived fingerprint. There was no direct comparison with 0.21.

[Measured targets and variation](../benchmarks/v0.22-results/targets.md) and [experiment details](../benchmarks/V22.md) separate empty tool caches, fresh projects, unchanged builds and edits. `make goals` verifies the performance data and fails on a missed threshold. The comparison requires the measured 0.6 driver and its installation store. The performance check cannot certify language compatibility.
