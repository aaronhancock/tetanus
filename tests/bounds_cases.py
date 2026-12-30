"""Compare declaration-time trait obligations against the Rust compiler."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = {
    "method_rename": """
trait Read { fn read<T: Copy>(&self, x: T) -> T; }
struct S;
impl Read for S { fn read<U: Copy>(&self, x: U) -> U { x } }
fn main() { println!("{}", S.read(7i32)); }
""",
    "method_default": """
trait Read { fn read<T: Copy>(&self, x: T) -> T { x } }
struct S;
impl Read for S {}
fn main() { println!("{} {}", S.read(7i32), S.read(true)); }
""",
    "where_constructor": """
trait Mark {}
impl Mark for i32 {}
struct Wrap<T>(T) where T: Mark;
fn unwrap<T: Mark>(v: Wrap<T>) -> T { v.0 }
fn main() { println!("{}", unwrap(Wrap(23i32))); }
""",
}
PREFIX = "trait Mark {} impl Mark for i32 {} struct Wrap<T: Mark>(T);"
CASES = [
    ("signature", PREFIX, "fn get(_: Wrap<i32>) {}", "fn get(_: Wrap<u32>) {}"),
    ("field", PREFIX, "struct S<T: Mark>(Wrap<T>);", "struct S<T>(Wrap<T>);"),
    ("enum", PREFIX, "enum E<T> where T: Mark {V(Wrap<T>)}", "enum E<T> {V(Wrap<T>)}"),
    ("where", PREFIX, "struct S<T>(Wrap<T>) where T: Mark;", "struct S<T>(Wrap<T>) where T: Copy;"),
    ("inherent", PREFIX, "impl<T: Mark> Wrap<T> {}", "impl<T> Wrap<T> {}"),
    ("impl", PREFIX + "trait A {}", "impl<T: Mark> A for Wrap<T> {}", "impl<T> A for Wrap<T> {}"),
    ("argument", PREFIX + "trait A<T> {}", "impl A<Wrap<i32>> for () {}", "impl A<Wrap<u8>> for () {}"),
    ("blanket", "trait A {} impl<T: Copy> A for T {} struct S<T: A>(T);",
     "fn f<U: Copy>(_: S<U>) {}", "fn f<U>(_: S<U>) {}"),
    ("derive", "", "#[derive(Clone)] struct A; #[derive(Clone)] struct B(Vec<A>);",
     "struct A; #[derive(Clone)] struct B(Vec<A>);"),
    ("supertrait", "trait A {type X;} trait B: A {",
     "fn f() -> Self::X; }", "fn f() -> Self::Y; }"),
    ("assoc", "trait A {type X;}", "fn f<T:A<X=u8>>() {}", "fn f<T:A<Y=u8>>() {}"),
    ("arity", "trait A<T> {}", "fn f<T:A<u8>>() {}", "fn f<T:A>() {}"),
    ("method", "trait A { #[allow(unused)] fn id<T>(x:T)->T where T: Ord; }",
     "impl A for () {fn id<U: Eq>(x:U)->U {x}}", "impl A for () {fn id<U: Copy>(x:U)->U {x}}"),
    ("opaque", "struct S<T:Send>(T); trait A {", "fn f() -> S<i32>; }", "fn f() -> S<impl Sized>; }"),
    ("name", "struct S;", "trait T {}", "trait S {}"),
    ("projection_cycle", "trait A {type X; type Y;}",
     "fn f<T:A<X=<T as A>::Y>>() {}", "fn f<T:A<X=T::Y>>() {}"),
    ("empty", "", "struct Named<T>(T);", "struct Named<T>;"),
    ("dispatch", "trait A {fn call(&self);} trait B: A {}",
     "fn f<T:B>(t:T) {t.call()}", "fn f<T>(t:T) {t.call()}"),
    ("explicit", "trait A {fn call<X:Send>(&self);} impl A for i32 {fn call<X:Send>(&self){}}",
     "fn f<T:Send>() {1i32.call::<T>()}", "fn f<T>() {1i32.call::<T>()}"),
    ("dyn", "", "trait A {fn f(&self);} fn test<T>(_: &dyn A) {}",
     "trait A: Sized {fn f(&self);} fn test<T>(_: &dyn A) {}"),
    ("lifetime", "trait A {fn f<'a>(x:&i32,y:&'a i32)->&'a i32;}",
     "impl A for () {fn f<'b>(x:&i32,y:&'b i32)->&'b i32 {y}}",
     "impl A for () {fn f<'b>(x:&'b i32,y:&'b i32)->&'b i32 {x}}"),
    ("self_regions", "struct S<'a,'b>(&'a i32,&'b i32); trait A {fn f(v:Self);}",
     "impl<'a,'b> A for S<'a,'b> {fn f(v:S<'a,'b>) {}}",
     "impl<'a,'b> A for S<'a,'b> {fn f(v:S<'b,'a>) {}}"),
    ("foreign", "struct S;", "impl S {}", "impl<T> Option<T> {}"),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    driver = parser.parse_args().driver.resolve()
    with tempfile.TemporaryDirectory(prefix="tetanus-bounds-") as tmp:
        for name, base, valid, invalid in CASES:
            for status, suffix in enumerate((valid, invalid)):
                path = Path(tmp) / f"case_{name}.rs"
                path.write_text(f"{base}\n{suffix}\nfn main() {{}}\n", encoding="utf-8")
                for cmd in (["rustc", "--edition=2021", "--emit=metadata", "-Awarnings", path],
                            [driver, "check", path]):
                    result = subprocess.run(cmd, capture_output=True, cwd=tmp, timeout=30)
                    if result.returncode != status or b"blood trap:" in result.stderr:
                        raise AssertionError((name, cmd[0], status, result.returncode, result.stderr))
        for name, source in RUNTIME.items():
            path = Path(tmp) / f"{name}.rs"
            path.write_text(source, encoding="utf-8")
            outputs = []
            for args in (["rustc", "--edition=2021"], [driver, "build"]):
                binary = Path(tmp) / f"{name}_{len(outputs)}"
                subprocess.run([*args, path, "-o", binary], check=True, cwd=tmp, timeout=60)
                result = subprocess.run([binary], check=True, capture_output=True, cwd=tmp, timeout=5)
                outputs.append((result.stdout, result.stderr))
            if outputs[0] != outputs[1]:
                raise AssertionError((name, outputs))
    print(f"Declaration bounds matched Rust on {len(CASES)} positive, {len(CASES)} negative "
          f"and {len(RUNTIME)} runtime cases")


if __name__ == "__main__":
    main()
