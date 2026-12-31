"""Differential checks for collections, dereferencing and shared ownership."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]

words = """
use std::collections::HashMap;
fn main() {
    let mut counts = HashMap::new();
    for word in "red blue red green blue red".split_whitespace() {
        let count = counts.entry(word).or_insert(0);
        *count += 1;
    }
    *counts.entry("blue").or_default() += 3;
    let new = *counts.entry("black").or_insert(7);
    println!("{} {} {} {}", counts["red"], counts["blue"], counts["green"], new);
    println!("{}", counts.values().sum::<i32>());
}
"""
lazy = """
use std::collections::HashMap;
fn main() {
    let mut calls = 0;
    let mut m = HashMap::new();
    for key in ["a", "b", "a"] {
        m.entry(key)
            .and_modify(|n| *n += 5)
            .or_insert_with(|| { calls += 1; 30 });
    }
    m.entry("a").and_modify(|n| { *n *= 2; }).or_insert({ calls += 1; 99 });
    m.entry("b").and_modify(|n| *n -= 10);
    m.entry("none").and_modify(|n| *n = 100);
    println!("{} {} {} {}", calls, m["a"], m["b"], m.len());
}
"""
buckets = """
use std::collections::HashMap;
fn main() {
    let mut groups: HashMap<&str, Vec<i32>> = HashMap::new();
    groups.entry("east").or_default().push(1);
    groups.entry("east").or_insert_with(Vec::new).push(2);
    let west = groups.entry("west").or_insert(vec![3]);
    west.push(4);
    groups.entry("east").and_modify(|v| v.push(8)).or_default();
    println!("{:?} {:?}", groups.get("east").cloned().unwrap(), groups.get("west").cloned().unwrap());
    let mut counts = HashMap::new();
    counts.entry("a").or_insert_with(Vec::new).push(2);
    println!("{:?}", counts.get("a").cloned().unwrap());
}
"""
mutate = """
use std::collections::HashMap;
fn main() {
    let mut scores = HashMap::from([("A", 2), ("B", 9)]);
    *scores.get_mut("A").unwrap() += 10;
    let b = scores.get_mut("B").expect("present");
    *b *= 2;
    for value in scores.values_mut() { *value += 1; }
    let mut keys: Vec<_> = scores.keys().copied().collect();
    keys.sort();
    println!("{:?} {} {}", keys, scores["A"], scores["B"]);
}
"""
owned = """
use std::collections::HashMap;
fn main() {
    let mut table = HashMap::<String, String>::new();
    let name = String::from("hello");
    table.entry(name).or_insert_with(String::new).push_str("alpha");
    table.entry("hello".to_string()).and_modify(|s| s.push('!')).or_default();
    println!("{}", table.get("hello").cloned().unwrap());
    let mut widths: HashMap<String, usize> = HashMap::new();
    let n = widths.entry(String::from("three")).or_insert_with_key(|k| k.len());
    println!("{}", *n);
}
"""
fields = """
use std::collections::HashMap;
struct Stats { hits: u64 }
fn main() {
    let mut stats: HashMap<&str, Stats> = HashMap::new();
    stats.entry("logs").or_insert(Stats { hits: 2 }).hits += 4;
    let a = stats.entry("logs").or_insert(Stats { hits: 9 });
    a.hits += 1;
    println!("{}", a.hits);
}
"""
conditional = """
use std::collections::HashMap;
fn main() {
    let mut scores = HashMap::from([("A", 2)]);
    for key in ["A", "B", "B"] {
        if let Some(n) = scores.get_mut(key) {
            *n += 1;
        } else {
            scores.insert(key, 10);
        }
    }
    println!("{} {}", scores["A"], scores["B"]);
    let mut scores: Vec<_> = scores.into_values().collect();
    scores.sort();
    println!("{:?}", scores);
}
"""
debug = """
use std::collections::HashMap;
fn main() {
    let mut table = HashMap::new();
    table.entry("key").or_insert(vec![2,3]);
    println!("{table:?} {table:#?}");
    println!("{}", table.len());
}
"""
vectors = """
fn main() {
    let mut v = vec![4, 3, 1];
    v.extend([7, 6]);
    v.extend_from_slice(&[8, 9]);
    let mut tail = v.split_off(3);
    println!("{v:?} {tail:?}");
    v.append(&mut tail);
    v.resize(10, 2);
    v.resize(9, 0);
    v.retain(|n| *n % 2 == 0);
    v.sort_by_key(|n| -*n);
    println!("{v:?} {tail:?}");
}
"""
strings = r"""
fn main() {
    let mut text = String::from("Äpple:hello:Bye");
    text.reserve(16);
    text.make_ascii_uppercase();
    let tail = text.split_off(6);
    text.make_ascii_lowercase();
    println!("{text} {tail}");
    println!("{:?} {:?} {:?}", tail.split_once(':'), tail.rsplit_once(":"), tail.split_once('?'));
    let s = "A\t B\nφ　C";
    let parts: Vec<_> = s.split_ascii_whitespace().collect();
    println!("{parts:?}");
}
"""
reassign = """
fn minimum(items: &[i32]) -> &i32 {
    let mut best = &items[0];
    for item in items {
        if item < best { best = item; }
    }
    best
}
fn main() {
    let v = vec![9, -1, 10, -20, 0];
    println!("{}", minimum(&v));
}
"""

wrappers = """
use std::ops::Deref;
struct Pocket<T> { item: T }
impl<T> Deref for Pocket<T> {
    type Target = T;
    fn deref(&self) -> &Self::Target { &self.item }
}
struct Note(Pocket<String>);
impl Deref for Note {
    type Target = Pocket<String>;
    fn deref(&self) -> &Pocket<String> { &self.0 }
}
fn show(s: &str) { println!("{s}"); }
fn main() {
    let answer = Pocket { item: 42 };
    println!("{} {}", *answer, *answer.deref());
    let note = Note(Pocket { item: String::from("red blue") });
    show(&note);
    show(&(**note)[4..]);
}
"""
sharing = """
use std::rc::Rc;
enum Tree {
    Leaf(String),
    Fork(Rc<Tree>, Rc<Tree>),
    Link(Rc<Tree>),
}
fn main() {
    let leaf = Rc::new(Tree::Leaf(String::from("x")));
    let tail = Rc::new(Tree::Fork(Rc::clone(&leaf), Rc::clone(&leaf)));
    println!("{} {}", Rc::strong_count(&leaf), Rc::strong_count(&tail));
    {
        let branch = Tree::Link(Rc::new(Tree::Link(tail.clone())));
        let other = Tree::Fork(Rc::clone(&leaf), tail.clone());
        println!("{} {}", Rc::strong_count(&leaf), Rc::strong_count(&tail));
    }
    println!("{} {}", Rc::strong_count(&leaf), Rc::strong_count(&tail));
}
"""
typed = """
use std::collections::*;
fn main() {
    let mut table = HashMap::new();
    for word in "abc abc".split_ascii_whitespace() {
        table.entry(word).and_modify(|c: &mut usize| *c += 1).or_insert(1);
    }
    println!("{}", table["abc"]);
}
"""

array_keys = """
#[derive(Debug)]
struct Job { rank: u32, id: u32 }
fn main() {
    let mut jobs = [
        Job { rank: 2, id: 1 },
        Job { rank: 1, id: 2 },
        Job { rank: 2, id: 3 },
        Job { rank: 1, id: 4 },
    ];
    let mut calls = 0;
    jobs.sort_by_key(|job| { calls += 1; job.rank });
    assert!(calls > 0);
    println!("{jobs:?}");
    jobs.sort_by_key(|job| job.id);
    println!("{jobs:?}");
}
"""
large_keys = """
fn main() {
    let mut items = [22, 21, 20, 19, 18, 17, 16, 15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1];
    items.sort_by_key(|v| *v % 3);
    println!("{items:?}");
    let mut seq = vec![11, 14, 10, 13, 12, 15];
    seq.sort_by_key(|v| *v % 3);
    println!("{seq:?}");
}
"""

borrowed_strings = """
fn keep<'a>(s:&'a str)->Vec<&'a str>{vec![s,"x"]}
fn main(){let s=String::from("in");let v=keep(&s);println!("{} {}",v[0],s);}
"""

ACCEPT = [borrowed_strings, words, lazy, buckets, mutate, owned, fields, conditional, debug, vectors, strings,
          reassign, wrappers, sharing, typed, array_keys, large_keys]

REJECT = {
    "immutable": "let m = HashMap::from([(1, 2)]); m.entry(1).or_insert(0);",
    "key_type": "let mut m = HashMap::from([(1, 2)]); m.entry(false).or_default();",
    "value_type": "let mut m = HashMap::from([(1, 2)]); m.entry(1).or_insert(true);",
    "return_type": "let mut m = HashMap::from([(1, 2)]); m.entry(1).and_modify(|n| *n + 1);",
    "inference": "let mut m = HashMap::new(); m.entry(0).or_default();",
    "loan": "let mut m = HashMap::from([(1, 2)]); let a = m.entry(1).or_insert(0); m.insert(2, 4); *a += 1;",
    "capture": "let mut m = HashMap::<i32, usize>::new(); m.entry(1).or_insert_with(|| m.len());",
    "after_move": "let m = HashMap::from([(1, 2)]); for _k in m.into_keys() {} let _ = m.len();",
    "predicate": "let mut v = vec![3]; v.retain(|n| *n);",
    "append_shared": "let mut v = vec![3]; let w = vec![2]; v.append(&w);",
    "string_binding": "let t = String::new(); t.make_ascii_lowercase();",
    "array_immutable": "let a = [3, 2, 1]; a.sort_by_key(|v| *v);",
    "array_shared": "let a = [3, 2, 1]; let mut s = &a; s.sort_by_key(|v| *v);",
    "array_key_type": "let mut a = [3, 2, 1]; a.sort_by_key(|v: &bool| *v);",
}

REJECT = {name: "use std::collections::HashMap; fn main() { " + body + " }" for name, body in REJECT.items()}

DEREF = """
use std::ops::Deref;
struct Wrap<T>(T);
impl<T> Deref for Wrap<T> {
    type Target = T;
    fn deref(&self) -> &T { &self.0 }
}
"""

BAD_WRAPPERS = {
    "move_deref": DEREF + 'fn main() { let w = Wrap(String::from("x")); let s = *w; println!("{s}"); }',
    "assign_deref": DEREF + "fn main() { let mut w = Wrap(3); *w = 1; }",
    "bad_deref": DEREF.replace("self.0", "self.1") + "fn main() { let w = Wrap(3); let a = *w; }",
    "wrong_target": DEREF.replace("Target = T", "Target = bool") + "fn main() {}",
    "unequal": DEREF + "fn main() { let w = Wrap(true); let n: &i32 = &w; }",
}

REJECT.update(BAD_WRAPPERS)
REJECT["temporary_string_vector"] = """
struct Guard<'a> { values: &'a [&'a str] }
impl<'a> Drop for Guard<'a> { fn drop(&mut self) { println!("{}",self.values[0]); } }
fn guard<'a>(values:&'a [&'a str])->Guard<'a>{Guard{values}}
fn main(){let _g=guard(&vec!["hello"]);}
"""
REJECT["extend_string_slice"] = "fn leak<'a>(s:&'a str)->Vec<&'static str>{vec![s]} fn main(){}"


def run(args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, timeout=60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    driver = parser.parse_args().driver.resolve()
    os.environ.setdefault("BLOOD_TOOLCHAIN", "local")
    os.environ.setdefault("BLOOD_CALLS", "off")
    os.environ["PATH"] = str(ROOT / ".toolchain/bin") + os.pathsep + os.environ["PATH"]
    rustc = ["rustc", "--edition=2021", "-Awarnings", "-C", "overflow-checks=yes"]
    with tempfile.TemporaryDirectory(prefix="tetanus-collections-") as tmp:
        folder = Path(tmp)
        for index, source in enumerate(ACCEPT):
            path = folder / f"collection_{index}.rs"
            path.write_text(source)
            compiled = run([*rustc, path.name, "-o", "reference"], folder)
            if compiled.returncode:
                raise AssertionError(f"{path.name}: {compiled.stderr.decode()}")
            expected = run([folder / "reference"], folder)
            expected.check_returncode()
            actual = run([driver, "run", path.name], folder)
            if actual.returncode or (actual.stdout, actual.stderr) != (expected.stdout, expected.stderr):
                raise AssertionError(f"{path.name}: {expected!r} != {actual!r}")
        for name, body in REJECT.items():
            path = folder / f"{name}.rs"
            path.write_text(body)
            expected = run([*rustc, "--emit=metadata", path.name], folder)
            actual = run([driver, "check", path.name], folder)
            if expected.returncode != 1 or actual.returncode != 1 or b"blood trap:" in actual.stderr:
                raise AssertionError(f"{path.name}: expected rejection, got {expected!r} and {actual!r}")
    print(f"collections: {len(ACCEPT)} native output matches, {len(REJECT)} matching rejections")


if __name__ == "__main__":
    main()
