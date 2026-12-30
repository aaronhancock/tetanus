"""Paired local regressions for compiler changes found by the upstream probe."""

import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SLOT = "struct Slot<'r>{value:&'r i32} "
ITEM = "struct Item(i32); "
LEASE = "struct Lease<'a>(&'a i32); "

VALID = {
    "phantom_clone": ("use std::marker::PhantomData; struct Data; "
                      "#[derive(Clone)] struct Tag(PhantomData<Data>);"),
    "async_bound": ("trait A {async fn run<'a,F:FnOnce(&'a i32)>(&'a self, f:F);}"
                    "impl A for i32 {async fn run<'b,F:FnOnce(&'b i32)>(&'b self, f:F){f(self)}}"),
    "local_trait": "fn go(){trait T { async fn next(&mut self) where Self: Unpin; }}",
    "static_move": ("fn call<F:FnOnce()+'static>(f:F){f()} "
                    "fn go(){let n=3; call(move || println!(\"{}\",n));}"),
    "static_no_capture": "fn call<F>(f:F) where F:FnOnce()+'static {f()} fn go(){call(|| {});}",
    "used_impl": ("struct Item<T>(T); impl<T> Item<T> {}"),
    "unit_pattern": "fn unit((): (), x:i32) -> i32 { x } fn invoke() -> i32 { unit((), 17) }",
    "explicit_path": LEASE + "async fn read(x:Lease<'_>){} fn ordinary(x:Lease){}",
    "bounds_first": "fn id<'r, T>(n:&'r T)->&'r T{n}",
    "copy_pattern": "fn inspect(n:&Option<i32>){ match n { &Some(k) => (), &None => () } }",
    "read_index": ITEM + "fn read(v:[Item;2])->i32{v[1].0}",
    "read_copy": "#[derive(Clone, Copy)] " + ITEM + "fn read(v:[Item;2])->Item{v[1]}",
    "field_same": SLOT + "fn set<'a>(mut s:Slot<'a>, x:&'a i32){s.value=x;}",
    "field_outlives": SLOT + "fn set<'a,'b:'a>(mut s:Slot<'a>, x:&'b i32){s.value=x;}",
    "field_literal": SLOT + "fn set(mut s:Slot){s.value=&3;}",
    "return_bound": SLOT + "fn trim<'a:'b,'b>(s:Slot<'a>)->Slot<'b>{s}",
    "field_static": SLOT + "fn set<'r>(mut s:Slot<'r>, x:&'static i32){s.value=x;}",
}
INVALID = {
    "static_capture": ("fn call<F:FnOnce()+'static>(f:F){f()} "
                       "fn go(){let n=3; call(|| println!(\"{}\",n));}", "'static bound"),
    "static_where": ("fn call<F>(f:F) where F:FnOnce()+'static {f()} "
                     "fn go(){let n=3; call(|| println!(\"{}\",n));}", "'static bound"),
    "non_exhaustive": ("fn go(){match 1 { x => {} } const x:i32=4;}", "non_exhaustive_match"),
    "impl_hole": ("struct Item<T>(T); impl Item<_> {}", "placeholder in impl signature"),
    "unused_impl": ("struct Item; impl<T> Item {}", "unconstrained impl parameter"),
    "impl_module": ("mod m {} trait Marker {} impl Marker for m {}", "expected a type"),
    "constructor": ("struct x(u8); fn f(){let (x, y) = (1, 2);}", "cannot shadow"),
    "unit_mismatch": ("fn unit((): (i32, i32)) {}", "mismatched tuple argument pattern"),
    "elided_path": (LEASE + "async fn read(x:Lease){}", "elided lifetime"),
    "bounds_last": ("fn id<T,'r>(n:&'r T)->&'r T{n}", "lifetime parameters"),
    "borrow_pattern": ("fn inspect(n:&Option<String>){ match n { &Some(k) => (), &None => () } }",
                       "borrowed pattern"),
    "move_array": (ITEM + "fn take(v:[Item;2])->Item{return v[1];}", "indexed collection"),
    "move_vec": (ITEM + "fn take(v:Vec<Item>){let x=v[0];}", "indexed collection"),
    "field_elided": (SLOT + "fn set(mut s:Slot, x:&i32){s.value=x;}", "does not live long enough"),
    "field_declared": (SLOT + "fn set<'a,'b>(mut s:Slot<'a>, x:&'b i32){s.value=x;}",
                       "does not live long enough"),
    "return_reverse": (SLOT + "fn grow<'a,'b:'a>(s:Slot<'a>)->Slot<'b>{return s;}",
                       "does not live long enough"),
    "return_static": (LEASE + "fn grow<'a>(s:Lease<'a>)->Lease<'static>{s}", "does not live long enough"),
    "reverse_comparison": ("fn f(){let v=vec![1,2];assert!([1,2] == v);}", "expected"),
    "nested_mutation": ("fn f(){let mut v=vec![7]; v.push(v.pop().unwrap());}", "reserved collection"),
    "closure_arity": ("fn f(){let n=(|| || 8)()(4);}", "expected ')'"),
}
DROP = """
struct Meter(i32);
impl Drop for Meter { fn drop(&mut self){ println!("close {}",self.0); } }
fn main(){
    let last = [Meter(8), Meter(5)];
    let rows = vec![vec![Meter(4),Meter(7)],vec![Meter(1)]];
    std::mem::drop(rows);
    println!("between");
}
"""
INFERENCE = """
fn main(){
    let n=4;
    let a=(|| || || n*3)()()();
    let b=(|v:i32| v*2)(a);
    let c=(move || b+1)();
    let mut values=vec![2,3];
    values.push(values.len());
    assert_eq!(values, [2,3,2]);
    assert_ne!(values, [2usize,1]);
    assert!(values != [3,4]);
    let x=4u16;
    let mut other=vec![0,1];
    other.push(x);
    assert!(other == [0u16,1,4]);
    println!("{} {} {}",a,b,c);
}
"""


BOXED = """
#[derive(Debug)]
struct Packet(#[allow(dead_code)] Box<[u16]>);
fn sum(values: &[isize]) -> isize {
    let mut total = 0;
    for n in values { total += *n; }
    total
}
fn consume(v: Box<Vec<isize>>) -> isize { (*v)[1] }
fn main() {
    let input = Box::new(vec![3, 20, 5]);
    println!("{}", consume(input));
    println!("{:?}", Packet(Box::new([12, 300, 9])));
    let xs: Vec<isize> = vec![3, 4, 5];
    println!("{}", sum(&xs));
}
"""


def run(driver, work):
    runtime = {"drop_order": DROP, "inference": INFERENCE, "boxed": BOXED}
    runtime["constant_pattern"] = """
        fn classify(i:i32)->i32 { match i { key => 2, _ => 1 } }
        const key:i32=4;
        fn main() { println!("{} {}", classify(4), classify(0)); }
    """
    for name, source in {**VALID, **{k: v[0] for k, v in INVALID.items()}, **runtime}.items():
        execute = name in runtime
        path = work / f"{name}.rs"
        path.write_text(source if execute else source + " fn main(){}", encoding="utf-8")
        outputs = []
        for candidate in (False, True):
            binary = work / ("translated" if candidate else "rust")
            if candidate:
                cmd = [driver, "build" if execute else "check", path]
            else:
                cmd = ["rustc", "--edition=2021", "-Awarnings", path]
                if not execute:
                    cmd.append("--emit=metadata")
            if execute:
                cmd.extend(["-o", binary])
            check = subprocess.run(cmd, cwd=work, capture_output=True, timeout=60)
            if check.returncode != int(name in INVALID) or (
                    candidate and name in INVALID and INVALID[name][1].encode() not in check.stderr):
                raise AssertionError((name, cmd[0], check.returncode, check.stderr))
            if execute:
                native = subprocess.run([binary], cwd=work, capture_output=True, timeout=5, check=True)
                outputs.append((native.stdout, native.stderr))
        if outputs and outputs[0] != outputs[1]:
            raise AssertionError((name, outputs))
    print(f"upstream regressions: {len(VALID)} valid, {len(INVALID)} invalid, {len(runtime)} runtime matches")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tetanus-upstream-cases-") as tmp:
        run(args.driver.resolve(), Path(tmp))
