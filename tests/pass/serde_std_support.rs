use core::cmp::Reverse;
use std::collections::{BTreeMap, BinaryHeap, HashMap, LinkedList, VecDeque};
use std::ffi::{CString, OsString};
use std::fmt::{self, Write};
use std::hash::{BuildHasher, RandomState};
use std::num::{NonZeroI32, Saturating, Wrapping};
use std::ops::{Bound, RangeInclusive};
use std::os::unix::ffi::{OsStrExt, OsStringExt};
use std::sync::RwLock;
use std::time::{Duration, UNIX_EPOCH};

fn map_len<S: BuildHasher>(map: &std::collections::HashMap<u32, i32, S>) -> usize {
    map.len()
}

const LABELS: &[&str] = &["list", "deque"];

enum Node {
    Empty,
    Name(String),
    Table(BTreeMap<String, Node>),
}

static EMPTY: Node = Node::Empty;

fn node_len(#[allow(unused_variables)] unused: usize, node: &Node) -> usize {
    match node {
        Node::Empty => 0,
        Node::Name(name) => name.len(),
        Node::Table(table) => table.len(),
    }
}

fn heap_max<T>(mut heap: BinaryHeap<T>) -> T
where
    T: Ord,
{
    heap.pop().unwrap()
}

fn collections() {
    let mut heap = BinaryHeap::new();
    heap.push(9);
    heap.push(17);
    heap.push(5);
    println!("heap {}", heap_max(heap));

    let mut list = LinkedList::new();
    list.push_back(String::from("back"));
    list.push_front(String::from("front"));
    println!("{} {} {}", LABELS[0], list.pop_front().unwrap(), list.pop_back().unwrap());

    let mut deque = VecDeque::<u16>::with_capacity(3);
    deque.push_front(9);
    deque.push_back(4);
    deque.push_front(7);
    println!("{} {} {} {}", LABELS[1], deque.pop_front().unwrap(),
        deque.pop_back().unwrap(), deque.pop_front().unwrap());
}

fn parse<T: std::str::FromStr>(value: &str) -> Result<T, T::Err> {
    value.parse()
}

fn interval_width(interval: &RangeInclusive<u8>) -> u8 {
    *interval.end() - *interval.start()
}

fn bound_value(bound: Bound<u8>) -> u8 {
    match bound {
        Bound::Included(value) => value,
        Bound::Excluded(value) => value + 1,
        Bound::Unbounded => 0,
    }
}

fn time_and_bounds() {
    let mut state = RwLock::new(7);
    let first = *state.read().unwrap();
    *state.get_mut().unwrap() += 5;
    println!("{} {}", first, state.into_inner().unwrap());

    let duration = Duration::new(2, 1_200_000_000);
    let later = UNIX_EPOCH.checked_add(duration).unwrap();
    let elapsed = later.duration_since(UNIX_EPOCH).unwrap();
    println!("{} {}", elapsed.as_secs(), elapsed.subsec_nanos());

    let interval: RangeInclusive<u8> = 2..=9;
    println!("{} {}", interval_width(&interval), bound_value(Bound::Excluded(8)));
    println!("{} {}", parse::<u16>("42").unwrap(), parse::<u16>("-1").is_err());
}

struct Counter {
    len: usize,
}

impl Write for Counter {
    fn write_str(&mut self, value: &str) -> fmt::Result {
        if self.len + value.len() > 3 {
            return Err(fmt::Error);
        }
        self.len += value.len();
        Ok(())
    }
}

fn formatting() {
    let text = format_args!("a{{b}}");
    println!("{}", text.as_str().unwrap());

    let mut counter = Counter { len: 0 };
    let first = counter.write_str("é").is_ok();
    let overflow = counter.write_str("xx").is_err();
    let last = counter.write_str("!").is_ok();
    println!("{} {} {} {}", first, overflow, last, counter.len);
}

fn main() {
    assert_eq!(node_len(0, &EMPTY), 0);
    assert_eq!(node_len(0, &Node::Name(String::from("abc"))), 3);
    assert_eq!(node_len(0, &Node::Table(BTreeMap::new())), 0);
    collections();
    let mut map: HashMap<u32, i32, RandomState> = HashMap::new();
    map.insert(4, 9);
    println!("{}", map_len(&map));

    let low = Reverse(i8::MIN);
    let high = Reverse(i8::MAX);
    println!("{} {} {}", low > high, low.0, high.0);
    println!("{} {}", (Saturating(250u8) + Saturating(30u8)).0,
                      (Wrapping(253u8) + Wrapping(9u8)).0);
    println!("{} {}", NonZeroI32::new(0).is_none(), NonZeroI32::new(-7).unwrap().get());

    let bytes = CString::new(vec![255u8, 65]).unwrap();
    let view = bytes.as_c_str();
    let terminated = view.to_bytes_with_nul();
    println!("{:?}", terminated);
    let error = CString::new(vec![255u8, 0, 65]).unwrap_err();
    println!("{} {:?}", error.nul_position(), error.into_vec());

    let filename = OsString::from_vec(vec![255u8, 0, 128, 88]);
    let view = filename.as_os_str();
    println!("{:?}", view.as_bytes());
    println!("{:?}", filename.into_vec());
    time_and_bounds();
    formatting();
}
