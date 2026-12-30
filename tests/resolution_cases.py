"""Check trait resolution before specialization and at integer call sites."""

import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

# Every pair differs in one obligation that rustc checks even if no
# concrete caller instantiates the function.
PAIRS = {
    "relaxed_size": (
        "use std::mem; fn bytes<T>() {mem::size_of::<T>();}",
        "use std::mem; fn bytes<T:?Sized>() {mem::size_of::<T>();}",
        "requires 'T' to be Sized",
    ),
    "generic_size": (
        "fn sink<T:?Sized>(){} fn probe<T:?Sized>() {sink::<T>();}",
        "fn sink<T>(){} fn probe<T:?Sized>() {sink::<T>();}",
        "requires 'T' to be Sized",
    ),
    "by_value": (
        "fn borrowed<T:?Sized>(_:&T){}",
        "fn owned<T:?Sized>(_:T){}",
        "by-value parameter",
    ),
    "before_definition": (
        "impl Score for i32 {fn score(&self) {}} trait Score {fn score(&self);}",
        "impl Score for i32 {} trait Score {fn score(&self);}",
        "missing trait method",
    ),
    "operand_name": (
        "fn inspect<V: PartialEq>(v: V){ let _ok = v == v; }",
        "fn inspect<V: PartialEq>(v: V){ let _ok = missing == v; }",
        "cannot find value",
    ),
    "path_import": (
        "use std::path::Path; fn path<T: AsRef<Path>>(_:T) {}",
        "fn path<T: AsRef<Path>>(_:T) {}",
        "not in scope",
    ),
    "default_self": (
        "trait A {fn item(&self)->i32;} trait B:A {fn get(&self)->i32 { self.item() }}",
        "trait A {fn item(&self)->i32;} trait B {fn get(&self)->i32 { self.item() }}",
        "no method",
    ),
    "transitive": (
        "trait A:Copy{} trait B:A{} impl<T:B> A for T{} impl<T:Copy> B for T{}",
        "trait A:Copy{} trait B:A{} impl<T:B> A for T{} impl<T> B for T{}",
        "implement Copy",
    ),
    "callback_regions": (
        "trait A{} impl<'a,'b,T> A for T where T:FnMut(&'a i32), T:FnMut(&'a i32) {}",
        "trait A{} impl<'a,'b,T> A for T where T:FnMut(&'a i32), T:FnMut(&'b i32) {}",
        "callback lifetime",
    ),
    "callback_inline": (
        "fn read<'a,'b,F:Fn(&'a i32)+Fn(&'b u32)>(_: F) {}",
        "fn read<'a,'b,F:Fn(&'a i32)+Fn(&'b i32)>(_: F) {}",
        "callback lifetime",
    ),
    "operator": (
        "use std::ops::Mul; fn product<T:Mul<u32, Output=u32>>(a:T,b:u32)->u32 {a*b}",
        "trait Other {fn mul(self,b:u32)->u32;} fn product<T:Other>(a:T,b:u32)->u32 {a*b}",
        "requires T: Mul",
    ),
    "borrowed_operator": (
        "use std::ops::Mul; fn f<'a,T>(v:&'a T,n:u32)->u32 where &'a T:Mul<u32,Output=u32>{v*n}",
        "use std::ops::Mul; fn f<'a,T:Mul<u32,Output=u32>>(v:&'a T,n:u32)->u32{v*n}",
        "requires &T: Mul",
    ),
    "where_self": (
        "trait A{} trait B where Self:A {} impl A for i32 {} impl B for i32 {}",
        "trait A{} trait B where Self:A {} impl B for i32 {}",
        "implement A",
    ),
    "explicit_suffix": (
        "trait A{fn a(&self){}} impl A for u16 {} fn run(){1u16.a();}",
        "trait A{fn a(&self){}} impl A for u16 {} fn run(){1u32.a();}",
        "unsupported method",
    ),
}

RUNTIME = {
    "forward_blanket": """
impl<T: Size> HasSize for T {}
trait Size {fn size(&self)->u32;}
trait HasSize where Self:Size {}
impl Size for i32 {fn size(&self)->u32 { 13 }}
fn count<T: HasSize>(n:T)->u32 { n.size() }
fn main() { println!("{}", count(3i32)); }
""",
    "receiver": """
trait Score {fn score(self) -> i32;}
impl Score for u16 { fn score(self) -> i32 { self as i32 + 2 } }
fn main() { println!("{}", 60000.score()); }
""",
    "argument": """
trait Count {fn count(&self)->usize { 7 }}
impl Count for usize {}
fn n<T: Count>(v:T)->usize { v.count() }
fn main() { println!("{}", n(9)); }
""",
    "related": """
trait Reduce<T> {fn lower(&self, n:T)->T {n}}
impl Reduce<isize> for u8 {}
fn f<T,V:Reduce<T>>(v:V,n:T)->T { v.lower(n) }
fn main(){println!("{}", f(5, 42));}
""",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    driver = parser.parse_args().driver.resolve()
    with tempfile.TemporaryDirectory(prefix="tetanus-resolution-") as tmp:
        for name, (valid, invalid, diagnostic) in PAIRS.items():
            path = Path(tmp) / f"{name}.rs"
            for status, program in enumerate((valid, invalid)):
                path.write_text(program + "\nfn main() {}\n", encoding="utf-8")
                for cmd in (["rustc", "--edition=2021", "--emit=metadata", "-Awarnings", path],
                            [driver, "check", path]):
                    result = subprocess.run(cmd, cwd=tmp, capture_output=True, timeout=30)
                    if result.returncode != status or (status and cmd[0] == driver
                                                       and diagnostic.encode() not in result.stderr):
                        raise AssertionError((name, cmd[0], status, result.returncode, result.stderr))
        for name, program in RUNTIME.items():
            path = Path(tmp) / f"{name}.rs"
            path.write_text(program, encoding="utf-8")
            outputs = []
            for cmd in (["rustc", "--edition=2021"], [driver, "build"]):
                binary = Path(tmp) / f"{name}_{len(outputs)}"
                subprocess.run([*cmd, path, "-o", binary], check=True, cwd=tmp, timeout=60)
                run = subprocess.run([binary], cwd=tmp, capture_output=True, check=True, timeout=5)
                outputs.append((run.stdout, run.stderr))
            if outputs[0] != outputs[1]:
                raise AssertionError((name, outputs))
    print(f"Trait resolution matched Rust on {len(PAIRS)} pairs and {len(RUNTIME)} runtime cases")


if __name__ == "__main__":
    main()
