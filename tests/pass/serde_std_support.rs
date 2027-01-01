use core::cmp::Reverse;
use std::borrow::Cow;
use std::collections::btree_map;
use std::collections::{BTreeMap, BTreeSet, BinaryHeap, HashMap, LinkedList, VecDeque};
use std::ffi::{CString, OsString};
use std::fmt::{self, Debug, Write};
use std::hash::{BuildHasher, RandomState};
use std::io::Write as IoWrite;
use std::num::{NonZeroI32, Saturating, Wrapping};
use std::ops::{Bound, RangeInclusive};
use std::os::unix::ffi::{OsStrExt, OsStringExt};
use std::sync::RwLock;
use std::time::{Duration, UNIX_EPOCH};

fn map_len<S: BuildHasher>(map: &std::collections::HashMap<u32, i32, S>) -> usize {
    map.len()
}

const LABELS: &[&str] = &["list", "deque"];

struct MapEntry<T> { value: T }

impl Clone for MapEntry<u64> {
    fn clone(&self) -> Self { MapEntry { value: self.value.clone() } }
}

fn clone_map() {
    let mut original: BTreeMap<u8, MapEntry<u64>> = BTreeMap::new();
    original.insert(1, MapEntry { value: 42 });
    let mut copy: BTreeMap<u8, MapEntry<u64>> = BTreeMap::new();
    copy.clone_from(&original);
    assert_eq!(copy.remove(&1).unwrap().value, 42);
    assert_eq!(original.clone().len(), 1);
    assert_eq!(original.len(), 1);
}

impl PartialEq for MapEntry<u64> {
    fn eq(&self, other: &Self) -> bool { self.value % 10 == other.value % 10 }
}

fn compare_maps() {
    let mut left: BTreeMap<u8, Option<(MapEntry<u64>, Vec<i32>)>> = BTreeMap::new();
    left.insert(3, Some((MapEntry { value: 1 }, vec![1, 2])));
    left.insert(1, None);
    let mut right: BTreeMap<u8, Option<(MapEntry<u64>, Vec<i32>)>> = BTreeMap::new();
    right.insert(1, None);
    right.insert(3, Some((MapEntry { value: 11 }, vec![1, 2])));
    assert!(left.eq(&right));
    assert!((&left) == (&right));
    right.insert(3, Some((MapEntry { value: 12 }, vec![1, 2])));
    assert!(left.ne(&right));
    assert!(left != right);
}

struct DebugTable { entries: BTreeMap<u8, Vec<i32>> }

impl Debug for DebugTable {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        self.entries.fmt(formatter)
    }
}

fn format_ordered_collections() {
    let mut entries: BTreeMap<u8, Vec<i32>> = BTreeMap::new();
    entries.insert(3, vec![4, 5]);
    entries.insert(1, vec![2]);
    let table = DebugTable { entries };
    assert_eq!(format!("{:?}", table), "{1: [2], 3: [4, 5]}");
    assert_eq!(format!("{:#?}", table), "{\n    1: [\n        2,\n    ],\n    3: [\n        4,\n        5,\n    ],\n}");
    let mut set = BTreeSet::new();
    set.insert(4);
    set.insert(2);
    let mut same = BTreeSet::new();
    same.insert(2);
    same.insert(4);
    assert!(set == same);
    assert_eq!(format!("{:?}", set), "{2, 4}");
}

struct Payload { value: String }
struct Vacant<'a> { inner: btree_map::VacantEntry<'a, String, Payload> }
struct Occupied<'a> { inner: btree_map::OccupiedEntry<'a, String, Payload> }
enum Entry<'a> { Vacant(Vacant<'a>), Occupied(Occupied<'a>) }
impl<'a> Vacant<'a> {
    fn key(&self) -> &String { self.inner.key() }
}
impl<'a> Occupied<'a> {
    fn key(&self) -> &String { self.inner.key() }
    fn get(&self) -> &Payload { self.inner.get() }
    fn insert(&mut self, value: Payload) -> Payload { self.inner.insert(value) }
    fn remove(self) -> Payload { self.inner.remove() }
}
impl<'a> Entry<'a> {
    fn key(&self) -> &String {
        match self {
            Entry::Vacant(e) => e.key(),
            Entry::Occupied(e) => e.key(),
        }
    }
}
struct Store { map: BTreeMap<String, Payload> }
impl Store {
    fn entry(&mut self, key: String) -> Entry<'_> {
        match self.map.entry(key) {
            btree_map::Entry::Vacant(inner) => Entry::Vacant(Vacant { inner }),
            btree_map::Entry::Occupied(inner) => Entry::Occupied(Occupied { inner }),
        }
    }
}
impl<'a> IntoIterator for &'a Store {
    type Item = (&'a String, &'a Payload);
    type IntoIter = btree_map::Iter<'a, String, Payload>;

    fn into_iter(self) -> Self::IntoIter {
        self.map.iter()
    }
}

fn check_entry_wrappers() {
    let mut table = Store { map: BTreeMap::new() };
    let vacant = table.entry(String::from("a"));
    assert_eq!(vacant.key(), "a");
    table.map.insert(String::from("b"), Payload { value: String::from("kept") });
    let occupied = table.entry(String::from("b"));
    assert_eq!(occupied.key(), "b");
    match &occupied {
        Entry::Occupied(e) => assert_eq!(e.get().value, "kept"),
        Entry::Vacant(_) => panic!("expected occupied entry"),
    }
    let removed = match occupied {
        Entry::Occupied(mut e) => {
            let old = e.insert(Payload { value: String::from("updated") });
            assert_eq!(old.value, "kept");
            e.remove()
        }
        Entry::Vacant(_) => panic!("expected occupied entry"),
    };
    assert_eq!(removed.value, "updated");
    assert_eq!(table.map.len(), 0);

    table.map.insert(String::from("key"), Payload { value: String::from("value") });
    let borrowed = &table;
    let mut iter = borrowed.into_iter();
    let (key, value) = iter.next().unwrap();
    assert_eq!(key, "key");
    assert_eq!(value.value, "value");
    assert!(iter.next().is_none());
}

struct SharedEntries<'a> { iter: btree_map::Iter<'a, i32, Payload> }

impl<'a> Iterator for SharedEntries<'a> {
    type Item = (&'a i32, &'a Payload);

    fn next(&mut self) -> Option<Self::Item> { self.iter.next() }
}

impl<'a> DoubleEndedIterator for SharedEntries<'a> {
    fn next_back(&mut self) -> Option<Self::Item> { self.iter.next_back() }
}

fn check_ordered_iterators() {
    let mut table = BTreeMap::new();
    table.insert(2, Payload { value: String::from("two") });
    table.insert(1, Payload { value: String::from("one") });
    table.insert(3, Payload { value: String::from("three") });

    let mut cursor = SharedEntries { iter: table.iter() };
    let (first_key, first) = cursor.next().unwrap();
    let (last_key, last) = cursor.next_back().unwrap();
    let (middle_key, middle) = cursor.next().unwrap();
    assert!(cursor.next_back().is_none());
    assert_eq!((*first_key, *middle_key, *last_key), (1, 2, 3));
    assert_eq!(first.value, "one");
    assert_eq!(middle.value, "two");
    assert_eq!(last.value, "three");

    let mut keys = table.range(1..=3).map(|(key, _)| key);
    assert_eq!(keys.size_hint(), (0, None));
    assert_eq!(*keys.next().unwrap(), 1);
    assert_eq!(*keys.next_back().unwrap(), 3);
    for key in keys { assert_eq!(*key, 2); }
    assert_eq!(*table.iter().next().unwrap().0, 1);

    let mut values = table.into_values();
    assert_eq!(values.next_back().unwrap().value, "three");
    assert_eq!(values.size_hint(), (2, Some(2)));
    assert_eq!(values.next().unwrap().value, "one");
    assert_eq!(values.next().unwrap().value, "two");
    assert!(values.next().is_none());
}

struct MutableEntries<'a> { iter: btree_map::IterMut<'a, i32, i32> }
struct MutableTable { map: BTreeMap<i32, i32> }

impl MutableTable {
    fn iter_mut(&mut self) -> MutableEntries<'_> {
        MutableEntries { iter: self.map.iter_mut() }
    }
}

impl<'a> Iterator for MutableEntries<'a> {
    type Item = (&'a i32, &'a mut i32);

    fn next(&mut self) -> Option<Self::Item> { self.iter.next() }

    fn size_hint(&self) -> (usize, Option<usize>) { self.iter.size_hint() }
}

impl<'a> DoubleEndedIterator for MutableEntries<'a> {
    fn next_back(&mut self) -> Option<Self::Item> { self.iter.next_back() }
}

fn check_mutable_iterators() {
    let mut map = BTreeMap::new();
    map.insert(2, 20);
    map.insert(1, 10);
    map.insert(3, 30);
    let mut table = MutableTable { map };
    let mut entries = table.iter_mut();
    let (first_key, first) = entries.next().unwrap();
    let (last_key, last) = entries.next_back().unwrap();
    assert_eq!(entries.size_hint(), (1, Some(1)));
    *first += 1;
    *last += 2;
    assert_eq!((*first_key, *last_key, *first, *last), (1, 3, 11, 32));

    let mut values = table.map.values_mut();
    let back = values.next_back();
    let front = values.next();
    let back_value = back.unwrap();
    let front_value = front.unwrap();
    *back_value += 1;
    *front_value += 2;
    assert_eq!((*front_value, *back_value), (13, 33));

    let mut owned = table.map.into_iter();
    assert_eq!(owned.next().unwrap(), (1, 13));
    assert_eq!(owned.next_back().unwrap(), (3, 33));
    assert_eq!(owned.next().unwrap(), (2, 20));
    assert!(owned.next().is_none());
}

enum EnumPayload {
    Boolean(bool),
    Text(String),
}

enum BorrowedPayload<'a> {
    Boolean(bool),
    Text(&'a str),
}

fn borrow_payload(value: &EnumPayload) -> BorrowedPayload<'_> {
    match value {
        EnumPayload::Boolean(bit) => BorrowedPayload::Boolean(*bit),
        EnumPayload::Text(text) => BorrowedPayload::Text(text),
    }
}

fn check_enum_borrows() {
    let value = EnumPayload::Text(String::from("payload"));
    match borrow_payload(&value) {
        BorrowedPayload::Text(view) => assert_eq!(view, "payload"),
        BorrowedPayload::Boolean(_) => panic!("expected text"),
    }
    let value = EnumPayload::Boolean(true);
    match borrow_payload(&value) {
        BorrowedPayload::Boolean(bit) => assert!(bit),
        BorrowedPayload::Text(_) => panic!("expected boolean"),
    }
}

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

    fn write_char(&mut self, _value: char) -> fmt::Result {
        self.len += 1;
        Ok(())
    }
}

struct FailingDebug;
struct SkipDebug;
struct RecoverDebug;
struct DebugPair(u8, bool);
struct DebugRecord { value: u8 }

impl Debug for DebugPair {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        let mut tuple = formatter.debug_tuple("DebugPair");
        tuple.field(&self.0);
        tuple.field(&self.1);
        tuple.finish()
    }
}

impl Debug for DebugRecord {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        let mut record = formatter.debug_struct("DebugRecord");
        record.field("value", &self.value);
        record.finish()
    }
}

impl Debug for FailingDebug {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("partial")?;
        Err(fmt::Error)
    }
}

impl Debug for SkipDebug {
    fn fmt(&self, _: &mut fmt::Formatter<'_>) -> fmt::Result {
        panic!("formatting should stop after the first error")
    }
}

impl Debug for RecoverDebug {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match write!(formatter, "prefix {:?} {:?}", FailingDebug, SkipDebug) {
            Ok(()) => panic!("expected a formatting error"),
            Err(_) => {
                let text = " recovered";
                text.describe(formatter)
            }
        }
    }
}

struct FormatBridge<'a, 'b: 'a> {
    inner: &'a mut fmt::Formatter<'b>,
}

impl<'a, 'b> FormatBridge<'a, 'b> {
    fn show(&mut self) -> fmt::Result {
        if self.inner.alternate() { self.inner.write_str("alternate") }
        else { self.inner.write_str("plain") }
    }
}

struct FormatFlag;

trait ExpectedText {
    fn describe(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result;
}

impl ExpectedText for &str {
    fn describe(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(self)
    }
}

impl fmt::Display for FormatFlag {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let mut bridge = FormatBridge { inner: f };
        bridge.show()
    }
}

struct Flag { found: bool }

impl Flag {
    fn observe(&mut self, text: &str) { self.found |= text.contains('é'); }
}

fn check_boolean_assignments() {
    let mut flag = Flag { found: false };
    flag.observe("café");
    flag.observe("plain");
    assert!(flag.found);
    let mut ready = true;
    ready |= { assert!("rust".starts_with('r')); false };
    ready ^= &true;
    ready &= true;
    assert!(!ready);
}

struct BorrowedText<'a> { data: &'a mut [u8], offset: usize }

impl<'a> BorrowedText<'a> {
    fn new(data: &'a mut [u8]) -> Self { BorrowedText { data, offset: 0 } }
    fn text(&self) -> &str {
        let bytes = &self.data[..self.offset];
        unsafe { std::str::from_utf8_unchecked(bytes) }
    }
}

impl<'a> Write for BorrowedText<'a> {
    fn write_str(&mut self, text: &str) -> fmt::Result {
        let end = self.offset + text.len();
        if end > self.data.len() { return Err(fmt::Error); }
        self.data[self.offset..end].copy_from_slice(text.as_bytes());
        self.offset = end;
        Ok(())
    }
}

fn check_borrowed_text() {
    let mut bytes = [0u8; 8];
    {
        let mut writer = BorrowedText::new(&mut bytes);
        assert!(writer.write_str("é!").is_ok());
        let number = 0.25f64;
        assert!(write!(writer, "{}", number).is_ok());
        assert_eq!(writer.text(), "é!0.25");
        assert!(writer.write_str("too long").is_err());
    }
    let mut copy = [2u8; 4];
    copy[1..3].copy_from_slice(&bytes[..2]);
    assert_eq!(copy, [2u8, 195, 169, 2]);
    assert_eq!(bytes, [195u8, 169, 33, 48, 46, 50, 53, 0]);
}

fn utf8_lossy(bytes: &[u8]) -> Cow<'_, str> { String::from_utf8_lossy(bytes) }

fn check_lossy_utf8() {
    let valid = [0xC2u8, 0xA3];
    let invalid = [0xE2u8, 0x82];
    match utf8_lossy(&valid) {
        Cow::Borrowed(_) => (),
        Cow::Owned(_) => panic!("expected borrowed UTF-8"),
    }
    match utf8_lossy(&invalid) {
        Cow::Owned(_) => (),
        Cow::Borrowed(_) => panic!("expected allocated replacement text"),
    }
    assert_eq!(utf8_lossy(&valid).into_owned(), "£");
    assert_eq!(utf8_lossy(&invalid).into_owned(), "�");
}

fn formatting() {
    check_boolean_assignments();
    check_borrowed_text();
    check_lossy_utf8();
    assert_eq!(format!("{:?}", DebugPair(7, true)), "DebugPair(7, true)");
    assert_eq!(format!("{:#?}", DebugRecord { value: 7 }), "DebugRecord {\n    value: 7,\n}");
    assert_eq!(format!("{:?}", RecoverDebug), "prefix partial recovered");
    assert_eq!(format!("{} {:#}", FormatFlag, FormatFlag), "plain alternate");
    let text = format_args!("a{{b}}");
    println!("{}", text.as_str().unwrap());

    let mut counter = Counter { len: 0 };
    let first = counter.write_str("é").is_ok();
    let overflow = counter.write_str("xx").is_err();
    let last = counter.write_str("!").is_ok();
    println!("{} {} {} {}", first, overflow, last, counter.len);
    counter.write_char('é').unwrap();
    assert_eq!(counter.len, 4);

    let mut writer = Counter { len: 0 };
    let number = -0.25f64;
    assert!(write!(writer, "{}", number).is_err());
    assert_eq!(writer.len, 3);
}

struct ByteCounter {
    len: usize,
}

impl IoWrite for ByteCounter {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        if bytes.is_empty() { return Ok(0); }
        self.len += 1;
        Ok(1)
    }

    fn flush(&mut self) -> std::io::Result<()> {
        self.len += 10;
        Ok(())
    }

    fn write_all(&mut self, bytes: &[u8]) -> std::io::Result<()> {
        self.len += bytes.len();
        Ok(())
    }
}

fn write_prefix<W: std::io::Write>(writer: &mut W) -> usize {
    writer.write(b"abc").unwrap()
}

fn check_qualified_writer() {
    let mut writer = ByteCounter { len: 0 };
    IoWrite::write(&mut writer, b"example").unwrap();
    std::io::Write::write_all(&mut writer, b"abc").unwrap();
    IoWrite::flush(&mut writer).unwrap();
    assert_eq!(writer.len, 14);
}

trait Sink<'a> {
    type Error;
    fn record(&mut self, bytes: &'a [u8]) -> Result<usize, Self::Error>;
}

impl<'a> Sink<'a> for ByteCounter {
    fn record(&mut self, bytes: &'a [u8]) -> Result<usize, <Self as Sink<'a>>::Error> {
        self.write_all(bytes).unwrap();
        Ok(self.len)
    }

    type Error = u32;
}

#[derive(Debug)]
struct DecodeError;

impl fmt::Display for DecodeError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "decode error")
    }
}

impl std::error::Error for DecodeError {}

trait Decode<'a>: Sized {
    type Error: std::error::Error;
    fn decode(bytes: &'a [u8]) -> Result<Self, Self::Error>;
}

impl<'a> Decode<'a> for &'a [u8] {
    type Error = DecodeError;

    fn decode(bytes: &'a [u8]) -> Result<Self, Self::Error> {
        if bytes.is_empty() { Err(DecodeError) } else { Ok(bytes) }
    }
}

fn main() {
    clone_map();
    check_entry_wrappers();
    check_enum_borrows();
    check_ordered_iterators();
    check_mutable_iterators();
    check_qualified_writer();
    compare_maps();
    format_ordered_collections();
    let bytes = [3u8, 6];
    let decoded = <&[u8] as Decode>::decode(&bytes[..]).unwrap();
    assert_eq!(decoded[1], 6);
    assert!(<&[u8] as Decode>::decode(&[]).is_err());
    let mut writer = ByteCounter { len: 0 };
    assert_eq!(write_prefix(&mut writer), 1);
    assert_eq!(writer.record(b"abcd").unwrap(), 5);
    writer.flush().unwrap();
    assert_eq!(writer.len, 15);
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
