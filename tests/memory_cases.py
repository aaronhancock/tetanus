"""Compare supported memory operations to Rust. Invalid addresses are compile-only."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

COUNTER = """
struct Counter { n: i32 }
impl Counter {
    fn inc(&mut self) -> &mut Self { self.n += 1; self }
    fn get(&self) -> i32 { self.n }
}
fn make() -> Counter { println!("made"); Counter { n: 0 } }
"""

CHECKED_DEREF = """
use std::ops::{Deref, DerefMut};
struct Guard<T, F> { inner: T, valid: F }
impl<T, F: Fn(&T) -> bool> Deref for Guard<T, F> {
    type Target = T;
    fn deref(&self) -> &Self::Target {
        assert!((self.valid)(&self.inner));
        &self.inner
    }
}
impl<T, F: Fn(&T) -> bool> DerefMut for Guard<T, F> {
    fn deref_mut(&mut self) -> &mut Self::Target {
        assert!((self.valid)(&self.inner));
        &mut self.inner
    }
}
fn main() {
    let mut list = Guard { inner: vec![1], valid: |xs: &Vec<_>| {
        println!("len {}", xs.len());
        !xs.is_empty()
    }};
    list.push(2);
    assert_eq!(*list, vec![1,2]);
    println!("{}", list.len());
    let mut n = Guard { inner: 5, valid: |x: &i32| { println!("check {}", x); *x > 0 } };
    *n += 3;
    *n = 10;
    println!("{}", *n);
}
"""

BOX_OPTION_PATTERN = """
struct Node(Option<Box<Node>>, Option<Box<Node>>, i32);
fn edit(root: &mut Node) {
    match *root {
        Node(Some(ref mut left), Some(ref mut right), _) => {
            match **left {
                Node(Some(ref mut child), _, _) => { (**child).2 += 1; },
                _ => (),
            }
            (**right).2 += 2;
            root.2 += 3;
            return;
        }
        _ => (),
    }
}
fn main() {
    let mut root = Node(
        Some(Box::new(Node(Some(Box::new(Node(None, None, 10))), None, 20))),
        Some(Box::new(Node(None, None, 30))),
        40,
    );
    edit(&mut root);
    let left = root.0.unwrap();
    let right = root.1.unwrap();
    println!("{} {} {}", left.0.unwrap().2, right.2, root.2);
}
"""

RECURSIVE_CURSOR = """
enum Chain { Next(Box<Chain>), Skip(Box<Chain>), End, Marked }
fn walk(root: &mut Chain) -> i32 {
    let mut cursor = &mut *root;
    let mut score = 0;
    loop {
        match cursor {
            &mut Chain::Next(ref mut child) => {
                score += 1;
                cursor = &mut *child;
            }
            &mut Chain::Skip(ref mut child) => {
                score += 2;
                cursor = &mut *child;
            }
            &mut Chain::End => { *cursor = Chain::Marked; break score; }
            &mut Chain::Marked => { *cursor = Chain::End; return score + 10; }
        }
    }
}
fn set_child(root: &mut Chain) {
    let mut cursor = &mut *root;
    loop {
        match cursor {
            &mut Chain::Next(ref mut child) => {
                **child = Chain::Marked;
                cursor = &mut *child;
            }
            &mut Chain::Skip(ref mut child) => cursor = &mut *child,
            &mut Chain::End => break,
            &mut Chain::Marked => break,
        }
    }
}
fn main() {
    let mut chain = Chain::Skip(Box::new(Chain::Next(Box::new(Chain::End))));
    println!("{} {} {}", walk(&mut chain), walk(&mut chain), walk(&mut chain));
    set_child(&mut chain);
    println!("{}", walk(&mut chain));
    let mut deep = Chain::End;
    for _ in 0..256 {
        deep = Chain::Next(Box::new(deep));
    }
    println!("{} {}", walk(&mut deep), walk(&mut deep));
}
"""

STORED_SCALAR_LOAN = """
struct Frame<'a> { input: &'a mut i32 }
fn capture(input: &mut i32) -> Frame<'_> { Frame { input } }
fn relay<'a>(frame: Frame<'a>) -> Frame<'a> { frame }
fn mutate(value: &mut i32) { *value += 2; }
fn complete(frame: Frame<'_>) {
    *frame.input += 1;
    mutate(&mut *frame.input);
}
"""

FULL_RANGE_INDEX = """
use std::ops::{Deref, DerefMut, Index, IndexMut};
use std::slice::SliceIndex;

trait Array { type Item; }
impl Array for i32 { type Item = i32; }
struct Buffer<A: Array> { items: [A::Item; 4], len: usize }
impl<A: Array> Deref for Buffer<A> {
    type Target = [A::Item];
    fn deref(&self) -> &[A::Item] { &self.items[..self.len] }
}
impl<A: Array> DerefMut for Buffer<A> {
    fn deref_mut(&mut self) -> &mut [A::Item] {
        println!("deref {}", self.len);
        &mut self.items[..self.len]
    }
}
impl<A: Array, I: SliceIndex<[A::Item]>> Index<I> for Buffer<A> {
    type Output = I::Output;
    fn index(&self, index: I) -> &I::Output { &(**self)[index] }
}
impl<A: Array, I: SliceIndex<[A::Item]>> IndexMut<I> for Buffer<A> {
    fn index_mut(&mut self, index: I) -> &mut I::Output {
        println!("index");
        &mut (&mut **self)[index]
    }
}
"""

ENUM_SLICE_BACKING = """
use std::ops::{Deref, DerefMut, Index, IndexMut};
use std::slice::SliceIndex;

enum Store<T> { Inline([T; 4]), Heap(Vec<T>) }
struct Buffer<T> { data: Store<T>, len: usize }
impl<T> Deref for Buffer<T> {
    type Target = [T];
    fn deref(&self) -> &[T] {
        match &self.data {
            Store::Inline(values) => &values[..self.len],
            Store::Heap(values) => &values[..self.len],
        }
    }
}
impl<T> DerefMut for Buffer<T> {
    fn deref_mut(&mut self) -> &mut [T] {
        println!("deref {}", self.len);
        match &mut self.data {
            Store::Inline(values) => { println!("inline"); &mut values[..self.len] }
            Store::Heap(values) => { println!("heap"); &mut values[..self.len] }
        }
    }
}
impl<T, I: SliceIndex<[T]>> Index<I> for Buffer<T> {
    type Output = I::Output;
    fn index(&self, index: I) -> &I::Output { &(**self)[index] }
}
impl<T, I: SliceIndex<[T]>> IndexMut<I> for Buffer<T> {
    fn index_mut(&mut self, index: I) -> &mut I::Output {
        println!("index");
        &mut (&mut **self)[index]
    }
}
"""

SCALAR_VARIANT_LOAN = """
enum Storage { Heap { key: u32, len: usize }, Inline }
impl Storage {
    fn parts(&mut self) -> (u32, &mut usize) {
        match self {
            Storage::Heap { key, len } => (*key, len),
            Storage::Inline => unreachable!(),
        }
    }
}
"""

POSITIVE = {
    "borrowed_and_owned_slice_variants": """
#[derive(Clone, Debug)]
enum Buffer<'a> { Borrowed(&'a [u8]), Owned(std::boxed::Box<[u8]>) }
struct Envelope<'a>(Buffer<'a>);
impl<'a> Envelope<'a> {
    fn borrowed(bytes: &'a [u8]) -> Self { Self(Buffer::Borrowed(bytes)) }
    fn owned(bytes: Box<[u8]>) -> Envelope<'static> { Envelope(Buffer::Owned(bytes)) }
    fn bytes(&self) -> &[u8] {
        match &self.0 {
            Buffer::Borrowed(bytes) => bytes,
            Buffer::Owned(bytes) => bytes,
        }
    }
}
fn main() {
    let data = [9u8, 3, 5];
    let borrowed = Envelope::borrowed(&data);
    let owned = Envelope::owned(Box::new([5u8, 6]));
    println!("{} {}", borrowed.bytes()[2], owned.bytes()[1]);
    if let Buffer::Owned(bytes) = &owned.0 { println!("{}", bytes[1]); }
}
""",
    "forget_owns_the_value_on_only_one_path": """
struct Handle { id: u32 }
impl Drop for Handle {
    fn drop(&mut self) { println!("drop {}", self.id); }
}
impl Handle {
    fn finish(self, forget: bool) -> u32 {
        let id = self.id;
        if forget { std::mem::forget(self); } else { println!("keep {}", self.id); }
        id
    }
}
fn main() {
    let first = Handle { id: 1 };
    let second = Handle { id: 2 };
    println!("{}", first.finish(true));
    println!("{}", second.finish(false));
}
""",
    "slice_through_wrapped_pointer_and_tuple": """
use std::{alloc::Layout, mem::MaybeUninit, ptr::NonNull, slice};
trait Array { type Item; }
impl<T> Array for [T; 4] { type Item = T; }
enum Store<A: Array> { Inline(MaybeUninit<A>), Heap { ptr: NonNull<A::Item>, len: usize } }
struct Buffer<A: Array> { data: Store<A>, count: usize }
#[derive(Clone, Copy)]
struct ReadPtr<T>(NonNull<T>);
impl<T> ReadPtr<T> {
    fn new(ptr: *const T) -> Option<Self> { NonNull::new(ptr as *mut T).map(Self) }
    fn as_ptr(self) -> *const T { self.0.as_ptr() }
}
impl<A: Array> Store<A> {
    fn inline(&self) -> ReadPtr<A::Item> {
        match self {
            Store::Inline(value) => ReadPtr::new(value.as_ptr() as *const A::Item).unwrap(),
            _ => unreachable!(),
        }
    }
    fn inline_mut(&mut self) -> NonNull<A::Item> {
        match self {
            Store::Inline(value) => NonNull::new(value.as_mut_ptr() as *mut A::Item).unwrap(),
            _ => unreachable!(),
        }
    }
    fn heap(&self) -> (ReadPtr<A::Item>, usize) {
        match self { Store::Heap { ptr, len } => (ReadPtr(*ptr), *len), _ => unreachable!() }
    }
    fn heap_mut(&mut self) -> (NonNull<A::Item>, &mut usize) {
        match self { Store::Heap { ptr, len } => (*ptr, len), _ => unreachable!() }
    }
}
impl<A: Array> Buffer<A> {
    fn triple(&self) -> (ReadPtr<A::Item>, usize, usize) {
        if self.count > 4 {
            let (ptr, len) = self.data.heap();
            (ptr, len, self.count)
        } else { (self.data.inline(), self.count, 4) }
    }
    fn triple_mut(&mut self) -> (NonNull<A::Item>, &mut usize, usize) {
        if self.count > 4 {
            let (ptr, len) = self.data.heap_mut();
            (ptr, len, self.count)
        } else { (self.data.inline_mut(), &mut self.count, 4) }
    }
}
impl<A: Array> std::ops::Deref for Buffer<A> {
    type Target = [A::Item];
    fn deref(&self) -> &[A::Item] {
        let (ptr, len, _) = self.triple();
        unsafe { slice::from_raw_parts(ptr.as_ptr(), len) }
    }
}
impl<A: Array> std::ops::DerefMut for Buffer<A> {
    fn deref_mut(&mut self) -> &mut [A::Item] {
        let (ptr, &mut len, _) = self.triple_mut();
        unsafe { slice::from_raw_parts_mut(ptr.as_ptr(), len) }
    }
}
fn main() {
    let raw = MaybeUninit::new([2i32, 3, 4, 5]);
    let mut a: Buffer<[i32; 4]> = Buffer { data: Store::Inline(raw), count: 2 };
    let b: Store<[i32; 4]> = Store::Inline(raw);
    println!("{}", a.data.inline().as_ptr() == b.inline().as_ptr());
    a[0] += 10;
    let local = &*a;
    println!("{} {}", local.len(), local[0]);
    let layout = Layout::from_size_align(32, 4).unwrap();
    unsafe {
        let ptr = NonNull::new(std::alloc::alloc(layout)).unwrap().cast::<i32>();
        ptr.as_ptr().write(7);
        ptr.as_ptr().add(1).write(8);
        a.data = Store::Heap { ptr, len: 2 };
        a.count = 8;
        let exclusive = &mut *a;
        exclusive[1] += 10;
        println!("{} {}", a[0], a[1]);
        std::alloc::dealloc(ptr.as_ptr() as *mut u8, layout);
    }
}
""",
    "delayed_pointer_type_from_copy": """
use std::{alloc::Layout, ptr, ptr::NonNull};
fn run(choose: bool) {
    unsafe {
        let layout = Layout::new::<i32>();
        let raw = std::alloc::alloc_zeroed(layout);
        let src = NonNull::new(raw).unwrap().cast::<i32>();
        src.as_ptr().write(29);
        let next;
        if choose {
            next = NonNull::new(std::alloc::alloc(layout)).unwrap().cast();
            ptr::copy_nonoverlapping(src.as_ptr(), next.as_ptr(), 1);
        } else {
            let other = std::alloc::alloc(layout);
            next = NonNull::new(other).unwrap().cast();
            next.as_ptr().write(55);
        }
        println!("{}", next.as_ptr().read());
        std::alloc::dealloc(raw, layout);
        std::alloc::dealloc(next.as_ptr() as *mut u8, layout);
    }
}
fn main() { run(true); run(false); }
""",
    "allocator_resize_and_vector_recovery": """
use std::{alloc::Layout, ptr::NonNull};
fn main() {
    let mut values = Vec::<i32>::with_capacity(4);
    values.push(10);
    values.push(-20);
    let (ptr, len, cap) = values.into_raw_parts();
    unsafe {
        let layout = Layout::from_size_align(8, 4).unwrap();
        let bytes = NonNull::new(std::alloc::alloc_zeroed(layout)).unwrap().as_ptr();
        let first = bytes as *mut i32;
        println!("{}", first.add(1).read());
        first.write(-7);
        let enlarged = Layout::from_size_align(16, 4).unwrap();
        let raw = std::alloc::realloc(bytes, layout, enlarged.size());
        let grown = NonNull::new(raw).unwrap().cast::<i32>().as_ptr();
        grown.add(2).write(ptr.add(1).read());
        ptr.add(2).write(grown.read());
        let old = Vec::from_raw_parts(ptr, len + 1, cap);
        let new = Vec::from_raw_parts(grown, 3, 4);
        println!("{:?} {:?}", old, new);
    }
}
""",
    "copy_across_inline_and_allocated_storage": """
use std::{alloc::Layout, mem::MaybeUninit, ptr, ptr::NonNull};
fn run(spill: bool) {
    let mut data: MaybeUninit<[i32; 4]> = MaybeUninit::uninit();
    let mut cursor: NonNull<i32> = NonNull::new(data.as_mut_ptr() as *mut i32).unwrap();
    unsafe {
        cursor.as_ptr().write(31);
        let layout = Layout::from_size_align(16, 4).unwrap();
        let raw = std::alloc::alloc(layout);
        let heap = NonNull::new(raw).unwrap().cast::<i32>();
        heap.as_ptr().write(12);
        if spill { cursor = heap; }
        ptr::write(cursor.as_ptr().add(1), 99);
        let destination = std::alloc::alloc(layout);
        let q = NonNull::new(destination).unwrap().cast::<i32>().as_ptr();
        ptr::copy_nonoverlapping(cursor.as_ptr(), q, 2);
        println!("{} {}", q.read(), q.add(1).read());
        q.add(1).write(-1);
        ptr::copy_nonoverlapping(q, cursor.as_ptr(), 2);
        std::alloc::dealloc(destination, layout);
        println!("{} {}", cursor.as_ptr().read(), cursor.as_ptr().add(1).read());
        std::alloc::dealloc(raw, layout);
    }
}
fn main() { run(true); run(false); }
""",
    "retarget_variant_scalar": SCALAR_VARIANT_LOAN + """
struct Buffer { data: Storage, inline_len: usize }
fn add(len: &mut usize) { *len += 2; }
fn run(spill: bool) {
    let mut buffer = Buffer { data: Storage::Inline, inline_len: 4 };
    let mut len = &mut buffer.inline_len;
    if spill {
        buffer.data = Storage::Heap { key: 7, len: *len };
        let (key, heap_len) = buffer.data.parts();
        println!("{}", key);
        len = heap_len;
    }
    add(&mut *len);
    let final_len = *len;
    println!("{} {}", final_len, buffer.inline_len);
    if spill {
        let (_, heap_len) = buffer.data.parts();
        println!("{}", *heap_len);
    }
}
fn main() { run(false); run(true); }
""",
    "maybe_uninit_enum_returns_initialized_prefix": """
use std::mem::MaybeUninit;
use std::ptr::NonNull;
use std::slice;

trait Array { type Item; }
impl<T> Array for [T; 4] { type Item = T; }
enum Store<A: Array> {
    Inline(MaybeUninit<A>),
    Heap { ptr: NonNull<A::Item>, len: usize },
}
impl<A: Array> Store<A> {
    fn empty() -> Self { Store::Inline(unsafe { MaybeUninit::uninit().assume_init() }) }
    unsafe fn inline_mut(&mut self) -> NonNull<A::Item> {
        match self {
            Store::Inline(storage) => NonNull::new(storage.as_mut_ptr() as *mut A::Item).unwrap(),
            _ => unreachable!(),
        }
    }
    unsafe fn prefix(&mut self, len: usize) -> &mut [A::Item] {
        let pointer = self.inline_mut();
        slice::from_raw_parts_mut(pointer.as_ptr(), len)
    }
}
fn main() {
    let mut data: Store<[i32; 4]> = Store::empty();
    unsafe {
        let pointer = data.inline_mut().as_ptr();
        pointer.write(40);
        pointer.add(1).write(2);
        let prefix = data.prefix(2);
        prefix[0] += 1;
        println!("{} {}", prefix[0], prefix[1]);
        std::ptr::drop_in_place(prefix);
        println!("{}", data.inline_mut().as_ptr().read());
    }
}
""",
    "maybe_uninit_array_exposes_only_live_prefix": """
use std::mem::MaybeUninit;
use std::ptr::NonNull;
use std::slice;
fn main() {
    let mut data: MaybeUninit<[i32; 4]> = MaybeUninit::uninit();
    let pointer = NonNull::new(data.as_mut_ptr() as *mut i32).unwrap();
    unsafe {
        pointer.as_ptr().write(21);
        pointer.as_ptr().add(1).write(22);
        println!("{} {}", pointer.as_ptr().read(), pointer.as_ptr().add(1).read());
        let prefix = slice::from_raw_parts_mut(pointer.as_ptr(), 2);
        prefix[0] += 1;
        println!("{} {} {}", prefix.len(), prefix[0], prefix[1]);
        std::ptr::drop_in_place(prefix);
    }
}
""",
    "maybe_uninit_copy_moves_validity": """
use std::mem::MaybeUninit;
use std::{ptr, slice};
fn main() {
    let mut data: MaybeUninit<[i32; 4]> = MaybeUninit::uninit();
    let pointer = data.as_mut_ptr() as *mut i32;
    unsafe {
        pointer.write(21);
        pointer.add(1).write(22);
        ptr::copy(pointer, pointer.add(1), 3);
        let prefix = slice::from_raw_parts(pointer, 3);
        println!("{} {} {}", prefix.len(), prefix[1], prefix[2]);
    }
}
""",
    "mutable_slice_projects_either_enum_variant": ENUM_SLICE_BACKING + """
fn bump(values: &mut [i32]) {
    values[0] += 1;
    println!("bump {}", values[0]);
}
fn exercise(buffer: &mut Buffer<i32>) {
    let values = &mut buffer[..];
    values[1] = 99;
    bump(&mut values[1..2]);
    println!("{} {}", values.len(), values[1]);
    let again = &mut buffer[..];
    println!("{}", again[1]);
}
fn main() {
    let mut inline: Buffer<i32> = Buffer { data: Store::Inline([10, 20, 30, 40]), len: 2 };
    let mut heap: Buffer<i32> = Buffer { data: Store::Heap(vec![11, 22, 33, 44, 55]), len: 5 };
    exercise(&mut inline);
    exercise(&mut heap);
}
""",
    "drop_through_associated_array_full_range": FULL_RANGE_INDEX + """
impl<A: Array> Drop for Buffer<A> {
    fn drop(&mut self) {
        unsafe { std::ptr::drop_in_place(&mut (self[..])); }
    }
}
fn main() {
    let buffer: Buffer<i32> = Buffer { items: [1, 2, 3, 4], len: 2 };
    println!("{}", buffer.len);
}
""",
    "full_range_borrow_mutates_original_backing": FULL_RANGE_INDEX + """
fn project(buffer: &mut Buffer<i32>) -> &mut [i32] {
    &mut buffer[..]
}
fn main() {
    let mut buffer = Buffer::<i32> { items: [1, 2, 3, 4], len: 2 };
    let slice = project(&mut buffer);
    slice[1] = 99;
    println!("{}", buffer.items[1]);
}
""",
    "raw_parts_keep_allocation_and_capacity": """
fn main() {
    let first = vec![10u32, 22];
    let mut second = Vec::<u32>::with_capacity(7);
    second.push(3);
    let (first_ptr, first_len, first_cap) = first.into_raw_parts();
    let (second_ptr, second_len, _) = second.into_raw_parts();
    let second = unsafe { Vec::from_raw_parts(second_ptr, second_len, 7) };
    let first = unsafe { Vec::from_raw_parts(first_ptr, first_len, first_cap) };
    println!("{} {} {} {}", first[1], first.capacity(), second[0], second.capacity());
    let (next_ptr, len, cap) = first.into_raw_parts();
    let next = unsafe { Vec::from_raw_parts(next_ptr, len, cap) };
    println!("{} {}", next_ptr == first_ptr, next[1]);
}
""",
    "raw_parts_track_vec_growth": """
fn main() {
    let mut values = Vec::new();
    values.push(5u32);
    values.reserve(9);
    values.insert(1, 7);
    values.extend_from_slice(&[8, 9]);
    values.resize(15, 12);
    let (ptr, len, cap) = values.into_raw_parts();
    let values = unsafe { Vec::from_raw_parts(ptr, len, cap) };
    println!("{} {} {} {}", values[1], values[3], values.len(), values.capacity());
}
""",
    "empty_raw_parts_use_aligned_dangling_pointer": """
fn main() {
    let (first, len, cap) = Vec::<u32>::new().into_raw_parts();
    let (second, _, _) = Vec::<u32>::new().into_raw_parts();
    println!("{} {} {} {}", first == second, first.addr(), len, cap);
    let values = unsafe { Vec::from_raw_parts(first, len, cap) };
    println!("{}", values.capacity());
}
""",
    "maybe_uninit_imports_in_sibling_modules": """
mod first {
    pub use std::mem::{self, MaybeUninit as Slot};
    pub fn value() -> Slot<u32> { Slot::new(40) }
}
mod second {
    use core::mem::MaybeUninit;
    pub fn value() -> MaybeUninit<u32> { MaybeUninit::<u32>::new(2) }
}
mod third {
    use std::mem::MaybeUninit as Slot;
    pub fn read(value: Slot<u32>) -> u32 { unsafe { value.assume_init() } }
}
fn main() { println!("{}", third::read(first::value()) + third::read(second::value())); }
""",
    "file_seek": """
mod offsets { pub use std::io::SeekFrom as Offset; }
use std::fs::{self, File};
use std::io::{Seek, Read};
use offsets::Offset;
fn describe(delta: Offset) -> i64 {
    match delta {
        Offset::Start(x) => x as i64,
        std::io::SeekFrom::End(x) => x,
        Offset::Current(x) => x,
    }
}
fn main() {
    fs::write("seek-data", "abcdef").unwrap();
    let mut data = File::open("seek-data").unwrap();
    println!("{}", data.seek(Offset::Start(2)).unwrap());
    println!("{}", data.seek(std::io::SeekFrom::Current(-1)).unwrap());
    println!("{}", data.seek(Offset::End(-2)).unwrap());
    println!("{}", describe(Offset::Current(-3)));
    let mut text = String::new();
    data.read_to_string(&mut text).unwrap();
    println!("{text}");
    println!("{:?}", data.seek(Offset::Start(u64::MAX)).unwrap_err().kind());
}
""",
    "io_slice_views": """
use std::io::IoSlice;
fn view(data: &[u8]) -> IoSlice<'_> { IoSlice::new(data) }
fn first(slice: IoSlice<'_>) -> u8 { slice[0] }
fn main() {
    let bytes: [u8; 3] = [4, 2, 7];
    let slice = view(&bytes);
    let copy = slice;
    println!("{} {} {} {}", slice.len(), slice.is_empty(), first(copy), slice.as_ref()[1]);
}
""",
    "mutable_option_payload_guards": """
fn replace<T>(value: &mut Option<T>, next: T) -> bool {
    if let Some(payload) = value {
        *payload = next;
        true
    } else {
        false
    }
}

fn bump(value: &mut Option<i32>) -> i32 {
    if let Some(payload) = value {
        *payload += 1;
        return *payload;
    }
    0
}

fn main() {
    let mut value = Some(40);
    let early = bump(&mut value);
    while let Some(payload) = &mut value {
        *payload += 1;
        if *payload < 43 { continue; }
        break;
    }
    if let Some(43) = &mut value { println!("matched"); }
    let mut text = Some(String::from("before"));
    let changed = replace(&mut text, String::from("after"));
    if let Some(ref mut payload) = text { *payload = String::from("final"); }
    let mut empty: Option<u8> = None;
    println!("{} {} {} {} {}", early, value.unwrap(), changed, text.unwrap(), replace(&mut empty, 3));
}
""",
    "exclusive_atomic_callback": """
use std::cell::UnsafeCell;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

struct Counter(UnsafeCell<AtomicUsize>);

impl Counter {
    fn update<R>(&mut self, f: impl FnOnce(&mut usize) -> R) -> R {
        f(unsafe { (*self.0.get()).get_mut() })
    }
}

fn apply<R>(atomic: &mut AtomicUsize, f: impl FnOnce(&mut usize) -> R) -> R {
    f(atomic.get_mut())
}

fn main() {
    let mut counter = Counter(UnsafeCell::new(AtomicUsize::new(40)));
    let value = counter.update(|n| { *n += 2; *n });
    let observed = counter.update(|n| *n);
    let mut direct = AtomicUsize::new(5);
    let pair = apply(&mut direct, |n| { *n += 3; (*n, true) });
    println!("{} {} {} {} {}", value, observed, pair.0, pair.1, direct.load(Relaxed));
}
""",
    "mutable_callback_receiver_and_copy_method": """
#[derive(Clone, Copy)]
struct Counter { value: usize }
struct Outer { counter: Counter }

impl Counter {
    fn update<R>(&mut self, f: impl FnOnce(&mut usize) -> R) -> R {
        self.value += 1;
        f(&mut self.value)
    }

    fn get(self) -> usize { self.value }
}

fn observe(counter: &Counter) -> usize { counter.get() }

fn main() {
    let mut outer = Outer { counter: Counter { value: 7 } };
    let next = outer.counter.update(|value| { *value += 3; *value });
    println!("{} {}", next, observe(&outer.counter));
}
""",
    "atomic_reexports": """
mod upstream {
    pub(crate) use core::sync::atomic::{self as operations, AtomicBool, AtomicU8 as Count, Ordering};
}
mod caller {
    use super::upstream::{operations, AtomicBool as Flag, Count, Ordering as Order};
    use std::sync::atomic::Ordering::{Relaxed, Release};

    struct Block { flag: Flag, count: Count }
    struct Counter(Count);
    impl std::fmt::Debug for Counter {
        fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
            self.0.fmt(f)
        }
    }
    static DEBUG_COUNT: Count = Count::new(16);
    fn set(slot: &Block, order: Order) {
        println!("{} {}", slot.flag.swap(true, Release), slot.count.fetch_add(2u8, order));
    }
    pub fn run() {
        use super::upstream::Ordering::Acquire;
        let data = Block { flag: Flag::new(false), count: Count::new(255) };
        set(&data, Relaxed);
        operations::fence(Order::SeqCst);
        println!("{} {}", data.flag.load(Acquire), data.count.load(Relaxed));
        println!("{}", data.count.compare_exchange(1, 42, Order::AcqRel, Acquire).unwrap());
        println!("{}", data.count.compare_exchange_weak(1, 0, Order::SeqCst, Relaxed).unwrap_err());
        data.count.store(17, Release);
        println!("{:?} {:?} {:?}", data.count, DEBUG_COUNT, Counter(Count::new(19)));
        println!("{}", data.count.into_inner());
    }
}
fn main() { caller::run(); }
""",
    "atomic_statics_across_threads": """
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering::*};
use std::thread;
static FLAG: AtomicBool = AtomicBool::new(false);
static COUNT: AtomicUsize = AtomicUsize::new(5);
fn flip(delta: usize) -> bool {
    COUNT.fetch_add(delta, Relaxed);
    FLAG.swap(true, SeqCst)
}
fn main() {
    let delta = 3usize;
    let a = thread::spawn(move || flip(delta));
    let b = thread::spawn(|| flip(1));
    let x = a.join().unwrap();
    let y = b.join().unwrap();
    println!("{} {} {}", x != y, FLAG.load(Acquire), COUNT.load(Relaxed));
}
""",
    "replace_place": """
use core::mem::replace as update;
struct Pair { a: i32, b: i32 }
fn idx() -> usize { println!("index"); 1 }
fn value() -> i32 { println!("value"); 8 }
fn main() {
    let mut p = Pair { a: 2, b: 7 };
    let mut v = vec![2, 3];
    let old = update(&mut p.a, p.b);
    let n = std::mem::replace(&mut v[idx()], value());
    let rest = std::mem::replace(&mut v, vec![4, 5]);
    println!("{} {} {} {:?} {:?}", old, p.a, n, rest, v);
}
""",
    "replace_drop": """
struct Item(u32);
impl Drop for Item { fn drop(&mut self) { println!("drop {}", self.0); } }
fn main() {
    let mut destination = Item(1);
    let source = Item(2);
    let old = std::mem::replace(&mut destination, source);
    println!("replaced");
    drop(old);
    println!("end");
}
""",
    "replace_temporary_drop": """
struct Item { n: u32 }
impl Drop for Item { fn drop(&mut self) { println!("drop {}", self.n); } }
fn main() {
    let old = std::mem::replace(&mut Item { n: 1 }, Item { n: 2 });
    println!("replaced");
    drop(old);
}
""",
    "stored_scalar_loan": STORED_SCALAR_LOAN + """
fn main() {
    let mut input = 40;
    input -= 2;
    let first = capture(&mut input);
    let next = relay(first);
    complete(next);
    println!("{}", input);
    let alias = &mut input;
    let from_alias = capture(alias);
    complete(from_alias);
    let direct = Frame { input: &mut input };
    let field = direct.input;
    *field += 3;
    println!("{input}");
}
""",
    "recursive_enum_cursor": RECURSIVE_CURSOR,
    "nested_box_option_fields": BOX_OPTION_PATTERN,
    "checked_deref": CHECKED_DEREF,
    "zeroed_values": """
use std::mem::zeroed as zero;
fn main() {
    let pair = unsafe { zero::<(i32, bool)>() };
    let bytes: [u8; 4] = unsafe { std::mem::zeroed() };
    unsafe {
        let n: u16 = zero();
        println!("{} {} {:?} {}", pair.0, pair.1, bytes, n);
    }
    for _ in 0..3 { unsafe { std::mem::zeroed() } }
}
""",
    "unit_array_length": """
fn main() {
    let mut calls = 0;
    let n = [{ calls += 1; }; usize::MAX].len();
    let empty = [{ calls += 1; }; 0].is_empty();
    println!("{} {} {}", calls, n, empty);
}
""",
    "infer_pointer_item": """
fn accept(_: *const ()) { println!("accepted"); }
fn main() {
    let n = 7;
    accept(&n as *const _ as *const ());
    let p = &n as *const _;
    println!("{}", unsafe { *p });
}
""",
    "mutable_receiver": COUNTER + """
fn main() {
    println!("{}", make().inc().inc().get());
    let mut c = make();
    let a = c.inc();
    a.inc();
    println!("{}", c.get());
}
""",
    "temporary_storage": """
fn main() {
    let v: &mut [i32] = &mut [1, 2, 3];
    let x = &mut 7i32;
    let ptr = &raw mut *x;
    unsafe { *ptr += 1; }
    v[2] += *x;
    println!("{} {}", v[2], x);
}
""",
    "borrowed_payloads": """
fn main() {
    let x = Some("x".to_string());
    let y: Result<i32, String> = Ok(3);
    let v = x.as_ref();
    println!("{} {}", v.unwrap(), y.as_ref().unwrap());
    println!("{} {}", x.unwrap(), y.unwrap());
}
""",
    "indexed_mutation": """
use std::ops::{Index,IndexMut};
struct Row([i32;3]);
impl Index<usize> for Row { type Output = i32; fn index(&self, i:usize) -> &Self::Output { &self.0[2-i] } }
impl IndexMut<usize> for Row {fn index_mut(&mut self,i:usize)->&mut Self::Output { &mut self.0[2-i] } }
fn pick(a:&mut [i32],i:usize)->&mut i32 { &mut a[i] }
fn main() { let mut a=Row([7,3,5]); a[1]+=4; a[0]=23; let slot=pick(&mut a.0,0); *slot+=2; println!("{} {} {}",a[0],a[1],a[2]); }
""",
    "generic_index": """
use std::ops::{Index,IndexMut};
use std::slice::SliceIndex;
struct Row([i32;3]);
impl<I: SliceIndex<[i32]>> Index<I> for Row {
    type Output=I::Output;
    fn index(&self,i:I)->&Self::Output { &self.0[i] }
}
impl<I: SliceIndex<[i32]>> IndexMut<I> for Row {
    fn index_mut(&mut self,i:I)->&mut Self::Output { &mut self.0[i] }
}
fn main(){ let mut r=Row([2,3,5]); r[2]+=4; println!("{}",r[2]); }
""",
    "slice_traits": """
use std::ops::Deref;
struct Window([i32;4]);
impl Deref for Window {
    type Target = [i32];
    #[inline]
    fn deref(&self) -> &Self::Target { &self.0[1..3] }
}
use std::ops::DerefMut;
use std::borrow::{Borrow, BorrowMut};
impl DerefMut for Window {
    fn deref_mut(&mut self) -> &mut Self::Target { &mut self.0[1..3] }
}
impl AsRef<[i32]> for Window { fn as_ref(&self) -> &[i32] { &self.0[..2] } }
impl AsMut<[i32]> for Window { fn as_mut(&mut self) -> &mut [i32] { &mut self.0[2..] } }
impl Borrow<[i32]> for Window { fn borrow(&self) -> &[i32] { &self.0[..] } }
impl BorrowMut<[i32]> for Window { fn borrow_mut(&mut self) -> &mut [i32] { &mut self.0[..] } }
fn main() {
    let mut x=Window([2,4,6,8]);
    let view=x.deref_mut();
    view[0]+=9;
    let right=x.as_mut();
    right[0]+=2;
    let first: &mut [i32] = x.borrow_mut();
    first[0]+=1;
    let all: &[i32] = x.borrow();
    println!("{} {} {} {}", x[0], x[1], x.as_ref()[0], all[3]);
}
""",
    "returned_view": """
fn window<'a>(xs: &'a mut [i32], n: usize, other: &[i32]) -> &'a mut [i32] {
    if n == 0 { return xs; }
    xs[0] += other[0];
    &mut xs[n..]
}
fn main() {
    let mut a = [1, 2, 3, 4];
    let view = window(&mut a, 1, &[5]);
    view[1] += 6;
    let more = window(&mut a, 0, &[7]);
    more[3] += 10;
    println!("{a:?}");
}
""",
    "integer_address": """
fn main() {
    let address = 0x1000usize;
    let p: *const i32 = address as *const i32;
    let q = p as *mut i32;
    let zero = 0usize as *mut u8;
    assert_eq!(address, p as usize);
    println!("{} {} {}", p.is_null(), zero.is_null(), q as usize);
}
""",
    "slice_ranges": """
fn main() {
    let mut v = vec![1,2,3,4,5,6,7];
    let values = &mut v[1..=5];
    let (a, b) = values.split_at_mut(3);
    assert_eq!(a, &mut [2,3,4]);
    assert_eq!(b, &mut [5,6]);
    a[1] += 1;
    b[1] = a[1] + 10;
    println!("{a:?} {b:?}");
    println!("{v:?}");
}
""",
    "nested_ranges": """
fn main() {
    let mut a = [1u32,2,3,4];
    let (left, right) = a.split_at_mut(2);
    let (first, second) = right.split_at_mut(1);
    first[0] += 10;
    second[0] = left[0] * 2;
    println!("{left:?} {first:?} {second:?}");
    let (empty, whole) = a.split_at_mut(0);
    println!("{} {}", empty.len(), whole.len());
    let (whole, empty) = a.split_at_mut(4);
    println!("{} {} {whole:?}", whole.len(), empty.len());
}
""",
    "checked_split": """
use std::slice;
fn divide(data: &mut [u16], mid: usize) -> (&mut [u16], &mut [u16]) {
    let len = data.len();
    let ptr = data.as_mut_ptr();
    assert!(mid <= len);
    unsafe {
        (slice::from_raw_parts_mut(ptr, mid),
         slice::from_raw_parts_mut(ptr.add(mid), len - mid))
    }
}
fn main() {
    let mut data = vec![4u16, 7, 8, 9];
    let (first, second) = divide(&mut data, 2);
    second[1] = 42;
    first[0] = second[1] + 1;
    println!("{first:?} {second:?}");
    println!("{data:?}");
}
""",
    "raw_window": """
use std::slice;
fn main() {
    let mut data = [1, 2, 3, 4, 5];
    let raw = data.as_mut_ptr();
    unsafe { *raw.add(1) += 10; }
    let window = unsafe { slice::from_raw_parts_mut(raw.add(1), 2) };
    window[1] = window[0] + 3;
    println!("{window:?}");
    println!("{data:?}");
}
""",
    "wrap_split": """
fn halve(data: &mut [i32], n: usize) -> (&mut [i32], &mut [i32]) {
    data.split_at_mut(n)
}
fn main() {
    let mut values = [1,2,3,4];
    let (left, right) = halve(&mut values[..], 2);
    left[0] = right[1];
    println!("{values:?}");
}
""",
    "signed_address": """
fn main() {
    let addr = -1isize;
    let ptr = addr as *const i32;
    let p = 98304u32 as *mut i16;
    println!("{} {}", ptr as usize, p as u16);
}
""",
    "static_state": """
static mut COUNT: u32 = 7;
static mut CODE: i64 = 0;
unsafe fn advance(amount: u32) {
    unsafe { COUNT += amount; CODE = COUNT as i64; }
}
fn current() -> u32 {
    unsafe { *(&raw const COUNT) }
}
fn main() {
    let ptr = &raw mut CODE;
    unsafe {
        advance(2);
        advance(3);
        *ptr *= 2;
        println!("{} {}", current(), *ptr);
    }
}
""",
}

INVALID = {
    "borrowed_slice_variant_cannot_extend_lifetime": """
enum Buffer<'a> { Borrowed(&'a [u8]), Owned(Box<[u8]>) }
fn first(buffer: &Buffer<'_>) -> u8 {
    match buffer {
        Buffer::Borrowed(bytes) => bytes[0],
        Buffer::Owned(bytes) => bytes[0],
    }
}
fn main() {
    let mut buffer: Buffer<'static> = Buffer::Borrowed(b"static");
    println!("{}", first(&buffer));
    let data = [42];
    buffer = Buffer::Borrowed(&data);
    println!("{}", first(&buffer));
}
""",
    "forget_moves_the_value_out_of_the_join": """
struct Handle { id: u32 }
impl Drop for Handle { fn drop(&mut self) {} }
fn choose(value: Handle, forget: bool) {
    if forget { std::mem::forget(value); }
    println!("{}", value.id);
}
fn main() { choose(Handle { id: 1 }, false); }
""",
    "allocator_call_requires_unsafe": """
use std::alloc::Layout;
fn main() { let _ = std::alloc::alloc(Layout::new::<i32>()); }
""",
    "variant_scalar_conflicts_with_owner": SCALAR_VARIANT_LOAN + """
fn main() {
    let mut data = Storage::Heap { key: 3, len: 4 };
    let (_, len) = data.parts();
    data = Storage::Inline;
    println!("{}", *len);
}
""",
    "variant_scalar_cannot_outlive_receiver": SCALAR_VARIANT_LOAN.replace(
        "(u32, &mut usize)", "(u32, &'static mut usize)") + "fn main() {}",
    "variant_scalar_cannot_alias_call_arguments": SCALAR_VARIANT_LOAN + """
fn add(a: &mut usize, b: &mut usize) { *a += 1; *b += 1; }
fn main() {
    let mut data = Storage::Heap { key: 3, len: 4 };
    let (_, len) = data.parts();
    add(len, len);
}
""",
    "selected_scalar_stays_borrowed_during_formatting": """
fn main() {
    let mut a = 1;
    let mut b = 2;
    let mut x = &mut a;
    x = &mut b;
    println!("{} {}", *x, b);
}
""",
    "cannot_write_through_const_pointer_to_inline_storage": """
use std::mem::MaybeUninit;
fn main() {
    let mut data: MaybeUninit<[i32; 4]> = MaybeUninit::uninit();
    let pointer = data.as_mut_ptr() as *const i32;
    unsafe { pointer.write(21); }
}
""",
    "cannot_change_variant_while_borrowing_its_slice": ENUM_SLICE_BACKING + """
fn main() {
    let mut buffer: Buffer<i32> = Buffer { data: Store::Inline([10, 20, 30, 40]), len: 2 };
    let slice = &mut buffer[..];
    buffer.data = Store::Heap(vec![1, 2]);
    println!("{}", slice[0]);
}
""",
    "borrowed_full_range_prevents_overlapping_write": FULL_RANGE_INDEX + """
fn project(buffer: &mut Buffer<i32>) -> &mut [i32] {
    &mut buffer[..]
}
fn main() {
    let mut buffer = Buffer::<i32> { items: [1, 2, 3, 4], len: 2 };
    let slice = project(&mut buffer);
    buffer.items[0] = 12;
    println!("{}", slice[0]);
}
""",
    "drop_full_range_requires_unsafe": """
fn main() {
    let mut values = [1u32, 2, 3];
    std::ptr::drop_in_place(&mut values[..]);
}
""",
    "raw_parts_move_the_original_vector": """
fn main() {
    let values = vec![1u32];
    let (ptr, len, cap) = values.into_raw_parts();
    println!("{}", values.len());
    let _ = unsafe { Vec::from_raw_parts(ptr, len, cap) };
}
""",
    "raw_parts_recovery_requires_unsafe": """
fn main() {
    let values = vec![1u32];
    let (ptr, len, cap) = values.into_raw_parts();
    let _ = Vec::from_raw_parts(ptr, len, cap);
}
""",
    "mutable_option_payload_cannot_overlap_owner": """
fn main() {
    let mut value = Some(40);
    if let Some(payload) = &mut value {
        value = None;
        *payload += 1;
    }
}
""",
    "mutable_option_payload_cannot_escape": """
fn escape(fallback: &mut i32) -> &i32 {
    let mut value = Some(40);
    if let Some(payload) = &mut value { return &*payload; }
    fallback
}
fn main() {}
""",
    "mutable_callback_receiver_cannot_overlap_capture": """
struct Counter { value: usize }
impl Counter {
    fn update<R>(&mut self, f: impl FnOnce(usize) -> R) -> R { f(self.value) }
}
fn main() {
    let mut counter = Counter { value: 1 };
    counter.update(|value| counter.value + value);
}
""",
    "atomic_callback_cannot_return_mutable_loan": """
use std::sync::atomic::AtomicUsize;
fn apply<R>(atomic: &mut AtomicUsize, f: impl FnOnce(&mut usize) -> R) -> R {
    f(atomic.get_mut())
}
fn main() {
    let mut atomic = AtomicUsize::new(5);
    let escaped = apply(&mut atomic, |value| value);
    *escaped = 6;
}
""",
    "io_slice_stays_nominal": """
use std::io::IoSlice;
fn main() { let data = [4u8]; let _: &[u8] = IoSlice::new(&data); }
""",
    "io_slice_lifetime_escape": """
use std::io::IoSlice;
fn escape(data: &[u8]) -> IoSlice<'static> { IoSlice::new(data) }
fn main() {}
""",
    "io_slice_as_ref_retains_buffer_borrow": """
use std::io::IoSlice;
fn main() {
    let mut data = [4u8];
    let slice = IoSlice::new(&data);
    let borrow = slice.as_ref();
    data[0] = 7;
    println!("{}", borrow[0]);
}
""",
    "atomic_fmt_requires_debug_in_scope": """
use std::sync::atomic::AtomicUsize;
fn render(value: &AtomicUsize, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
    value.fmt(f)
}
fn main() {}
""",
    "atomic_invalid_ordering": """
use std::sync::atomic::{AtomicU16, Ordering};
fn main() { let value = AtomicU16::new(1); value.load(Ordering::Release); }
""",
    "atomic_move_out_of_static": """
use std::sync::atomic::AtomicBool;
static FLAG: AtomicBool = AtomicBool::new(false);
fn main() { let _n = FLAG.into_inner(); }
""",
    "replace_shared_destination": "fn main(){let x=1;let _=std::mem::replace(&x,2);}",
    "replace_conflicting_read": "fn main(){let mut x=1;let _=std::mem::replace(&mut x,x);}",
    "replace_wrong_type": "fn main(){let mut x=1i32;let _=std::mem::replace(&mut x,2u32);}",
    "replace_short_reference": """
fn main() {
    let mut dest: &'static i32 = &1;
    let n = 2;
    let _ = std::mem::replace(&mut dest, &n);
}
""",
    "replace_nested_short_reference": """
struct Holder<'a>(&'a i32);
fn main() {
    let mut dest: Holder<'static> = Holder(&1);
    {
        let n = 3;
        let _old = std::mem::replace(&mut dest, Holder(&n));
    }
    println!("{}", dest.0);
}
""",
    "stored_scalar_loan_owner_conflict": STORED_SCALAR_LOAN + """
fn main() {
    let mut input = 0;
    let first = capture(&mut input);
    let next = relay(first);
    input += 1;
    println!("{}", *next.input);
}
""",
    "stored_scalar_loan_move_from_shared": STORED_SCALAR_LOAN + """
fn main() {
    let mut input = 0;
    let frame = capture(&mut input);
    let shared = &frame;
    let field = shared.input;
    *field += 1;
}
""",
    "stored_scalar_loan_field_used_after_move": STORED_SCALAR_LOAN + """
fn main() {
    let mut input = 0;
    let frame = capture(&mut input);
    let field = frame.input;
    *field += 1;
    println!("{}", *frame.input);
}
""",
    "recursive_cursor_conflicts_with_root": RECURSIVE_CURSOR.replace(
        "score += 1;", "*root = Chain::End;"
    ),
    "extracted_payload_conflicts_with_owner": BOX_OPTION_PATTERN.replace(
        "root.2 += 3;", "let borrowed = &root.0; println!(\"{}\", (**left).2); let _ = borrowed;"
    ),
    "immutable_wrapper": CHECKED_DEREF.replace("mut list", "list"),
    "borrowed_wrapper": CHECKED_DEREF.replace(
        "list.push(2);", 'let view = &*list; list.push(2); println!("{}", view.len());'),
    "wrong_predicate": CHECKED_DEREF.replace("xs: &Vec<_>", "xs: &Vec<bool>").replace("vec![1]", "vec![1i32]"),
    "wrong_deref_field": CHECKED_DEREF.replace("&mut self.inner", "&mut self.missing"),
    "move_out_of_deref": CHECKED_DEREF.replace("list.push(2);", "let moved = *list;"),
    "zeroed_safe": "let _ = std::mem::zeroed::<i32>();",
    "zeroed_unknown": "unsafe { std::mem::zeroed(); }",
    "inferred_mut_pointer": "let n=1; let _ = &n as *mut _ as *const ();",
    "inferred_read_safe": "let n=1; let p=&n as *const _; let _ = *p;",
    "invalid_unit_cast": "fn accept(_: *const ()) {} fn main(){ let n=1; accept(&n as *const ()); }",
    "temporary_receiver": COUNTER + "fn main() { let a = make().inc(); a.inc(); }",
    "immutable_receiver": COUNTER + "fn main() { let c = make(); c.inc(); }",
    "receiver_conflict": COUNTER + "fn main() { let mut c = make(); let a = c.inc(); c.inc(); a.inc(); }",
    "payload_move": 'let x=Some("x".to_string()); let v=x.as_ref(); println!("{} {}", v.unwrap(), x.unwrap());',
    "payload_alias": 'let mut x=Some(4); let v=x.as_ref(); x=None; println!("{}", v.unwrap());',
    "borrowed_element": """
fn pick(a:&mut [i32],i:usize)->&mut i32 { &mut a[i] }
fn main() { let mut a=[1,2,3]; let slot=pick(&mut a,0); a[1]=2; *slot+=1; }
""",
    "shared_index_write": """
use std::ops::{Index,IndexMut};
struct Row([i32;3]);
impl Index<usize> for Row { type Output = i32; fn index(&self, i:usize) -> &Self::Output { &self.0[2-i] } }
fn main() { let mut a=Row([7,3,5]); a[1]+=4; }
""",
    "index_mut_receiver": """
use std::ops::{Index,IndexMut};
struct Row([i32;3]);
impl Index<usize> for Row { type Output = i32; fn index(&self, i:usize) -> &Self::Output { &self.0[2-i] } }
impl IndexMut<usize> for Row {fn index_mut(&mut self,i:usize)->&mut Self::Output { &mut self.0[2-i] } }
fn main() { let mut a=Row([1,1,1]); a[a[0] as usize]=4; }
""",
    "borrowed_index": """
use std::ops::Deref;
struct View { data: [i32; 2], len: usize }
impl Deref for View { type Target = [i32]; fn deref(&self) -> &[i32] { &self.data[..] } }
fn bad(v: &mut View) { let n = &v[0]; v.len = 1; println!("{}", n); }
fn main() {}
""",
    "return_local": "fn bad(a: &mut [i32]) -> &mut [i32] { let mut b = [1]; &mut b[..] } fn main() {}",
    "return_other": "fn bad<'a>(a: &'a mut [i32], b: &mut [i32]) -> &'a mut [i32] { &mut b[..] } fn main() {}",
    "return_static": "fn bad(a: &mut [i32]) -> &'static mut [i32] { a } fn main() {}",
    "return_alias": "fn f(x: &mut [i32]) -> &mut [i32] { x } fn main() { let mut a = [1]; let v=f(&mut a); a[0]=2; v[0]=3; }",
    "raw_without_unsafe": "let mut a = [1,2]; let p = a.as_mut_ptr(); *p = 9;",
    "add_without_unsafe": "let mut a = [1,2]; let p = a.as_mut_ptr(); let q = p.add(1);",
    "outside_unsafe": "let mut a = [1,2]; let p = a.as_mut_ptr(); let v = slice::from_raw_parts_mut(p,1);",
    "not_mutable": "let v = [1,2]; let (l,r) = v.split_at_mut(1);",
    "shared_slice": "let mut v = [1,2]; let data = &v[..]; let (l,r) = data.split_at_mut(1);",
    "overlap": "let mut a = [1,2]; let (l,r) = a.split_at_mut(1); a[1] = 4; r[0] += 1;",
    "static_outside_unsafe": "STATE += 1;",
    "static_pointer": "let ptr = &raw const STATE; let x = *ptr;",
    "const_address": "let p = 1usize as *const u32; unsafe { *p = 2; }",
    "unsafe_raw_const_write": "let a = 1; let p = &raw const a; unsafe { *p = 4; }",
}

# These would have undefined behavior if run. Inspect only the generated
# code or diagnostic, without ever invoking the resulting programs.
UNBACKED = """
use std::slice;
fn main() {
    let raw = 0x3000usize as *mut i32;
    let window: &[i32] = unsafe { slice::from_raw_parts_mut(raw, 32) };
}
"""
DEREF = "fn main() { let p = 0usize as *const u32; let _ = unsafe { *p }; }"

# This is safe Rust and must panic at runtime even when both views are unused.
OUT_OF_BOUNDS = "fn main() { let mut a = [1,2]; let (x,y) = a.split_at_mut(3); }"


def verify(driver, work):
    def invoke(*args, status=0):
        result = subprocess.run(args, cwd=work, capture_output=True, timeout=60)
        if result.returncode != status:
            raise AssertionError((args, result.returncode, result.stdout, result.stderr))
        return result

    rustc = ["rustc", "--edition=2024", "-Awarnings", "-C", "overflow-checks=yes"]
    for name, source in POSITIVE.items():
        path = work / f"{name}.rs"
        path.write_text(source)
        invoke(*rustc, path, "-o", "reference")
        expected = invoke(work / "reference")
        actual = invoke(driver, "run", path)
        if (actual.stdout, actual.stderr) != (expected.stdout, expected.stderr):
            raise AssertionError((name, expected, actual))

    for name, body in INVALID.items():
        path = work / f"{name}.rs"
        path.write_text(body if "fn main()" in body else "use std::slice; static mut STATE: u32 = 0; fn main() {" + body + "}")
        invoke(*rustc, path, "--emit=metadata", status=1)
        result = invoke(driver, "check", path, status=1)
        if b"blood trap:" in result.stderr:
            raise AssertionError((name, result.stderr))

    path = work / "unbacked.rs"
    path.write_text(UNBACKED)
    invoke(*rustc, path, "--emit=metadata")
    emitted = invoke(driver, "emit", path)
    if b"tt_no_storage<i32>" not in emitted.stdout or b"assert false" not in emitted.stdout:
        raise AssertionError("unbacked slices must trap before creating a view")
    path = work / "deref.rs"
    path.write_text(DEREF)
    if b"cannot dereference an integer address" not in invoke(driver, "check", path, status=1).stderr:
        raise AssertionError("missing integer dereference diagnostic")

    for name, source in {
        "out_of_bounds": OUT_OF_BOUNDS,
        "deref_guard": CHECKED_DEREF.replace("!xs.is_empty()", "xs.is_empty()"),
    }.items():
        path = work / f"{name}.rs"
        path.write_text(source)
        invoke(*rustc, path, "-o", "reference")
        invoke(work / "reference", status=101)
        result = subprocess.run([driver, "run", path], cwd=work, capture_output=True, timeout=60)
        if result.returncode == 0 or b"assertion_failed" not in result.stderr:
            raise AssertionError((name, result))

    # A second recovery of an owned allocation is undefined in Rust.
    # Run only the translated binary and require the ownership check to trap.
    path = work / "double_raw_vec_recovery.rs"
    path.write_text("""
fn main() {
    let values = vec![1u32];
    let (ptr, len, cap) = values.into_raw_parts();
    let first = unsafe { Vec::from_raw_parts(ptr, len, cap) };
    drop(first);
    let second = unsafe { Vec::from_raw_parts(ptr, len, cap) };
    println!("{}", second.len());
}
""")
    invoke(*rustc, path, "--emit=metadata")
    result = subprocess.run([driver, "run", path], cwd=work, capture_output=True, timeout=60)
    if result.returncode == 0 or b"assertion_failed" not in result.stderr:
        raise AssertionError(("double_raw_vec_recovery", result))
    # A slice of integers may only cover initialized elements. Compile
    # the Rust fixture, then run only the translation's checked path.
    path = work / "uninitialized_inline_prefix.rs"
    path.write_text("""
use std::{mem::MaybeUninit, slice};
fn main() {
    let mut data: MaybeUninit<[i32; 4]> = MaybeUninit::uninit();
    let pointer = data.as_mut_ptr() as *mut i32;
    unsafe {
        pointer.write(21);
        let values = slice::from_raw_parts(pointer, 2);
        println!("{}", values.len());
    }
}
""")
    invoke(*rustc, path, "--emit=metadata")
    result = subprocess.run([driver, "run", path], cwd=work, capture_output=True, timeout=60)
    if result.returncode == 0 or b"assertion_failed" not in result.stderr:
        raise AssertionError(("uninitialized_inline_prefix", result))
    # Check that the old allocation is invalidated even when reallocating
    # preserves its contents. The Rust fixture is compiled only.
    path = work / "read_after_reallocation.rs"
    path.write_text("""
use std::{alloc::Layout, ptr::NonNull};
fn main() {
    unsafe {
        let layout = Layout::new::<i32>();
        let bytes = NonNull::new(std::alloc::alloc_zeroed(layout)).unwrap().as_ptr();
        let _new = NonNull::new(std::alloc::realloc(bytes, layout, 8)).unwrap();
        println!("{}", bytes.read());
    }
}
""")
    invoke(*rustc, path, "--emit=metadata")
    result = subprocess.run([driver, "run", path], cwd=work, capture_output=True, timeout=60)
    if result.returncode == 0 or b"assertion_failed" not in result.stderr:
        raise AssertionError(("read_after_reallocation", result))
    print(f"memory: {len(POSITIVE)} matching runs, {len(INVALID)} rejections, 7 guard checks")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    os.environ["PATH"] = str(ROOT / ".toolchain" / "bin") + os.pathsep + os.environ["PATH"]
    os.environ.setdefault("BLOOD_TOOLCHAIN", "local")
    os.environ.setdefault("BLOOD_CALLS", "off")
    with tempfile.TemporaryDirectory(prefix="tetanus-memory-") as temp:
        verify(args.driver.resolve(), Path(temp))


if __name__ == "__main__":
    main()
