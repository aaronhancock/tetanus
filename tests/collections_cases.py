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

sorted_keys = """
struct Row { name: String }
fn main() {
    let rows = &[Row { name: "abc".to_string() }, Row { name: "abd".to_string() }];
    println!("{}", rows.is_sorted_by_key(|row| row.name.as_str()));
    let mut calls = 0;
    let a = [1, 1, 3, 2, 5];
    let ordered = a.is_sorted_by_key(|v| { calls += 1; *v });
    println!("{} {}", ordered, calls);
    let empty: Vec<i32> = Vec::new();
    assert!(empty.is_sorted_by_key(|v| { calls += 1; *v }));
    let one = [42];
    assert!(one.is_sorted_by_key(|v| { calls += 1; *v }));
    println!("{}", calls);
    let floats = [1.5, 2.5];
    println!("{}", floats.is_sorted_by_key(|x| *x));
}
"""
nested_patterns = """
fn main() {
    let a = ([(1, true), (2, false)], -0.5f32);
    match a {
        ([(2, _), _], _) => panic!(),
        ([(1, b), (n, false)], -0.5) => println!("{} {}", b, n),
        _ => panic!(),
    }
    let pair = ([1, 2, 3], 2);
    match pair {
        ([1, .., last], n) if n < last => println!("{}", last),
        _ => panic!(),
    }
}
"""
key_search = """
fn main() {
    let a = [1, 2, 2, 2, 5];
    let mut calls = 0;
    let hit = a.binary_search_by_key(&2, |v| { calls += 1; *v });
    println!("{} {}", hit.unwrap(), calls);
    assert_eq!(Err(4), a.binary_search_by_key(&4, |v| *v));
    assert_eq!(Err(0), a.binary_search_by_key(&0, |v| *v));
    assert_eq!(Err(5), a.binary_search_by_key(&6, |v| *v));
    let empty: Vec<i32> = Vec::new();
    assert_eq!(Err(0), empty.binary_search_by_key(&3, |v| { calls += 1; *v }));
    let bytes = [1u8, 3];
    assert_eq!(Ok(1), bytes.binary_search_by_key(&3, |v| *v));
    let k = 2;
    println!("{} {}", a.binary_search_by_key(&&k, |x| x).unwrap(), calls);
}
"""
nested_slices = """
fn inner<'a>(x: &&'a i32) -> &'a i32 { *x }
fn get(x: &i32) -> &i32 { inner(&x) }
fn first(s: &&[i32]) -> i32 { s[0] }
fn main() {
    let a = [1, 2];
    let s: &[i32] = &a;
    let r: &&[i32] = &s;
    println!("{} {} {}", first(r), r[1], *get(&7));
}
"""

boxed_loans = """
struct Pair { left: i32, right: i32 }
struct Outer { pair: Box<Pair>, other: i32 }
fn add(sum: &mut i32, value: &mut i32) { *sum += *value; *value = 0; }
fn bump(value: &mut i32) { *value += 1; }
fn main() {
    let mut p = Box::new(Pair { left: 2, right: 7 });
    let x = &mut p.left;
    let y = &mut p.right;
    add(x, y);
    println!("{} {}", p.left, p.right);
    let r = &p.left;
    let w = &mut p.right;
    *w += *r;
    println!("{} {}", r, p.right);
    let mut o = Box::new(Outer { pair: p, other: 5 });
    let a = &mut o.pair.left;
    let b = &mut *a;
    bump(b);
    *a += o.other;
    println!("{}", o.pair.left);
    let mut n = Box::new(3);
    *n += { *n = 10; 2 };
    bump(&mut *n);
    println!("{}", *n);
}
"""

boxed_index = """
fn pos()->usize { println!("index"); 1 }
fn value()->i32 { println!("value"); 5 }
fn main() {
    let x = [1, 2, 3];
    let mut b: Box<[i32; 3]> = x.into();
    b[pos()] = value();
    b[2] += b[1];
    println!("{} {} {}", x[1], b[1], b[2]);
    let mut a: Box<[i32]> = Box::new([1, 2]);
    a[1] = 7;
    let mut v = Box::new(vec![3, 4]);
    v[0] = a[1];
    println!("{} {}", a[1], v[0]);
}
"""

mutable_callbacks = """
fn run<F: Fn(&mut i32)>(f: F, x: &mut i32) { f(x); }
fn main() {
    let mut x = 1;
    let add = |v: &mut i32| *v += 2;
    let r = &mut x;
    add(r);
    add(r);
    run(|v| *v += 3, &mut x);
    let mut a = [1i8];
    let update = |v: &mut [i8; 1]| v[0] += 2;
    update(&mut a);
    println!("{} {}", x, a[0]);
}
"""
callback_context = """
fn main() {
    let s = String::from("abc");
    let f = move || match s { _ => 42 };
    drop(s);
    let x: Box<_> = 22.into();
    let a: Option<u64> = Some(3i32).map(|n| n + 1).map(|v| v as u64);
    let b: Vec<u8> = "é".into();
    let t = String::from("é");
    let c: Vec<u8> = t.into();
    println!("{} {} {} {} {}", f(), *x, a.unwrap(), b[0], c[1]);
}
"""

heap = """
use std::collections::BinaryHeap;
fn main() {
    let mut h = BinaryHeap::from([3, 1, 4, 4]);
    let top = h.peek().unwrap();
    h.push(*top);
    println!("{} {}", h.len(), h.pop().unwrap());
    println!("{:?}", h.into_sorted_vec());
    let mut q = BinaryHeap::new();
    q.push(1u64);
    q.push(9u64);
    let mut sum = 0;
    while let Some(x) = q.pop() { sum += x; }
    println!("{} {}", sum, q.is_empty());
    let mut names = BinaryHeap::from(vec![String::from("a"), String::from("b")]);
    let name = names.peek().unwrap();
    println!("{}", name);
    names.clear();
    println!("{}", names.len());
}
"""

temporary_conditions = """
struct Test(i32);
impl Drop for Test { fn drop(&mut self) { println!("drop {}", self.0); } }
impl Test { fn ok(&self) -> bool { self.0 > 0 } }
fn main() {
    let kept = Box::new(Test(9));
    let mut i = 2;
    while Test(i).ok() { println!("body"); i -= 1; }
    if Box::new(Test(1)).ok() && kept.ok() { println!("both"); }
    if Box::new(Test(0)).ok() { println!("never"); } else { println!("done"); }
}
"""

nested_reborrow = """
fn main() {
    let mut x = 1;
    let mut r = &mut x;
    let s = &mut r;
    let mut bump = || { **s += 2; };
    bump();
    println!("{}", x);
}
"""

disjoint_update = """
struct S { a: i32, b: i32 }
fn main() {
    let mut x = S { a: 1, b: 2 };
    let r = &mut x.a;
    let y = S { a: 3, ..x };
    *r = 9;
    println!("{} {} {}", x.a, y.a, y.b);
}
"""

ordered_map = """
use std::collections::BTreeMap;

#[derive(Eq, PartialEq, Ord, PartialOrd)]
struct Key { rank: i32, label: String }

fn key(rank: i32, label: &str) -> Key {
    Key { rank, label: label.to_string() }
}

fn main() {
    let mut tree = BTreeMap::new();
    assert!(tree.insert(key(2, "b"), String::from("old")).is_none());
    assert!(tree.insert(key(1, "a"), String::from("first")).is_none());
    assert!(tree.insert(key(3, "c"), String::from("last")).is_none());
    let previous = tree.insert(key(2, "b"), String::from("new"));
    println!("{} {}", previous.unwrap(), tree.contains_key(&key(2, "b")));
    for (k, v) in tree.range(key(2, "b")..=key(3, "c")) {
        println!("{} {} {}", k.rank, k.label, v);
    }
    for (k, v) in &tree {
        println!("{} {}", k.rank, v);
        break;
    }
    println!("{} {}", tree.remove(&key(1, "a")).unwrap(), tree.len());
    tree.clear();
    assert!(tree.is_empty());
}
"""

ordered_map_borrow = """
use std::collections::BTreeMap;
fn main() {
    let mut tree = BTreeMap::new();
    tree.insert(2i32, Box::new(String::from("second")));
    tree.insert(1, Box::new(String::from("first")));
    let cursor = tree.iter();
    for (&k, v) in cursor {
        println!("{} {}", k, (**v).len());
    }
    tree.insert(3, Box::new(String::from("third")));
    for (k, v) in tree.range(..3i32) { println!("{} {}", k, (**v).len()); }
}
"""

ordered_map_lookup = """
trait Score { fn score(&self) -> i32; }
impl Score for i32 { fn score(&self) -> i32 { *self } }
fn main() {
    let mut entries: std::collections::BTreeMap<i32, Box<dyn Score>> = std::collections::BTreeMap::new();
    let score: Box<dyn Score> = Box::new(10i32);
    entries.insert(3, score);
    println!("{}", entries.get(&3).unwrap().score());
    assert!(entries.get(&4).is_none());
    let mut words: std::collections::BTreeMap<String, String> = std::collections::BTreeMap::new();
    words.insert(String::from("k"), String::from("value"));
    println!("{}", words["k"].len());
}
"""

opaque_ordered_range = """
use std::collections::BTreeMap;

struct Entries { map: BTreeMap<i32, Box<String>> }

impl Entries {
    fn pairs<'a>(&'a self) -> impl Iterator<Item = (&'a i32, &'a Box<String>)> + 'a {
        self.map.range(2..=3)
    }
    fn values<'a>(&'a self) -> impl Iterator<Item = &'a Box<String>> + 'a {
        self.pairs().map(|(_, data)| data)
    }
}

fn main() {
    let mut map = BTreeMap::new();
    map.insert(3, Box::new(String::from("three")));
    map.insert(1, Box::new(String::from("one")));
    map.insert(2, Box::new(String::from("two")));
    let mut entries = Entries { map };
    let values = entries.values();
    for value in values {
        println!("{}", **value);
    }
    for (key, value) in entries.pairs() {
        println!("{} {}", key, **value);
    }
    entries.map.remove(&2);
    println!("{}", entries.values().count());
}
"""

ordered_range_forward_return = """
use std::collections::BTreeMap;
fn values(table: &BTreeMap<i32, i32>) -> impl Iterator<Item = &i32> + '_ {
    return pairs(table).map(|(_key, value)| { value });
}
fn pairs(table: &BTreeMap<i32, i32>) -> impl Iterator<Item = (&i32, &i32)> + '_ {
    table.iter()
}
fn main() {
    let mut t = BTreeMap::new();
    t.insert(3, 60);
    t.insert(1, 40);
    for v in values(&t) { println!("{}", *v); }
}
"""

typed_btree_iterators = """
use std::collections::{btree_map as tree, BTreeMap};
fn keys(map: &BTreeMap<i32, u64>) -> tree::Keys<'_, i32, u64> { map.keys() }
fn values<'a>(map: &'a BTreeMap<i32, u64>) -> tree::Values<'a, i32, u64> { map.values() }
fn pairs(map: &BTreeMap<i32, u64>) -> std::collections::btree_map::Iter<'_, i32, u64> {
    map.iter()
}
fn main() {
    let mut map = BTreeMap::new();
    map.insert(7, 20u64);
    map.insert(2, 9u64);
    map.insert(5, 11u64);
    for key in keys(&map) { println!("{}", key); }
    for value in values(&map) { println!("{}", value); }
    for (key, value) in pairs(&map) { println!("{} {}", key, value); }
}
"""

btree_method_borrow_predicate = """
use std::borrow::Borrow;
use std::collections::BTreeMap;
struct Table { map: BTreeMap<String, i32> }
impl Table {
    fn has<Q>(&self, key: &Q) -> bool
    where
        String: Borrow<Q>,
        Q: ?Sized + Ord,
    {
        self.map.contains_key(key)
    }
}
fn main() {
    let mut map = BTreeMap::new();
    map.insert(String::from("abc"), 42);
    let table = Table { map };
    let key = String::from("abc");
    println!("{} {} {}", table.has("abc"), table.has(&key), table.has("z"));
}
"""

borrowed_key_index_mut = """
use std::borrow::Borrow;
use std::collections::BTreeMap;
use std::ops::{Index, IndexMut};

struct Item { value: i32 }
struct Table<K, V> { map: Storage<K, V> }
type Storage<K, V> = BTreeMap<K, V>;
impl<Q: ?Sized + Ord> Index<&Q> for Table<String, Item> where String: Borrow<Q> {
    type Output = Item;
    fn index(&self, key: &Q) -> &Item { self.map.index(key) }
}
impl<Q: ?Sized + Ord> IndexMut<&Q> for Table<String, Item> where String: Borrow<Q> {
    fn index_mut(&mut self, key: &Q) -> &mut Item { self.map.get_mut(key).expect("missing key") }
}
fn main() {
    let mut map = BTreeMap::new();
    map.insert(String::from("a"), Item { value: 10 });
    map.insert(String::from("b"), Item { value: 6 });
    let mut table = Table { map };
    table["a"] = Item { value: 3 };
    table["b"] = Item { value: table["a"].value + 5 };
    println!("{} {}", table["b"].value, table["a"].value);
}
"""

wrapped_map_entries = """
use std::collections::{btree_map, BTreeMap};

struct Item { value: i32 }
struct Store { map: BTreeMap<String, Item> }
struct Missing<'a> { slot: btree_map::VacantEntry<'a, String, Item> }
struct Found<'a> { slot: btree_map::OccupiedEntry<'a, String, Item> }
enum Entry<'a> { Missing(Missing<'a>), Found(Found<'a>) }

impl Store {
    fn entry(&mut self, key: String) -> Entry<'_> {
        return match self.map.entry(key) {
            btree_map::Entry::Vacant(slot) => Entry::Missing(Missing { slot }),
            btree_map::Entry::Occupied(slot) => Entry::Found(Found { slot }),
        };
    }
}

impl<'a> Entry<'a> {
    fn or_insert(self, item: Item) -> &'a mut Item {
        match self {
            Entry::Missing(entry) => entry.slot.insert(item),
            Entry::Found(entry) => entry.slot.into_mut(),
        }
    }
}

fn main() {
    let mut store = Store { map: BTreeMap::new() };
    let entry = store.entry(String::from("key"));
    let item = entry.or_insert(Item { value: 2 });
    item.value += 3;
    let item = store.entry(String::from("key")).or_insert(Item { value: 42 });
    item.value *= 2;
    println!("{} {}", store.map.len(), store.map["key"].value);
}
"""

enum_map_entries = wrapped_map_entries.split("fn main()", 1)[0].replace(
    "struct Item { value: i32 }", "enum Item { Empty, Num(i32), Object(Store) }"
) + """fn insert<'a>(key: &str, data: &'a mut Item) -> &'a mut Item {
    if let Item::Empty = data {
        *data = Item::Object(Store { map: BTreeMap::new() });
    }
    match data {
        Item::Object(store) => store.entry(key.to_owned()).or_insert(Item::Empty),
        _ => panic!("bad owner"),
    }
}
fn main() {
    let mut data = Item::Empty;
    let first = insert("b", &mut data);
    *first = Item::Num(42);
    let second = insert("a", &mut data);
    *second = Item::Num(43);
    let _ = insert("b", &mut data);
    match &data {
        Item::Object(store) => {
            println!("{}", store.map.len());
            match &store.map["b"] {
                Item::Num(n) => println!("{}", n),
                _ => panic!("bad value"),
            }
        }
        _ => panic!("bad owner"),
    }
}
"""

owned_and_mutable_map_iterators = """
use std::collections::{btree_map, BTreeMap};

struct Item { value: i32 }

fn main() {
    let mut map = BTreeMap::<String, Item>::new();
    map.insert(String::from("b"), Item { value: 3 });
    map.insert(String::from("a"), Item { value: 5 });
    for (key, item) in map.iter_mut() {
        item.value += 4;
        println!("{} {}", key, item.value);
    }
    for item in map.values_mut() {
        item.value += 2;
    }
    let items: btree_map::IntoIter<String, Item> = map.into_iter();
    println!("{}", items.len());
    for (key, item) in items {
        println!("{} {}", key, item.value);
    }
}
"""

ordered_set = """
use std::collections::BTreeSet;
fn main() {
    let mut set = BTreeSet::new();
    println!("{}", set.insert(String::from("gamma")));
    println!("{}", set.insert(String::from("alpha")));
    println!("{}", set.insert(String::from("gamma")));
    println!("{}", set.insert(String::from("beta")));
    for key in &set {
        println!("{}", key);
    }
    let key = String::from("beta");
    println!("{} {} {}", set.len(), set.contains(&key), set.remove(&key));
    for key in set {
        println!("owned {}", key);
    }
}
"""

enum_slot_forwarding = enum_map_entries.split("fn insert", 1)[0] + """trait Selector {
    fn insert<'a>(&self, data: &'a mut Item) -> &'a mut Item;
    fn lookup<'a>(&self, data: &'a mut Item) -> Option<&'a mut Item>;
}
impl Store {
    fn get_mut(&mut self, key: &str) -> Option<&mut Item> { self.map.get_mut(key) }
}
impl Selector for str {
    fn insert<'a>(&self, data: &'a mut Item) -> &'a mut Item {
        if let Item::Empty = data {
            *data = Item::Object(Store { map: BTreeMap::new() });
        }
        match data {
            Item::Object(store) => store.entry(self.to_owned()).or_insert(Item::Empty),
            _ => panic!("bad owner"),
        }
    }
    fn lookup<'a>(&self, data: &'a mut Item) -> Option<&'a mut Item> {
        match data {
            Item::Object(store) => store.get_mut(self),
            _ => None,
        }
    }
}
impl Selector for String {
    fn insert<'a>(&self, data: &'a mut Item) -> &'a mut Item { self[..].insert(data) }
    fn lookup<'a>(&self, data: &'a mut Item) -> Option<&'a mut Item> { self[..].lookup(data) }
}
fn read(item: &Item) -> i32 {
    match item { Item::Num(n) => *n, _ => -1 }
}
fn main() {
    let mut data = Item::Empty;
    let key = String::from("first");
    let second = String::from("second");
    assert!(key.lookup(&mut data).is_none());
    let one = key.insert(&mut data);
    *one = Item::Num(10);
    let two = second.insert(&mut data);
    *two = Item::Num(11);
    let first = key.lookup(&mut data).unwrap();
    *first = Item::Num(42);
    let other = second.insert(&mut data);
    *other = Item::Num(43);
    match &data {
        Item::Object(store) => println!("{} {}", read(&store.map[&key]), read(&store.map[&second])),
        _ => panic!("bad owner"),
    }
}
"""

enum_map_lookup = """
use std::collections::BTreeMap;
enum Item { Number(u8), Text(String) }
fn lookup(map: &BTreeMap<u8, Item>, key: u8) -> Option<&Item> { map.get(&key) }
fn show(item: Option<&Item>) {
    match item {
        Some(Item::Number(number)) => println!("{}", number),
        Some(Item::Text(text)) => println!("{}", text),
        None => println!("missing"),
    }
}
fn main() {
    let mut map: BTreeMap<u8, Item> = BTreeMap::new();
    map.insert(1, Item::Number(42));
    map.insert(2, Item::Text(String::from("text")));
    let number = lookup(&map, 1);
    show(number);
    show(lookup(&map, 2));
    show(lookup(&map, 9));
}
"""

ACCEPT = [enum_map_lookup, ordered_set, wrapped_map_entries, enum_map_entries, enum_slot_forwarding, owned_and_mutable_map_iterators, typed_btree_iterators, btree_method_borrow_predicate, borrowed_key_index_mut, opaque_ordered_range, ordered_range_forward_return, ordered_map, ordered_map_borrow, ordered_map_lookup, nested_reborrow, disjoint_update, heap, temporary_conditions, mutable_callbacks, callback_context, nested_patterns, sorted_keys, boxed_loans, boxed_index, key_search, nested_slices, borrowed_strings, words, lazy, buckets, mutate, owned, fields, conditional, debug, vectors, strings,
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
REJECT["borrowed_enum_in_map"] = enum_map_lookup.replace(
    "show(number);", "map.insert(1, Item::Number(9)); show(number);"
)

REJECT["btree_iterator_type_mismatch"] = """
use std::collections::{btree_map, BTreeMap};
fn main() {
    let map: BTreeMap<i32, i32> = BTreeMap::new();
    let _: btree_map::Keys<'_, i32, i32> = map.values();
}
"""

REJECT["enum_entry_alias"] = enum_map_entries.replace(
    "*first = Item::Num(42);", 'let next = insert("z", &mut data); *first = Item::Num(42);'
)
REJECT["enum_entry_replacement_in_rhs"] = enum_map_entries.replace(
    "*first = Item::Num(42);", "*first = { data = Item::Empty; Item::Num(42) };"
)
REJECT["enum_entry_key_borrows_mutable_owner"] = enum_map_entries.split("fn main()", 1)[0].replace(
    "enum Item { Empty, Num(i32), Object(Store) }",
    "enum Item { Empty, Num(i32), Text(String), Object(Store) }",
) + """
fn text(item: &Item) -> &str {
    match item { Item::Text(s) => s.as_str(), _ => "" }
}
fn main() {
    let mut data = Item::Text(String::from("key"));
    let key = text(&data);
    let value = insert(key, &mut data);
    *value = Item::Num(42);
}
"""
REJECT["enum_entry_wrong_lifetime"] = enum_map_entries.replace(
    "fn insert<'a>(key: &str, data: &'a mut Item)",
    "fn insert<'a, 'b>(key: &str, data: &'b mut Item)",
)

REJECT["forwarded_enum_slot_preserves_exclusive_borrow"] = enum_slot_forwarding.replace(
    "    *one = Item::Num(10);",
    "    let other = second.insert(&mut data); *other = Item::Num(0); *one = Item::Num(10);",
)
REJECT["wrapped_map_entry_keeps_exclusive_loan"] = wrapped_map_entries.replace(
    "    let item = entry.or_insert",
    '    let _second = store.entry(String::from("key"));\n    let item = entry.or_insert',
)

REJECT["mutable_map_iterator_keeps_exclusive_loan"] = owned_and_mutable_map_iterators.replace(
    "        item.value += 4;",
    "        let _ = map.len();\n        item.value += 4;",
)

REJECT["btree_iterator_outlives_map"] = """
use std::collections::{btree_map, BTreeMap};
fn values<'a, 'b>(map: &'b BTreeMap<i32, u64>) -> btree_map::Values<'a, i32, u64> {
    map.values()
}
fn main() {}
"""

REJECT["unsatisfied_btree_method_borrow_predicate"] = btree_method_borrow_predicate.replace(
    "table.has(\"abc\")", "table.has(&7)"
)

REJECT["borrowed_key_index_mut_conflicting_loan"] = borrowed_key_index_mut.replace(
    'table["a"] = Item { value: 3 };',
    'let held = &table["a"]; table["a"] = Item { value: 3 }; println!("{}", held.value);',
)

REJECT["ordered_map_live_cursor"] = """
use std::collections::BTreeMap;
fn main() {
    let mut tree = BTreeMap::new();
    tree.insert(2i32, Box::new(String::from("second")));
    tree.insert(1, Box::new(String::from("first")));
    let cursor = tree.iter();
    tree.clear();
    for (&k, v) in cursor {
        println!("{} {}", k, (**v).len());
    }
    tree.insert(3, Box::new(String::from("third")));
    for (k, v) in tree.range(..3i32) { println!("{} {}", k, (**v).len()); }
}
"""
REJECT["ordered_map_ambiguous_range"] = """
fn main(){let m=std::collections::BTreeMap::<String,i32>::new(); for _ in m.range(..) {}}
"""
REJECT["ordered_map_float_key"] = """
use std::collections::BTreeMap;
fn main() { let mut map = BTreeMap::new(); map.insert(1.0f32, 2i32); }
"""
REJECT["ordered_set_key_without_ord"] = """
use std::collections::BTreeSet;
struct Key { value: i32 }
fn main() { let mut set = BTreeSet::new(); set.insert(Key { value: 7 }); }
"""
REJECT["linked_list_live_front_loan"] = """
use std::collections::LinkedList;
fn main() {
    let mut list = LinkedList::new();
    list.push_back(String::from("front"));
    let front = list.front().unwrap();
    list.pop_front();
    println!("{}", front);
}
"""
REJECT["unbounded_heap_in_unused_function"] = """
use std::collections::BinaryHeap;
fn top<T>(mut heap: BinaryHeap<T>) -> Option<T> { heap.pop() }
fn main() {}
"""
REJECT["unbounded_heap_in_tuple"] = """
use std::collections::BinaryHeap;
fn top<T>(heap: BinaryHeap<T>) -> Option<T> {
    let mut tuple = (heap,);
    tuple.0.pop()
}
fn main() {
    let mut heap = BinaryHeap::new();
    heap.push(7);
    let _ = top(heap);
}
"""
REJECT["ordered_map_escaping_value"] = """
use std::collections::BTreeMap;
fn bad() -> BTreeMap<i32, &'static String> {
    let text = String::new();
    let mut tree = BTreeMap::new();
    tree.insert(1, &text);
    tree
}
fn main() {}
"""

REJECT["opaque_ordered_range_escape"] = """
use std::collections::BTreeMap;
fn bad() -> impl Iterator<Item = (&'static i32, &'static i32)> {
    let mut table = BTreeMap::new();
    table.insert(1, 2);
    table.iter()
}
fn main() { let _ = bad(); }
"""
REJECT["opaque_ordered_range_outlives"] = """
use std::collections::BTreeMap;
fn bad<'a>(table: &'a BTreeMap<i32, i32>) -> impl Iterator<Item = (&'a i32, &'a i32)> + 'static {
    table.iter()
}
fn main() {}
"""
REJECT["opaque_ordered_range_live_loan"] = opaque_ordered_range.replace("let values = entries.values();", "let values = entries.values(); entries.map.clear();")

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
REJECT["immutable_alias"] = nested_reborrow.replace("let mut r", "let r")
REJECT["captured_alias"] = nested_reborrow.replace("bump();", "x = 3; bump();")
REJECT["borrowed_update"] = disjoint_update.replace("a: 3", "b: 3")
for name, body in {
    "heap_live_peek": 'let p=h.peek().unwrap(); h.pop(); println!("{}",p);',
    "heap_consume": 'let v=h.into_sorted_vec(); println!("{}",h.len());',
    "heap_shared": "let q=&h; q.clear();",
    "heap_wrong_value": "h.push(true);",
}.items():
    REJECT[name] = ("use std::collections::BinaryHeap; fn main(){let mut h=BinaryHeap::from(vec![1,2]);"
                    + body + "}")
REJECT["callback_capture"] = 'fn main(){let mut x=1;let f=|n:&mut i32|{*n+=x;};f(&mut x);}'
REJECT["callback_alias"] = 'fn main(){let mut x=1;let f=|n:&mut i32,k:&mut i32|*n+=*k;f(&mut x,&mut x);}'
REJECT["callback_shared_second"] = 'fn main(){let mut x=1;let f=|n:&mut i32,k:&i32|*n+=*k;f(&mut x,&x);}'
REJECT["callback_shared_first"] = 'fn main(){let mut x=1;let f=|k:&i32,n:&mut i32|*n+=*k;f(&x,&mut x);}'
REJECT["boxed_overflow"] = 'fn main(){let x:Box<u8>=300.into();}'
REJECT["bytes_moved"] = 'fn main(){let s=String::from("abc");let b:Vec<u8>=s.into();println!("{}",s);}'
REJECT["callback_escape"] = 'fn main(){let mut x=1;let f=|a:&mut i32|a;let _=f(&mut x);}'
REJECT["nested_array_length"] = "fn main(){match ([1,2],0){([a,b,c],_)=>(),_=>()}}"
REJECT["nested_array_type"] = "fn main(){match ([1,2],0){([true,_],_)=>(),_=>()}}"
REJECT["nested_array_duplicate"] = "fn main(){match ([1,2],0){([x,x],_)=>()}}"
REJECT["nested_array_partial"] = "fn main(){match ([1,2],0){([1,_],_)=>()}}"
REJECT["sorted_receiver_write"] = "fn main(){let mut v=vec![1,2];v.is_sorted_by_key(|x|{v.push(1);*x});}"
REJECT["boxed_live_shared"] = """
struct Pair { x: i32, y: i32 }
fn main() { let mut p = Box::new(Pair { x: 1, y: 2 }); let r = &p.x; p.x = 3; println!("{}", r); }
"""
REJECT["boxed_alias"] = """
struct Pair { x: i32, y: i32 }
fn add(x: &mut i32, y: &mut i32) { *x += *y; }
fn main() { let mut p = Box::new(Pair { x: 1, y: 2 }); add(&mut p.x, &mut p.x); }
"""
REJECT["boxed_moved_reference"] = """
struct Pair { x: i32, y: i32 }
fn main() { let mut p = Box::new(Pair { x: 1, y: 2 }); let a = &mut p.x; let b = a; *a += *b; }
"""
REJECT["boxed_immutable"] = "fn main(){let b=Box::new([1,2]);b[0]=4;}"
REJECT["boxed_loan"] = 'fn main(){let mut a=Box::new([1,2]);let b=&a[1];a[1]=4;println!("{}",b);}'
REJECT["boxed_move"] = 'fn main(){let a=String::from("abc");let b:Box<String>=a.into();println!("{}",a);}'
REJECT["search_bad_key"] = "fn main(){let a=[1,2];let r=a.binary_search_by_key(&2,|v|true);}"
REJECT["search_unordered"] = "fn main(){let a=[1,2];let r=a.binary_search_by_key(&2.0,|v|2.0);}"
REJECT["search_key_mutation"] = """
fn main(){let mut k=1;let a=[1,2];let r=a.binary_search_by_key(&k,|v|{k+=1;*v});}
"""
REJECT["search_receiver_mutation"] = """
fn main(){let mut a=vec![1,2];let r=a.binary_search_by_key(&1,|v|{a.push(3);*v});}
"""
REJECT["nested_wrong_lifetime"] = "fn bad<'a,'b>(x:&&'a i32)->&'b i32{*x} fn main(){}"
REJECT["search_key_overflow"] = "fn main(){let a=[1u8,3];let x=a.binary_search_by_key(&300,|v|*v);}"
REJECT["nested_slice_escape"] = "fn bad(v:&[i32])->&&[i32]{&v} fn main(){}"
REJECT["nested_slice_write"] = "fn main(){let a=[1,2];let s:&[i32]=&a;let r:&&[i32]=&s;r[0]=3;}"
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
