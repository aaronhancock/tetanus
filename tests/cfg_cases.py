"""Compare target configuration and macro expansion with Rust's native compiler."""

import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def exercise(work, driver):
    env = dict(os.environ, CARGO_NET_OFFLINE="true", CARGO_HOME=str(work / "cargo"),
               CARGO_TARGET_DIR=str(work / "artifacts"))
    env.setdefault("BLOOD", str(ROOT / ".toolchain/bin/blood") if (ROOT / ".toolchain/bin/blood").exists()
                   else "blood")
    rust = env.get("RUSTC") or shutil.which("rustc") or "rustc"
    for flag in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS"):
        env.pop(flag, None)

    def call(*cmd, reject=None):
        result = subprocess.run(cmd, cwd=work, env=env, capture_output=True, timeout=90)
        if reject:
            assert result.returncode > 0 and reject in result.stderr, (cmd, result)
        else:
            assert result.returncode == 0, (cmd, result)
        return result.stdout

    def write(path, contents):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")

    def compare(path, edition="2021"):
        executable = work / "reference"
        call(rust, f"--edition={edition}", path, "-o", executable)
        reference = call(executable)
        assert reference and call(driver, f"--edition={edition}", "run", path) == reference

    # Derive values from the selected toolchain, including one unsupported
    # feature to verify negative as well as positive selection.
    output = call(rust, "--print", "cfg").decode()
    features = [json.loads(line.split("=", 1)[1]) for line in output.splitlines()
                if line.startswith("target_feature=")]
    feature = features[0] if features else "nonexistent"
    predicate = f'target_feature="{feature}"'
    abi = [line for line in output.splitlines() if line.startswith(("target_env=", "target_abi="))]
    configuration = f'all({", ".join([predicate, *abi])})'
    src = work / "src/main.rs"
    write(src, """
mod helper;
fn main() {
    println!("{} {} {}", cfg!(CONDITION), cfg!(target_has_atomic="ptr"), helper::value());
}
""".replace("CONDITION", configuration))
    write(src.parent / "helper.rs", """
#[cfg(target_feature="nonexistent_feature")]
mod missing;
#[cfg_attr(target_has_atomic="ptr", cfg(not(CONDITION)))]
pub fn value() -> i32 { 12 }
#[cfg(all(target_has_atomic="ptr", CONDITION))]
pub fn value() -> i32 { 24 }
""".replace("CONDITION", predicate))
    probe = work / "rustc-probe"
    trace = work / "calls"
    write(probe, '#!/bin/sh\nprintf "%s\\n" "$*" >> ' + shlex.quote(str(trace)) +
          '\nexec ' + shlex.quote(rust) + ' "$@"\n')
    probe.chmod(0o700)
    env["RUSTC"] = str(probe)
    compare(src)
    assert trace.read_text().splitlines() == ["--print cfg"]
    print("ok native predicates queried once across module files")

    # Unexpanded syntax is data, even if it looks like a malformed cfg.
    # No rustc query is permitted while a macro is unused or stringified.
    trace.write_text("")
    write(src, """
macro_rules! unused { ($x:literal) => { cfg!(target_feature=$x) }; }
fn main() {
    println!("{}", stringify!(cfg!(target_feature = "unknown")));
}
""")
    compare(src)
    assert not trace.read_text()
    write(src, """
macro_rules! has { ($x:literal) => { cfg!(target_feature=$x) }; }
fn main() { println!("{}", has!("FEATURE")); }
""".replace("FEATURE", feature))
    compare(src)
    assert trace.read_text().splitlines() == ["--print cfg"]
    env["RUSTC"] = str(work / "missing-rustc")
    call(driver, "emit", src, reject=b"rustc --print cfg")
    write(src, 'fn main() { println!("{}", cfg!(unix)); }')
    compare(src)
    write(src, 'fn main() { println!("{}", cfg!(target_feature = "disabled")); }')
    call(driver, "check", src, reject=b"rustc --print cfg")
    env["RUSTC"] = rust
    print("ok delayed macro predicates, stringify, ordinary cfg and missing rustc")

    write(src, """
enum Choice { Named { value: i32 }, Tuple(i32) }
fn value(choice: Choice) -> i32 {
    match choice {
        #[cfg(any())]
        Choice::Named { value } | Choice::Tuple(value) if value != 0 => {
            crate::disabled::TOKEN
        }
        Choice::Named { value } => value,
        Choice::Tuple(value) => value + 1,
    }
}
fn main() { println!("{} {}", value(Choice::Named { value: 42 }), value(Choice::Tuple(6))); }
""")
    compare(src)
    print("ok disabled guarded record match arm")

    # An inactive generic impl must end before the next live declaration.
    # Exercise module and function namespaces with a public re-export.
    write(src, """
#[cfg(any())] impl<T, const N: usize> Hidden<[T; N]> { fn hidden() {} }
pub use crate::number::number;
mod number {
    pub const LENGTH: usize = 2;
    pub fn number(a: [i32; 2]) -> i32 { a[0] + a[1] }
}
#[macro_use] mod operations {
    macro_rules! sum { ($($arg:tt)+) => { $crate::number([$($arg)+]) }; }
}
macro_rules! log { () => { #[cfg(any())] { named::log!(); } }; }
fn main() {
    log!();
    let v = sum!(3, (4+5));
    println!("{} {}", v, number::LENGTH);
    { macro_rules! sum { ($e:tt) => { 2 * $e }; } println!("{}", sum!((1+2))); }
    println!("{}", sum!(1, 3));
}
""")
    compare(src)
    write(src, """
macro_rules! check {
    ($e:expr $(,)?) => {
        match $e {
            core::result::Result::Ok(val) => val,
            core::result::Result::Err(err) => return core::result::Result::Err(err),
        }
    };
}
macro_rules! double_sum { ($($n:expr),+) => { 0 $(+ $n)+ $(+ $n)+ }; }
fn verified(r: Result<i32,i32>) -> Result<i32,i32> {
    let val = 3;
    let n = check!(r,);
    Ok(double_sum!(val, n))
}
fn main() {
    println!("{} {}", verified(Ok(5)).unwrap(), verified(Err(7)).unwrap_err());
}
""")
    compare(src)
    write(src, """
macro_rules! overflow {
    ($a:ident * 10 + $b:ident, $limit:expr) => {
        match $limit {
            c => $a >= c / 10 && ($a > c / 10 || $b > c % 10),
        }
    };
}
macro_rules! rows {
    ([$($head:ident)?] [$($tail:ident)?] $([$($e:expr),*]),*) => {
        0 $(+ $head)? $(+ $tail)? $(+ (0 $(+ $e)*))*
    };
}
macro_rules! methods {
    ($name:ident) => { methods!($name, methods); };
    ($name:ident, $using:ident) => { fn $name(self) -> i32 { self.$using() } };
}
macro_rules! helpers { ($vis:vis $($name:ident),+) => { $( $vis fn $name() -> i32 { 1 } )+ }; }
macro_rules! items {
    ([] $($tail:tt)*) => {};
}
items!([] skip);
helpers!(pub one, digit);
struct Count { n: i32 }
impl Count { fn methods(self) -> i32 { self.n } methods!(read); }
fn main() {
    let c = Count { n: 4 }.read();
    let d = digit();
    println!("{} {}", overflow!(c * 10 + d, 40), overflow!(c * 10 + d, 25 * 2));
    println!("{} {} {}", rows!([c] [] [1,2],[],[3,4,5]), rows!([] [c]), rows!([c] [d] [one()]));
}
""")
    compare(src)
    write(src, """
macro_rules! repeat {
    (($($d:tt $key:ident)*); $($($val:ident),+);*: $($body:tt)*) => {
        macro_rules! single {
            ($($d $key:ident),*) => { $($body)* }
        }
        $(single!($($val),+);)*
    }
}
fn add(a:i32,b:i32)->i32 { a+b }
fn sub(a:i32,b:i32)->i32 { a-b }
fn main() {
    repeat! { ($f $g); add, sub; sub, add:
        println!("{} {}", $f(7,2), $g(5,1));
    }
}
""")
    compare(src)
    write(src, """
macro_rules! repeat {
    (($($d:tt $key:ident)*); $($($val:ident),+);*: $($body:tt)*) => {
        macro_rules! single {
            ($($d $key:ident),*) => { $($body)* }
        }
        $(single!($($val),+);)*
    }
}
macro_rules! show {
    ($e:expr) => {{
        const CONST_EVAL: i32 = $e;
        const fn constant() -> i32 { $e }
        static STATIC_EVAL: i32 = constant();
        let runtime_eval = $e;
        assert_eq!(CONST_EVAL, runtime_eval);
        assert_eq!(STATIC_EVAL, runtime_eval);
        CONST_EVAL
    }}
}
fn main() {
    println!("{} {}", show!(3), show!(4));
    repeat! { ($fun); println:
        let [_, middle @ .., _] = [1, 2, 3, 4];
        $fun!("{:?}", middle);
    }
}
""")
    compare(src)
    write(src, """
macro_rules! generate {
    ($value:ident) => {
        macro_rules! use_it { () => { $value }; }
    }
}
fn main() {
    let x = 42;
    generate!(x);
    let x = 81;
    println!("{}", use_it!());
}
""")
    call(rust, "--edition=2021", src, "-o", work / "reference")
    assert call(work / "reference") == b"42\n"
    call(driver, "check", src, reject=b"would capture a different binding")
    write(src, """
macro_rules! locals {
    ($($x:ident),*) => { $( let mut $x = $x; $x += 3; )* };
}
macro_rules! install {
    ($name:ident, $offset:expr) => {
        macro_rules! $name {
            ($expr:expr) => { $expr + $offset };
        }
    };
}
install!(first, 5);
macro_rules! sum {
    ($v:expr) => { let result = $v; result + $v };
}
fn calculated(result: i32) -> i32 { sum!{ result + 1 } }
macro_rules! source {
    ($l:lifetime, $type:path) => {
        fn get<$l>(v: &$l $type) -> &$l $type { v }
    };
}
source!('a, i32);
fn main() {
    let i = 3;
    locals!(i);
    println!("{} {} {}", first!(i * 2), calculated(i), *get(&i));
    { install!(second, 3); println!("{}", second!(1)); }
    println!("{}", first!(1));
}
""")
    compare(src)
    write(src.parent / "detail.rs", "pub fn value() -> i32 { twice!(1 + 2) }")
    write(src.parent / "active.rs", """
choose! { #[path = "detail.rs"] mod details; }
pub fn number() -> i32 { details::value() }
""")
    write(src, """
#[macro_use]
#[doc(hidden)]
pub mod choose {
    macro_rules! choose {
        ($($item:item)*) => { $(#[cfg(not(any()))] $item)* };
    }
}
macro_rules! twice { ($e:expr) => { $e + $e }; }
choose! { pub mod active; #[cfg(any())] mod absent; }
fn main() { println!("{}", active::number()); }
""")
    compare(src)
    write(src, """
extern crate std;
#[macro_use]
mod macros {
    #![allow(unused_macros)]
    #[doc(hidden)]
    #[macro_export]
    macro_rules! invoke { ($($id:ident)::+) => { $($id)::+() }; }
}
mod data {
    pub struct Holder<T> { pub field: T }
    pub trait Read { fn read(&self) -> i32; }
    impl Read for Holder<i32> { fn read(&self) -> i32 { self.field } }
}
use data::Read as _;
use data::Holder as _;
const _: u8 = 1;
const _: u8 = 2;
macro_rules! inspect {
    (Handle<$inner:ty>, $name:ident) => {
        fn $name(v: $inner) -> i32 { v.read() }
    };
}
inspect!(Handle<data::Holder<i32>>, get);
macro_rules! compute {
    ($n:expr) => {{
        let mut n = $n;
        let local = n + 1;
        n += local;
        n + $n
    }};
}
fn worker(arg: i32) -> i32 {
    let base = arg + 1;
    macro_rules! add { ($next:expr) => { base + arg + $next }; }
    add!(compute!(arg))
}
macro_rules! widths {
    ($($key:ident $width:expr)*) => {
        $(fn $key() -> bool { cfg!(target_has_atomic=$width) })*
    };
}
widths!(first "8" second "16");
macro_rules! bind { ($pat:pat, $v:expr, $body:block) => {{ while let $pat = $v $body }}; }
fn main() {
    let n = 7;
    println!("{} {}", worker(n), compute!(n));
    println!("{} {} {}", get(data::Holder { field: 42 }), first(), invoke!(self::second));
    bind!(q, n, { println!("{}", q); break; });
}
""")
    compare(src)
    write(src, """
macro_rules! first { ($x:expr) => { $x + 1 }; ($x:ident) => { $x + 2 } }
macro_rules! second { ($x:ident) => { $x + 2 }; ($x:expr) => { $x + 1 } }
mod consumer {
    use super::*;
    pub fn read() -> usize { cmp::max(value(), mem::size_of::<u32>()) + extra() }
}
use facade::*;
mod second { pub use crate::inner::extra; }
use second::*;
use explicit::value;
mod explicit { pub fn value() -> usize { 12 } }
mod facade {
    mod base { pub use std::*; }
    pub use self::base::{mem, cmp};
    pub use crate::inner::*;
}
mod inner {
    pub fn value() -> usize { 33 }
    pub fn extra() -> usize { 6 }
}
fn main() { let n = 2; println!("{} {} {}", consumer::read(), first!(n), second!(n)); }
""")
    compare(src)
    write(src, """
mod api {
    pub use self::imp::{Result as Outcome, Error};
    use std::io as imp;
    pub fn read() -> Outcome<i32> { Ok(42) }
}
use std::io::Result as IoResult;
fn main() {
    let result: api::Outcome<i32> = api::read();
    let other: IoResult<i32> = api::read();
    println!("{} {}", result.unwrap(), other.unwrap());
}
""")
    compare(src)
    for invalid in [
        "mod a{use std::io as imp; pub use self::imp::Missing;} fn main(){}",
        "mod a{pub fn f(){}} mod b{pub fn f(){}} use a::*; use b::*; fn main(){f();}",
        "mod a{fn hidden(){}} use a::*; fn main(){hidden();}",
        "mod a{mod b{pub(super) fn f(){}} pub use self::b::*;} fn main(){a::f();}",
        "mod a{pub fn f(){}} use a::f::*; fn main(){}",
        "mod a{use self::*;} fn main(){}",
        "mod t {} use t::missing as _; fn main(){}",
        "mod t { fn hidden(){} } use t::hidden as _; fn main(){}",
        "extern crate std; extern crate std; fn main(){}",
        "const _: u8 = 300; fn main(){}",
        "macro_rules! ty { (T<$ty:ty>) => {1} } fn main(){ty!(T<Vec<i32>);}",
        "macro_rules! x { ($x:item) => {} } x! { async fn f()->impl async Fn() {} } fn main(){}",
        "macro_rules! make {()=>{macro_rules! a {()=>{3};}}} make!(); fn main(){make!();a!();}",
        "macro_rules! x {()=>{let n=2;n}} fn main(){let n=x!();}",
        "macro_rules! x {($name:ident)=>{let $name = hidden;}} fn main(){let hidden=2; x!(v);}",
        "macro_rules! discard { ($t:tt) => {} } discard!('r#self); fn main(){}",
        "macro_rules! calc { ($n:ident * 2) => { $n * 2 } } fn main(){let n=1;calc!(n * 3);}",
        "macro_rules! opt { ([$($x:ident)?]) => { 0 $(+ $x)? } } fn main(){let n=1;opt!([n n]);}",
        "macro_rules! zip { ([$($x:tt)*] [$($y:tt)*]) => {0 $(+ $x * $y)*} } fn main(){zip!([1 2] [3]);}",
        "macro_rules! bad { ($([$($x:tt)*])*) => {0 $(+ $x)*} } fn main(){bad!([1]);}",
        "fn main(){ {macro_rules! inner { () => {1} }} let x=inner!(); }",
        "macro_rules! single { ($t:tt) => { $t }; } fn main(){let x=single!(1+2);}",
        "macro_rules! all { ($($t:tt)+) => { $($t)+ }; } fn main(){all!();}",
        "mod part {} mod item {pub struct S;} use item::S as part; fn main(){}",
    ]:
        write(src, invalid)
        call(rust, "--edition=2021", "--emit=metadata", src, reject=b"error")
        call(driver, "check", src, reject=b"error")
    print("ok scoped macros, token trees, match bindings and module namespaces")

    write(src, """
mod outer {
    mod inner {
        pub(super) struct Record { pub(super) n: i32 }
        impl Record { pub(in crate::outer) fn read(&self) -> i32 { self.n } }
    }
    pub fn read() -> i32 { let v = inner::Record { n: 4 }; v.read() }
}
fn main() { println!("{}", outer::read()); }
""")
    compare(src)
    for access in ["x.read()", "x.n"]:
        write(src, """
mod outer {
    pub mod inner {
        pub struct Record { pub(super) n: i32 }
        impl Record { pub(super) fn read(&self) -> i32 { self.n } }
        pub fn get() -> Record { Record { n: 4 } }
    }
}
fn main() { let x = outer::inner::get(); println!("{}", ACCESS); }
""".replace("ACCESS", access))
        call(rust, "--edition=2021", "--emit=metadata", src, reject=b"private")
        call(driver, "check", src, reject=b"private")

    write(src, """
use core::borrow::Borrow;
use core::borrow::BorrowMut;
use core::cmp;
mod vals {
    enum Value { X, Y }
    pub fn choose() -> i32 {
        use self::Value::*;
        let v = Y;
        match v { X => 1, Y => 2 }
    }
}
fn main() {
    let text = String::from("abc");
    let s: &str = text.borrow();
    let nums = vec![3, 4, 5];
    let xs: &[i32] = nums.borrow();
    let mut n = vals::choose();
    let r: &mut i32 = n.borrow_mut();
    *r += xs[1];
    println!("{} {} {}", s, n, cmp::min(usize::BITS, u16::BITS));
}
""")
    compare(src)

    keyword_src = work / "keywords/main.rs"
    write(keyword_src.parent / "async.rs", "pub fn answer() -> i32 { 42 }")
    write(keyword_src, 'mod async; fn main() { println!("{}", async::answer()); }')
    compare(keyword_src, "2015")
    call(rust, "--edition=2021", keyword_src, reject=b"expected identifier")
    call(driver, "--edition=2021", "check", keyword_src, reject=b"expected a module name")
    write(keyword_src, 'mod r#async; fn main() { println!("{}", r#async::answer()); }')
    compare(keyword_src)

    # Cross the Cargo boundary with the same cfg in a manifest, in a caller
    # and inside a Cargo-checked no_std dependency.
    write(work / "Cargo.toml", """
[package]
name="app"
version="0.1.0"
edition="2021"
[target.'cfg(target_has_atomic="ptr")'.dependencies]
helper={path="helper"}
[workspace]
""")
    write(work / "helper/Cargo.toml", """
[package]
name="helper"
version="0.1.0"
edition="2015"
""")
    dep = work / "helper/src/lib.rs"
    write(dep.parent / "async.rs", "pub fn enabled() -> bool { true }")
    write(dep, """
#![no_std]
extern crate alloc;
mod async;
use alloc::{vec, vec::Vec, boxed::Box, alloc::Layout};
macro_rules! has { ($x:literal) => { cfg!(target_feature=$x) }; }
pub fn active() -> bool {
    let values: Vec<u64> = vec![1u64, 2u64];
    let n = Box::new(2u64);
    let layout = Layout::new::<[i32; 3]>();
    async::enabled() && has!("FEATURE") && values[1] == *n && layout.size() == 12 && layout.align() == 4
}
""".replace("FEATURE", feature))
    write(src, """
#[cfg(target_has_atomic="ptr")]
fn main() { println!("{} {}", helper::active(), cfg!(CONDITION)); }
#[cfg(not(target_has_atomic="ptr"))]
fn main() { println!("no pointer atomics"); }
""".replace("CONDITION", predicate))
    run = [driver, "cargo", "run", "--frozen", "--trusted", "--reachable", "--source-only"]
    expected = call("cargo", "run", "--offline", "--quiet")
    assert expected and call(*run) == expected
    original = src.read_text()
    write(src, """
fn observe() -> usize { println!("debug"); 1 }
fn main() {
    let _ = helper::active();
    debug_assert!(observe() > 0);
    debug_assert_eq!(observe(), 1);
    debug_assert_ne!(observe(), 0);
    println!("done");
}
""")
    assert call(*run) == call("cargo", "run", "--offline", "--quiet")
    assert call(*run, "--release") == call("cargo", "run", "--offline", "--quiet", "--release")
    write(src, "fn main() { debug_assert!(1u8); }")
    call(driver, "check", src, reject=b"expected bool")
    write(src, original)
    if features:
        # Use rustc itself as the reference for both Cargo flag encodings.
        env["RUSTC"] = str(probe)
        trace.write_text("")
        # Emit the same architecture setting the host already has. Only
        # target flags should be forwarded by the separate cfg query.
        flag = f"target-feature=+{feature}"
        for key, value in (("RUSTFLAGS", "-C " + flag + " --cfg other"),
                           ("CARGO_ENCODED_RUSTFLAGS", "-C" + flag + "\x1f--cfg\x1fother")):
            env[key] = value
            assert call(*run) == expected
            config = [line for line in trace.read_text().splitlines() if line.startswith("--print cfg")]
            assert config and all(flag in line and "other" not in line for line in config), config
            trace.write_text("")
            del env[key]
        env["RUSTC"] = rust
    if "target_has_atomic=\"ptr\"" in output:
        write(dep, "#![no_std]\n#![no_main]\npub fn active() -> bool { true }\n")
        call(*run, reject=b"unsupported crate attribute")
    print("ok target dependencies and checked no_std projection")

    transitive = work / "transitive"
    write(transitive / "Cargo.toml", """
[package]
name="transitive_caller"
version="0.1.0"
edition="2021"
[dependencies]
outer={path="outer"}
[workspace]
""")
    write(transitive / "src/main.rs", 'fn main() { println!("{}", outer::value()); }')
    write(transitive / "outer/Cargo.toml", """
[package]
name="outer"
version="0.1.0"
edition="2021"
[dependencies]
inner={path="../inner"}
""")
    write(transitive / "outer/src/lib.rs", "pub fn value() -> u32 { inner::value() }")
    write(transitive / "inner/Cargo.toml", """
[package]
name="inner"
version="0.1.0"
edition="2021"
""")
    inner = transitive / "inner/src/lib.rs"
    write(inner, """
#![allow(dead_code)]
#![cfg_attr(not(any()), no_std)]
extern crate alloc;
use alloc::vec::Vec;
pub fn value() -> u32 {
    let mut data = Vec::new();
    data.push(core::cmp::max(42u32, 2));
    data[0]
}
""")
    manifest = transitive / "Cargo.toml"
    expected = call("cargo", "run", "--offline", "--quiet", "--manifest-path", manifest)
    assert expected == b"42\n" and call(*run, "--manifest-path", manifest) == expected
    write(inner, "#![no_std]\npub fn value() -> u32 { let _ = Vec::<u32>::new(); 42 }")
    call(*run, "--manifest-path", manifest, reject=b"cargo check failed")
    print("ok transitive no_std dependency retains Cargo validation")

    outer = transitive / "outer/src/lib.rs"
    source = """
#![no_std]
#[macro_export]
macro_rules! choose {
    (live) => {{
        #[forbid(unaligned_references, safe_packed_borrows)]
        fn get_answer() -> u32 { $crate::support::Answer(42).get() }
        get_answer()
    }};
    (other) => { $crate::unused::answer() };
}
pub mod support {
    pub struct Answer(pub u32);
}
mod hidden {
    impl super::support::Answer {
        pub fn get(&self) -> u32 { self.0 }
    }
}
pub mod unused {
    use core::mem::ManuallyDrop;
    pub fn answer() -> u32 { ManuallyDrop::into_inner(ManuallyDrop::new(7)) }
}
"""
    write(inner, source)
    write(outer, "pub fn value() -> u32 { inner::choose!(live) }")
    expected = call("cargo", "run", "--offline", "--quiet", "--manifest-path", manifest)
    assert expected == b"42\n" and call(*run, "--manifest-path", manifest) == expected
    write(outer, "pub fn value() -> u32 { inner::choose!(other) }")
    write(inner, source.replace("    use core::mem::ManuallyDrop;\n", "")
          .replace("ManuallyDrop::into_inner(ManuallyDrop::new(7))", "7"))
    expected = call("cargo", "run", "--offline", "--quiet", "--manifest-path", manifest)
    assert expected == b"7\n" and call(*run, "--manifest-path", manifest) == expected
    write(outer, "pub fn value() -> u32 { inner::choose!(live) }")
    write(inner, source.replace("    pub struct Answer(pub u32);", "    #[repr(packed)]\n    pub struct Answer(pub u32);")
          .replace("pub fn get(&self) -> u32 { self.0 }", "pub fn get(&self) -> u32 { *(&self.0) }"))
    call(*run, "--manifest-path", manifest, reject=b"cargo check failed")
    print("ok transitive exported macro projects selected arms and preserves hidden methods")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tetanus cfg ") as tmp:
        exercise(Path(tmp), args.driver.resolve())
