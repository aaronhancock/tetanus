"""Differential checks for Rust implementation lookup and associated types."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

VALID = {
    "blanket": """
trait Source {
    fn number(&self) -> i32;
}
trait Double {
    fn twice(&self) -> i32;
}
impl<T: Source> Double for T {
    fn twice(&self) -> i32 {
        self.number() * 2
    }
}
struct X(i32);
impl Source for X {
    fn number(&self) -> i32 {
        self.0
    }
}
fn run<U: Double>(x: &U) -> i32 {
    x.twice()
}
fn main() {
    println!("{} {}", X(4).twice(), run(&X(5)));
}
""",
    "generic_owner": """
trait Read<T> {
    fn read(&self) -> T;
}
struct Wrap<T>(T);
impl<T: Copy> Read<T> for Wrap<T> {
    fn read(&self) -> T {
        self.0
    }
}
fn run<T, U>(x: &U) -> T
where
    U: Read<T>,
{
    x.read()
}
fn main() {
    let n = run(&Wrap(5));
    println!("{} {}", n, run(&Wrap(false)));
}
""",
    "generic_where": """
trait Read<T> {
    fn read(&self) -> T;
}
struct Wrap<T>(T);
impl<T: Copy> Read<T> for Wrap<T> {
    fn read(&self) -> T {
        self.0
    }
}
fn run<T: Copy>(x: &Wrap<T>) -> T
where
    Wrap<T>: Read<T>,
{
    x.read()
}
fn main() {
    println!("{} {}", run(&Wrap(5)), run(&Wrap(false)));
}
""",
    "super": """
trait Score {
    fn score(&self) -> i32;
}
trait Extra: Score {
    fn more(&self) -> i32 {
        self.score() + 1
    }
}
struct Wrap<T>(T);
impl<T: Score> Score for Wrap<T> {
    fn score(&self) -> i32 {
        self.0.score() * 2
    }
}
impl<T: Score> Extra for Wrap<T> {}
impl Score for i32 {
    fn score(&self) -> i32 {
        *self
    }
}
fn ask<T: Extra>(v: &T) -> i32 {
    v.more()
}
fn main() {
    println!("{}", ask(&Wrap(Wrap(7))));
}
""",
    "derive_parent": """
trait Score: Copy {
    fn score(self) -> i32;
}
#[derive(Clone, Copy)]
struct N(i32);
impl Score for N {
    fn score(self) -> i32 {
        self.0
    }
}
fn main() {
    println!("{}", N(3).score());
}
""",
    "super_generic": """
trait Score<T> {
    fn score(&self) -> T;
}
trait Extra<T>: Score<T> {
    fn more(&self) -> T {
        self.score()
    }
}
struct N(i32);
impl Score<i32> for N {
    fn score(&self) -> i32 {
        self.0
    }
}
impl Extra<i32> for N {}
fn main() {
    println!("{}", N(3).more());
}
""",
    "projection": """
trait Source {
    type Item;
    fn read(&self) -> Self::Item;
}
struct N(i32);
impl Source for N {
    type Item = i32;
    fn read(&self) -> Self::Item {
        self.0
    }
}
fn take<T: Source>(value: &T) -> T::Item {
    value.read()
}
fn main() {
    println!("{}", take(&N(23)));
}
""",
    "projection_equality": """
trait Source {
    type Item;
    fn read(&self) -> Self::Item;
}
struct N(i32);
impl Source for N {
    type Item = i32;
    fn read(&self) -> Self::Item {
        self.0
    }
}
fn take<T: Source<Item = i32>>(value: &T) -> i32 {
    value.read()
}
fn main() {
    println!("{}", take(&N(23)));
}
""",
    "ufcs": """
trait Score {
    fn score(&self) -> i32;
}
struct N(i32);
struct X;
impl Score for N {
    fn score(&self) -> i32 {
        self.0
    }
}
impl Score for X {
    fn score(&self) -> i32 {
        8
    }
}
fn main() {
    println!("{} {}", Score::score(&N(3)), Score::score(&X));
}
""",
    "specialized": """
trait Read<T> {
    fn read(&self) -> T;
}
struct Flag;
impl Read<bool> for Flag {
    fn read(&self) -> bool {
        true
    }
}
impl Read<i32> for Flag {
    fn read(&self) -> i32 {
        4
    }
}
fn take<T: Read<bool>>(x: &T) -> bool {
    x.read()
}
fn main() {
    println!("{} {}", take(&Flag), <Flag as Read<i32>>::read(&Flag));
}
""",
    "projection_generic": """
trait Source {
    type Item;
    fn read(&self) -> Self::Item;
}
struct Slot<T>(T);
impl<T: Copy> Source for Slot<T> {
    type Item = T;
    fn read(&self) -> Self::Item {
        self.0
    }
}
fn project<T: Source>(slot: &T) -> Option<T::Item> {
    let value: T::Item = slot.read();
    Some(value)
}
fn require<T, U>(slot: &T) -> U
where
    T: Source<Item = U>,
{
    slot.read()
}
fn main() {
    let n = Slot(29);
    println!("{} {}", project(&n).unwrap(), require(&Slot(false)));
}
""",
    "explicit_projection": """
trait Source {
    type Item;
    fn read(&self) -> Self::Item;
}
struct Slot(i32);
impl Source for Slot {
    type Item = i32;
    fn read(&self) -> Self::Item {
        self.0
    }
}
fn project<T: Source>(slot: &T) -> <T as Source>::Item {
    slot.read()
}
fn concrete(slot: &Slot) -> <Slot as Source>::Item {
    slot.read()
}
fn main() {
    let x: <Slot as Source>::Item = concrete(&Slot(7));
    println!("{}", project(&Slot(x + 1)));
}
""",
    "ambiguous_projection_qualified": """
trait Number {
    type Value;
    fn number(&self) -> Self::Value;
}
trait Flag {
    type Value;
    fn flag(&self) -> Self::Value;
}
struct Slot(i32);
impl Number for Slot {
    type Value = i32;
    fn number(&self) -> Self::Value {
        self.0
    }
}
impl Flag for Slot {
    type Value = bool;
    fn flag(&self) -> Self::Value {
        self.0 > 0
    }
}
fn view<T: Number + Flag>(slot: &T) -> (<T as Number>::Value, <T as Flag>::Value) {
    (slot.number(), slot.flag())
}
fn main() {
    let (n, b) = view(&Slot(5));
    println!("{} {}", n, b);
}
""",
    "diamond": """
trait Base {
    fn score(&self) -> i32;
}
trait Left: Base {}
trait Right: Base {}
trait Both: Left + Right {}
struct Value(i32);
impl Base for Value {
    fn score(&self) -> i32 {
        self.0
    }
}
impl Left for Value {}
impl Right for Value {}
impl Both for Value {}
fn score(v: &dyn Both) -> i32 {
    v.score()
}
fn main() {
    println!("{}", score(&Value(15)));
}
""",
    "conditional_disjoint": """
trait Source {}
trait Left {
    fn key(&self) -> i32;
}
trait Right {
    fn key(&self) -> i32;
}
struct Slot;
impl<T: Source> Left for T {
    fn key(&self) -> i32 {
        2
    }
}
impl Right for Slot {
    fn key(&self) -> i32 {
        7
    }
}
fn main() {
    println!("{}", Slot.key());
}
""",
}

INVALID = {
    "bad_parent": """
trait Score<T> {}
trait Extra<T>: Score<T> {}
struct N;
impl Score<bool> for N {}
impl Extra<i32> for N {}
fn main() {}
""",
    "bad_cycle": """
trait A: B {}
trait B: A {}
fn main() {}
""",
    "bad_ref": """
trait Flag {}
struct X;
impl Flag for X {}
fn f<T: Flag>(_: T) {}
fn main() {
    f(&X);
}
""",
    "bad_bound": """
trait A {}
trait S<T: A> {}
struct W;
impl S<i32> for W {}
fn main() {}
""",
    "bad_dup": """
trait A {}
struct X;
impl<T> A for T {}
impl A for X {}
fn main() {}
""",
    "bad_pattern": """
trait A {}
struct X<T>(T);
impl<T> A for X<Vec<T>> {}
fn f<T: A>(_: T) {}
fn main() {
    f(X(1));
}
""",
    "bad_missing": """
trait S: Missing {}
fn main() {}
""",
    "bad_equality": """
trait Source {
    type Item;
}
struct N;
impl Source for N {
    type Item = bool;
}
fn read<T: Source<Item = i32>>(value: &T) {}
fn main() {
    read(&N);
}
""",
    "bad_ambiguous_projection": """
trait Left {
    type Item;
}
trait Right {
    type Item;
}
struct N;
impl Left for N {
    type Item = bool;
}
impl Right for N {
    type Item = bool;
}
fn read<T: Left + Right>(value: &T) -> T::Item {
    true
}
fn main() {
    read(&N);
}
""",
    "bad_unrelated_projection": """
trait Source {
    type Item;
}
trait Flag {}
struct N;
impl Source for N {
    type Item = bool;
}
impl Flag for N {}
fn read<T: Flag>(value: &T) -> T::Item {
    true
}
fn main() {
    read(&N);
}
""",
    "bad_dyn": """
trait A {
    fn n(&self) -> i32;
}
trait B {
    fn n(&self) -> i32;
}
trait All: A + B {}
struct N;
impl A for N {
    fn n(&self) -> i32 {
        1
    }
}
impl B for N {
    fn n(&self) -> i32 {
        2
    }
}
impl All for N {}
fn read(value: &dyn All) -> i32 {
    value.n()
}
fn main() {
    read(&N);
}
""",
    "bad_blanket": """
trait A {}
trait B {}
struct N;
impl<T: A> B for T {}
fn require<T: B>(_: T) {}
fn main() {
    require(N);
}
""",
    "bad_dup_eq": """
trait A {
    type Item;
}
struct N;
impl A for N {
    type Item = i32;
}
fn f<T: A<Item = i32, Item = bool>>(_: T) {}
fn main() {
    f(N);
}
""",
    "bad_repeat": """
trait A {}
struct Pair<T, U>(T, U);
impl<T> A for Pair<T, T> {}
fn f<T: A>(_: T) {}
fn main() {
    f(Pair(1, false));
}
""",
}


def check(driver, work, name, text, valid):
    path = work / f"{name}.rs"
    path.write_text(text, encoding="utf-8")
    rust, actual = work / "rust", work / "actual"
    commands = [
        ["rustc", "--edition=2021", "-Awarnings", path, "-o", rust],
        [driver, "build", path, "-o", actual] if valid else [driver, "check", path],
    ]
    for cmd in commands:
        result = subprocess.run(cmd, cwd=work, capture_output=True, timeout=60)
        if result.returncode != int(not valid) or b"blood trap:" in result.stderr:
            raise AssertionError((name, cmd[0], result.returncode, result.stderr))
    if valid:
        expected = subprocess.run([rust], check=True, capture_output=True, cwd=work, timeout=5)
        got = subprocess.run([actual], check=True, capture_output=True, cwd=work, timeout=5)
        assert (expected.stdout, expected.stderr) == (got.stdout, got.stderr), (name, expected, got)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    driver = parser.parse_args().driver.resolve()
    with tempfile.TemporaryDirectory(prefix="tetanus-traits-") as tmp:
        for name, source in {**VALID, **INVALID}.items():
            check(driver, Path(tmp), name, source, name in VALID)
    print(f"Traits: {len(VALID)} runtime matches and {len(INVALID)} matching rejections")


if __name__ == "__main__":
    main()
