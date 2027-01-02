"""Compare pointer operations and exercise Blood-only guards."""
import argparse
from pathlib import Path
import platform
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

PINNED_SLICE = """
use std::pin::Pin;
fn read<'a>(slot: Pin<&'a mut &[u16]>) -> &'a [u16] { *slot }
fn consume(mut slot: Pin<&mut &[u16]>, count: usize) {
    *slot = &slot[count..];
}
fn main() {
    let bytes = [10u16, 20, 30, 40];
    let next = [50u16, 60, 70, 80];
    let mut slot = &bytes[1..];
    consume(Pin::new(&mut slot), 1);
    let got = read(Pin::new(&mut slot));
    println!("{} {}", got.len(), got[0]);
    slot = &next[1..];
    consume(Pin::new(&mut slot), 2);
    println!("{} {}", slot.len(), slot[0]);
    consume(Pin::new(&mut slot), 1);
    println!("{}", slot.len());
}
"""

BORROWED_SLICE_RESULT = """
use std::pin::Pin;
enum Completion<T> { Ready(T), Pending }
fn read<'a>(slot: Pin<&'a mut &[u16]>, ready: bool) -> Completion<Result<&'a [u16], u32>> {
    if ready { Completion::Ready(Ok(*slot)) } else { Completion::Pending }
}
fn tail(input: &[u16]) -> Result<&[u16], u32> {
    if input.is_empty() { Err(42) } else { Ok(&input[1..]) }
}
fn relay<'a>(input: &'a [u16], _: &[u16]) -> Result<&'a [u16], u32> {
    let view = tail(input)?;
    Ok(view)
}
fn main() {
    let mut input = [10u16, 20, 30];
    let mut slot = &input[1..];
    let got = read(Pin::new(&mut slot), true);
    match got {
        Completion::Ready(result) => match result {
            Ok(view) => println!("{} {}", view[0], view.len()),
            Err(error) => println!("{error}"),
        },
        Completion::Pending => (),
    }
    input[1] = 66;
    if let Ok(view) = relay(&input[..], &input[0..0]) {
        println!("{}", view[0]);
    }
    match relay(&input[0..0], &input[..]) {
        Ok(_) => (),
        Err(error) => println!("{error}"),
    }
}
"""

PINNED_SPLIT = """
use std::pin::Pin;
fn take<'a>(mut slot: Pin<&'a mut &[u16]>, requested: usize) -> &'a [u16] {
    let count = std::cmp::min(slot.len(), requested);
    let pair = slot.split_at(count);
    *slot = pair.1;
    let rest = pair.1;
    *slot = rest;
    *slot = slot.split_at(0).1;
    pair.0
}
fn main() {
    let data = [10u16, 20, 30, 40, 50, 60];
    let parts = (&data[1..]).split_at(1);
    let head = parts.0;
    let tail = parts.1;
    println!("{} {}", head[0], tail[0]);
    let mut slot = &data[1..5];
    let first = take(Pin::new(&mut slot), 1);
    println!("{} {}", first.len(), first[0]);
    let second = take(Pin::new(&mut slot), 2);
    println!("{} {}", second[0], second[1]);
    let end = take(Pin::new(&mut slot), 8);
    println!("{} {}", end.len(), slot.len());
}
"""

INITIALIZED_BYTE_VIEW = """
use std::mem::MaybeUninit;
unsafe fn as_slots(slice: &mut [u8]) -> &mut [MaybeUninit<u8>] {
    unsafe { &mut *(slice as *mut [u8] as *mut [MaybeUninit<u8>]) }
}
fn main() {
    let mut data = [1u8, 2, 3, 4, 5];
    let slots = unsafe { as_slots(&mut data[1..4]) };
    let before = unsafe { slots[1].assume_init() };
    let tail = &mut slots[1..];
    tail[0].write(42);
    let after = unsafe { tail[0].assume_init_read() };
    println!("{} {} {} {}", before, after, data[2], data[4]);
    let mut new = [MaybeUninit::<u8>::uninit(), MaybeUninit::<u8>::new(11)];
    new[0].write(17);
    println!("{} {}", unsafe { new[0].assume_init() }, unsafe { new[1].assume_init() });
}
"""

BORROWED_BYTE_RECORD = """
use std::mem::MaybeUninit;
unsafe fn as_slots(slice: &mut [u8]) -> &mut [MaybeUninit<u8>] {
    unsafe { &mut *(slice as *mut [u8] as *mut [MaybeUninit<u8>]) }
}
struct Buffer<'a> {
    data: &'a mut [MaybeUninit<u8>],
    filled: usize,
    initialized: usize,
}
impl<'a> Buffer<'a> {
    fn new(bytes: &'a mut [u8]) -> Self {
        let initialized = bytes.len();
        let data = unsafe { as_slots(bytes) };
        Self { data, filled: 0, initialized }
    }
    fn fresh(data: &'a mut [MaybeUninit<u8>]) -> Self {
        Self { data, filled: 0, initialized: 0 }
    }
    fn push(&mut self, byte: u8) {
        self.data[self.filled].write(byte);
        self.filled += 1;
        if self.filled > self.initialized { self.initialized = self.filled; }
    }
    fn byte(&self, offset: usize) -> u8 {
        assert!(offset < self.initialized);
        unsafe { self.data[offset].assume_init_read() }
    }
    fn remaining(&self) -> usize { self.data.len() - self.filled }
}
fn append(buffer: &mut Buffer<'_>, byte: u8) { buffer.push(byte); }
fn main() {
    let mut bytes = [10u8, 20, 30, 40];
    let mut raw = Buffer::new(&mut bytes[1..3]);
    println!("{} {}", raw.byte(1), raw.remaining());
    append(&mut raw, 42);
    raw.push(22);
    println!("{} {}", raw.byte(0), raw.remaining());
    println!("{} {} {}", bytes[0], bytes[1], bytes[2]);
    let mut slots = [MaybeUninit::new(91u8), MaybeUninit::uninit(), MaybeUninit::new(17)];
    let mut fresh = Buffer::fresh(&mut slots[1..3]);
    append(&mut fresh, 55);
    println!("{} {}", fresh.byte(0), fresh.remaining());
    println!("{} {} {}", unsafe { slots[0].assume_init() },
        unsafe { slots[1].assume_init() }, unsafe { slots[2].assume_init() });
}
"""

BORROWED_BYTE_PREFIX = BORROWED_BYTE_RECORD.replace(
    "struct Buffer<'a>", """unsafe fn slot_bytes(data: &[MaybeUninit<u8>]) -> &[u8] {
    unsafe { &*(data as *const [MaybeUninit<u8>] as *const [u8]) }
}
struct Buffer<'a>""",
).replace(
    "    fn remaining", """    fn filled(&self) -> &[u8] {
        let prefix = &self.data[..self.filled];
        unsafe { slot_bytes(prefix) }
    }
    fn remaining""",
).replace(
    '    println!("{} {}", raw.byte(0), raw.remaining());',
    '    let prefix = raw.filled();\n    println!("{} {}", prefix[0], prefix[1]);',
).replace(
    "    let mut slots = [MaybeUninit::new(91u8), MaybeUninit::uninit(), MaybeUninit::new(17)];",
    """    let mut slots = [MaybeUninit::<u8>::uninit(); 3];
    slots[0] = MaybeUninit::new(91);
    slots[2].write(17);""",
).replace(
    "    append(&mut fresh, 55);", """    println!("{}", fresh.filled().len());
    append(&mut fresh, 55);
    let first = fresh.filled();
    println!("{}", first[0]);
    fresh.push(73);""",
).replace(
    '    println!("{} {}", fresh.byte(0), fresh.remaining());',
    '    let view = fresh.filled();\n    println!("{} {}", view[0], view[1]);',
)

BORROWED_BYTE_MUTABLE = BORROWED_BYTE_PREFIX.replace(
    "struct Buffer<'a>", """unsafe fn mutable_slot_bytes(data: &mut [MaybeUninit<u8>]) -> &mut [u8] {
    unsafe { &mut *(data as *mut [MaybeUninit<u8>] as *mut [u8]) }
}
struct Buffer<'a>""",
).replace(
    "    fn remaining", """    fn filled_mut(&mut self) -> &mut [u8] {
        let prefix = &mut self.data[..self.filled];
        unsafe { mutable_slot_bytes(prefix) }
    }
    fn unfilled_mut(&mut self) -> &mut [MaybeUninit<u8>] {
        &mut self.data[self.filled..]
    }
    fn take(&mut self, n: usize) -> Buffer<'_> {
        let n = std::cmp::min(self.remaining(), n);
        Buffer::fresh(&mut self.unfilled_mut()[..n])
    }
    fn remaining""",
).replace(
    "    let prefix = raw.filled();", """    let whole = raw.filled_mut();
    let nested = &mut whole[1..];
    nested[0] = 66;
    let prefix = raw.filled();""",
).replace(
    "    fresh.push(73);", """    let filled = fresh.filled_mut();
    filled[0] = 73;
    let mut tail = fresh.take(1);
    tail.push(92);
    let mut next = fresh.take(1);
    next.push(18);""",
).replace(
    '    println!("{} {}", view[0], view[1]);',
    '    println!("{} {}", view[0], view.len());',
)

BORROWED_BYTE_COPY = BORROWED_BYTE_MUTABLE.replace(
    "    fn remaining", """    fn put_slice(&mut self, input: &[u8]) {
        let end = self.filled + input.len();
        let target = self.data[self.filled..end].as_mut_ptr().cast::<u8>();
        unsafe { target.copy_from_nonoverlapping(input.as_ptr(), input.len()); }
        self.filled = end;
        if end > self.initialized { self.initialized = end; }
    }
    fn remaining""",
).replace(
    "    append(&mut raw, 42);\n    raw.push(22);",
    "    let input = [42u8, 22];\n    raw.put_slice(&input);",
).replace(
    "    append(&mut fresh, 55);",
    "    let input = [55u8];\n    fresh.put_slice(&input);",
).replace(
    "    next.push(18);",
    "    let input = [18u8];\n    next.put_slice(&input);",
)

SLOT_COPY = """
use std::mem::MaybeUninit;
let source = [17u8, 22, 91, 40];
let mut slots = [MaybeUninit::<u8>::uninit(); 4];
slots[0].write(8);
slots[3].write(9);
let target: *mut u8 = slots[1..3].as_mut_ptr().cast::<u8>();
unsafe { std::ptr::copy_nonoverlapping(source[1..3].as_ptr(), target, 2); }
println!("{} {} {} {}", unsafe { slots[0].assume_init() },
    unsafe { slots[1].assume_init() }, unsafe { slots[2].assume_init() },
    unsafe { slots[3].assume_init() });
"""

VALID = {
    "commit_initialized_vector_tail": """
        fn append(v: &mut Vec<u8>, class: u8) {
            v.reserve(4);
            unsafe {
                let tail = v.as_mut_ptr().add(v.len());
                let width = match class {
                    0..=20 => { tail.write(12); 2 },
                    21..=189 => { tail.add(1).write(19); tail.write(13); 3 },
                    190..=255 => { tail.write(23); tail.add(1).write(35); tail.add(2).write(43); 4 },
                };
                tail.add(width - 1).write(55);
                v.set_len(v.len() + width);
            }
        }
        fn main() {
            let mut data = vec![89u8];
            append(&mut data, 0);
            append(&mut data, 21);
            append(&mut data, 255);
            println!("{:?}", data);
        }
    """,
    "pointer_offsets_constrain_branch_integers": """
fn forward(data: &[u8], flag: bool) -> u8 {
    let ptr = data.as_ptr();
    let skip = match flag { true => 3, false => 2 };
    unsafe { ptr.add(skip - 1).read() }
}
fn backward(data: &[u8], flag: bool) -> u8 {
    let ptr = unsafe { data.as_ptr().add(3) };
    let skip = if flag { -2 } else { -1 };
    unsafe { ptr.offset(skip).read() }
}
fn main() {
    let input = [1u8, 2, 3, 4];
    println!("{} {} {} {}", forward(&input, true), forward(&input, false),
             backward(&input, true), backward(&input, false));
}
""",
    "chunk_offsets_share_slice_backing": """
struct Reader<'a> { bytes: &'a [u8], position: usize }
fn start(position: usize) -> usize {
    println!("start {position}");
    position
}
impl<'a> Reader<'a> {
    fn read(&mut self) {
        let rest = &self.bytes[start(self.position)..];
        let alias = rest;
        self.position += 1;
        for chunk in alias.chunks_exact(2) {
            let first = chunk.as_ptr();
            self.position = unsafe { first.offset_from(self.bytes.as_ptr()) } as usize;
            let back = unsafe { rest.as_ptr().offset_from(first) };
            let tail = &chunk[1..];
            let last = unsafe { tail.as_ptr().read() };
            println!("{} {} {}", self.position, back, last);
        }
    }
}
fn main() {
    let input = [3u8, 4, 5, 6, 7, 8];
    let mut reader = Reader { bytes: &input, position: 1 };
    reader.read();
}
""",
    "integer_bit_counts": """
fn main() {
    let narrow = -3i8;
    println!("{} {} {} {} {} {}", narrow.count_ones(), narrow.count_zeros(),
        narrow.leading_ones(), narrow.leading_zeros(), narrow.trailing_ones(), narrow.trailing_zeros());
    let high = 1u128 << 127;
    let mid = 1i128 << 64;
    println!("{} {} {} {}", high.leading_zeros(), high.trailing_zeros(),
        u128::count_ones(high), mid.leading_zeros());
    let negative = -1i128;
    let zero = 0u128;
    println!("{} {} {} {} {} {}", negative.count_ones(), negative.leading_ones(),
        negative.trailing_ones(), zero.count_zeros(), zero.leading_zeros(), zero.trailing_zeros());
}
""",
    "borrowed_cursor_callback": """
use core::marker::PhantomData;
struct Scan<'a> {
    origin: *const u8,
    start: *const u8,
    end: *const u8,
    marker: PhantomData<&'a [u8]>,
}
impl<'a> Scan<'a> {
    fn new(bytes: &'a [u8]) -> Self {
        Self {
            origin: bytes.as_ptr(),
            start: bytes.as_ptr(),
            end: bytes.as_ptr().wrapping_add(bytes.len()),
            marker: PhantomData,
        }
    }
    unsafe fn next(&mut self, mut search: impl FnMut(*const u8, *const u8) -> Option<*const u8>) -> Option<usize> {
        let found = search(self.start, self.end)?;
        let index = found.offset_from(self.origin) as usize;
        self.start = found.add(1);
        Some(index)
    }
}
unsafe fn search(mut start: *const u8, end: *const u8) -> Option<*const u8> {
    while start < end {
        if *start == b'a' { return Some(start); }
        start = start.add(1);
    }
    None
}
fn main() {
    let bytes = b"xabcaba";
    let mut scan = Scan::new(&bytes[1..]);
    for _ in 0..5 {
        let next = unsafe { scan.next(|start, end| search(start, end)) };
        println!("{}", next.unwrap_or(9));
    }
}
""",
    "byte_copy_updates_initialized_ranges": BORROWED_BYTE_COPY,
    "byte_copy_updates_option_backed_ranges": SLOT_COPY.replace(
        "[MaybeUninit::<u8>::uninit(); 4]",
        "[MaybeUninit::new(0u8), MaybeUninit::uninit(), MaybeUninit::uninit(), MaybeUninit::new(0)]",
    ),
    "byte_copy_updates_standalone_slot_range": SLOT_COPY,
    "mutable_byte_ranges_write_through": BORROWED_BYTE_MUTABLE,
    "checked_byte_prefix_borrows_original_storage": BORROWED_BYTE_PREFIX,
    "borrowed_byte_record_writes_through": BORROWED_BYTE_RECORD,
    "initialized_byte_view_updates_backing": INITIALIZED_BYTE_VIEW,
    "pinned_slice_split": PINNED_SPLIT,
    "borrowed_slice_result": BORROWED_SLICE_RESULT,
    "pinned_slice_binding": PINNED_SLICE,
    "generic_unsafe_cell_storage": """
use std::cell::UnsafeCell;
use std::sync::atomic::{AtomicUsize, Ordering};
struct Slot<T>(UnsafeCell<T>);
fn main() {
    let scalar = Slot(UnsafeCell::new(42i32));
    let atomic = Slot(UnsafeCell::new(AtomicUsize::new(11)));
    let value = atomic.0.into_inner();
    println!("{} {}", scalar.0.into_inner(), value.load(Ordering::Relaxed));
}
""",
    "unsafe_cell_atomic_deref": """
use std::cell::UnsafeCell;
use std::ops::{Deref, DerefMut};
use std::sync::atomic::{AtomicUsize, Ordering};
struct State { inner: UnsafeCell<AtomicUsize> }
impl Deref for State {
    type Target = AtomicUsize;
    fn deref(&self) -> &Self::Target { unsafe { &*self.inner.get() } }
}
impl DerefMut for State {
    fn deref_mut(&mut self) -> &mut Self::Target { unsafe { &mut *self.inner.get() } }
}
fn main() {
    let mut state = State { inner: UnsafeCell::new(AtomicUsize::new(1)) };
    state.store(40, Ordering::Release);
    let previous = state.deref().load(Ordering::Acquire);
    *state.deref_mut() = AtomicUsize::new(previous + 1);
    (*state).fetch_add(1, Ordering::Relaxed);
    println!("{}", state.load(Ordering::Acquire));
}
""",
    "unsafe_cell_shared_place": """
use core::cell::UnsafeCell as Slot;
use std::sync::atomic::{AtomicUsize, Ordering};
fn bump(cell: &Slot<u32>) -> u32 {
    let ptr = cell.get();
    let read = ptr as *const u32;
    assert!(!read.is_null());
    unsafe { *ptr += 1; read.read() }
}
struct State { inner: Slot<AtomicUsize> }
fn main() {
    let cell = Slot::new(39u32);
    unsafe { cell.get().write(40); }
    println!("{} {} {}", bump(&cell), bump(&cell), cell.into_inner());
    let state = State { inner: Slot::new(AtomicUsize::new(1)) };
    unsafe { (&*state.inner.get()).store(42, Ordering::Release); }
    println!("{}", unsafe { (&*state.inner.get()).load(Ordering::Acquire) });
    println!("{} {}", std::mem::size_of::<Slot<AtomicUsize>>(),
        std::mem::size_of::<Option<Slot<bool>>>());
}
""",
    "guarded_scalar_reference": """
let mut n = 3i32;
let equal = 3i32;
let other = &equal as *const i32;
let before;
match n {
    ref mut z if { before = z as *const _; *z == 3 } => {
        assert_ne!(before, other);
        *z += 2;
        assert!(before == z as *const _);
    }
    _ => unreachable!(),
}
let mut tries = 0;
match n {
    2 => unreachable!(),
    ref mut z if { tries += 1; *z == 3 } => unreachable!(),
    ref mut z => *z += 1,
}
println!("{} {}", n, tries);
""",
    "guarded_binding_address": """
let before;
match 12i32 {
    ref mut z if { before = &z as *const _; true } => {
        assert_eq!(before, &z as *const _);
    }
    _ => unreachable!(),
}
let r;
match 8i32 {
    ref mut z if { r = z as &_; true } => {
        println!("{}", *r);
        *z += 1;
        println!("{}", *z);
    }
    _ => unreachable!(),
}
""",
    "slice_pointer_window": """
let mut a = [11u8, 22, 33, 44];
let wide = &mut a[1..3] as *mut [u8];
let thin: *mut u8 = wide as *mut u8;
unsafe { thin.add(1).write(9); }
let shared: *const [u8] = &a[1..];
println!("{} {} {:?}", shared.len(), unsafe { shared.cast::<u8>().read() }, a);
""",
    "slice_pointer_metadata": """
fn alter(xs: &mut [i32]) {
    let wide: *mut [i32] = xs;
    if !wide.is_empty() {
        unsafe { (*wide)[0] = 8; }
    }
    println!("{} {}", wide.len(), wide.is_null());
}
fn main() {
    let mut a = [1, 2, 3];
    alter(&mut a);
    alter(&mut a[1..1]);
    println!("{:?}", a);
}
""",
    "reassign_target": """
let a = 1;
let b = 2;
let mut p = &a as *const i32;
let old = p;
let next = &b;
unsafe {
    let first = &*p;
    p = next;
    println!("{} {} {}", *old, *first, *p);
    p = &a as *const i32;
    println!("{}", *p);
}
""",
    "address_pattern": """
const TAG: *const i32 = 30 as *const i32;
fn tagged(p: *const i32) -> bool {
    let read = || match p { TAG => true, _ => false };
    read()
}
fn main() {
    let classify = |p: *const i32| match p { TAG => 1, _ => 2 };
    let other = 31 as *const i32;
    println!("{} {} {} {}", tagged(TAG), tagged(other), classify(TAG), classify(other));
    println!("{} {}", TAG.addr(), TAG != other);
}
""",
    "promoted_reborrow": """
let a = &42i32 as *const i32;
let b = &raw const *a;
println!("{}", unsafe { *b });
""",
    "non_null_address": """
use std::ptr::NonNull;
#[repr(transparent)] struct Handle<T>(NonNull<T>);
impl<T> Copy for Handle<T>{}
impl<T> Clone for Handle<T>{fn clone(&self)->Self{*self}}
fn main(){
    let zero=NonNull::<u8>::new(std::ptr::null_mut());
    println!("{}",zero.is_none());
    let p=NonNull::new(16usize as *mut u32).unwrap();
    let h=Handle(p);
    println!("{} {}",h.0.as_ptr().addr(), std::mem::size_of::<Handle<u32>>());
}
""",
    "layout_debug": """
use std::alloc::Layout;
fn main(){
    let x=Layout::from_size_align(17,16).unwrap();
    println!("{:?} {:#?} {:x?}",x,x,x);
}
""",
    "typed_address": """
struct Node { next: *const Node }
struct Tag(*const u8);
fn is_end(n: *const Node) -> bool { n.is_null() }
fn main() {
    let node = Node { next: std::ptr::null::<Node>() };
    let other = Tag(std::ptr::null());
    println!("{}", other.0.is_null());
    let p: *mut [i16; 4] = std::ptr::null_mut();
    println!("{} {} {}", is_end(node.next), p.is_null(), std::mem::size_of::<*const Node>());
}
""",
    "pointer_window": """
struct Bytes { data: [u8; 4] }
fn fill(window: &mut [u8; 2]) { window[1] = 42; }
fn main() {
    let mut a = Bytes { data: [0u8; 4] };
    let ptr = unsafe { a.data.as_mut_ptr().add(1) }.cast::<[u8; 2]>();
    fill(unsafe { &mut *ptr });
    println!("{} {} {}", a.data[1], a.data[2], a.data[3]);
}
""",
    "initialized_bytes": """
use std::mem::MaybeUninit;
use std::str;
unsafe fn text(buf: &[MaybeUninit<u8>], n: usize) -> &str {
    let tail = unsafe { buf.get_unchecked(n..) };
    unsafe { str::from_utf8_unchecked(&*(tail as *const [MaybeUninit<u8>] as *const [u8])) }
}
fn main() {
    let mut b = [MaybeUninit::<u8>::uninit(); 3];
    b[1].write(195);
    b[2].write(169);
    println!("{}", unsafe { text(&b, 1) });
}
""",
    "fixed_window": """
use std::mem::MaybeUninit;
fn put(dst: &mut [MaybeUninit<u8>; 2], a: &[u8]) {
    unsafe { dst.get_unchecked_mut(1).write(*a.get_unchecked(0)) };
}
fn main() {
    let mut buf = [MaybeUninit::<u8>::uninit(); 5];
    let offset = 2usize;
    put((&mut buf[offset..4]).try_into().unwrap(), &[87]);
    let part: &mut [MaybeUninit<u8>; 2] = (&mut buf[2..4]).try_into().unwrap();
    part[0].write(4);
    println!("{} {}", unsafe { buf[2].assume_init() }, unsafe { buf[3].assume_init() });
}
""",
    "unchecked_range": """
fn main() {
    let a = [3, 4, 5];
    let tail = unsafe { a.get_unchecked(1..) };
    println!("{} {}", tail.len(), tail[1]);
}
""",
    "stored_slots": """
use std::mem::MaybeUninit;
fn main() {
    let mut slots = [MaybeUninit::<u8>::uninit(); 3];
    slots[1].write(9);
    let x = MaybeUninit::new(15i32);
    println!("{} {}", unsafe { slots[1].assume_init() }, unsafe { x.assume_init_read() });
}
""",
    "aligned": """
#[repr(C, align(8))]
struct Bytes([u8; 9]);
static DATA: Bytes = Bytes(*b"123456789");
fn main() {
    println!("{}", DATA.0[8]);
    println!("{} {}", std::mem::size_of::<Bytes>(), std::mem::align_of::<Bytes>());
}
""",
    "union_storage": """
#[repr(C)]
union Words { first: i32, second: i32 }
fn main(){
    let mut w = Words { second: 13 };
    let a = unsafe { w.first };
    w.first = 14;
    unsafe { w.second += 3; }
    println!("{} {} {}", a, unsafe { w.first }, std::mem::size_of::<Words>());
}
""",
    "allowed_null_store_on_untaken_path": """
#![allow(deref_nullptr)]
fn main() {
    if false { unsafe { *std::ptr::null_mut::<u8>() = 2; } }
    println!("continued");
}
""",
    "union_scalar_reinterpretation": """
#[repr(C)]
#[derive(Clone, Copy)]
union Word { bytes: [u8; 4], word: u32 }
fn main() {
    let mut w = Word { bytes: [3, 2, 1, 0] };
    let previous = w;
    w.word = 0x10203040;
    let bytes = unsafe { w.bytes };
    println!("{} {} {} {}", unsafe { previous.word }, bytes[0],
        std::mem::size_of::<Word>(), std::mem::align_of::<Word>());
}
""",
    "allocation_layout": """
use std::alloc::Layout;
fn main() {
    let l = Layout::new::<[u64; 3]>();
    let other = Layout::from_size_align(9, 8).unwrap();
    println!("{} {} {} {}", l.size(), l.align(), other.size(), other.align());
    println!("{} {} {} {}", Layout::from_size_align(1, 0).is_err(),
        Layout::from_size_align(0, 4).is_ok(), Layout::from_size_align(7, 3).is_err(),
        Layout::from_size_align(usize::MAX, 8).is_err());
}
""",
    "address_without_load": """
fn main() {
    let p = std::ptr::null_mut::<i32>();
    let addr = &raw const *p;
    let ptr: *const i32 = core::ptr::null();
    let local = 23i32;
    let a = &local as *const i32;
    let b = &raw const *a;
    let boxed = Box::new(27);
    let c = &*boxed as *const i32;
    println!("{} {} {} {}", addr.is_null(), ptr.is_null(), unsafe { *b }, unsafe { *c });
}
""",
    "raw_end": """
fn main() {
    let a = [2, 4];
    let p = a.as_ptr();
    let end = unsafe { p.add(2) };
    let copy = &raw const *end;
    println!("{} {}", copy.is_null(), unsafe { copy.offset_from(p) });
}
""",
    "empty_types": """
use core::mem::MaybeUninit as Storage;
struct Marker;
fn main() {
    let a: [Marker; 3] = unsafe { Storage::uninit().assume_init() };
    let b = unsafe { std::mem::MaybeUninit::<Marker>::uninit().assume_init() };
    let c: [Marker; 2] = unsafe { std::mem::uninitialized() };
    println!("{} {} {}", a.len(), std::mem::size_of_val(&b), c.len());
}
""",
    "unsafe_context": """
unsafe fn add(n: i32) -> i32 { n + 2 }
unsafe fn first(n: i32) -> i32 { add(n) }
struct S;
impl S { unsafe fn call(n: i32) -> i32 { first(n) } }
fn main() { println!("{}", unsafe { S::call(7) }); }
""",
    "scalar": """
fn main() {
    let mut n = 5i32;
    let p: *mut i32 = &raw mut n;
    unsafe {
        let a = p.read();
        p.write(a + 2);
        let b = p.replace(11);
        println!("{} {} {}", a, b, p.read());
    }
    println!("{}", n);
}
""",
    "cursor": """
fn main() {
    let mut values = vec![2u32, 4, 5, 9];
    let p: *mut u32 = values.as_mut_ptr();
    unsafe {
        let end = p.add(4);
        end.sub(1).write(12);
        let middle = end.offset(-2);
        let old = middle.replace(7);
        println!("{} {} {}", old, middle.offset_from(p), p.offset_from(end));
        let shared = middle.cast_const();
        println!("{} {}", shared.read(), shared.is_null());
    }
    println!("{values:?}");
}
""",
    "between": """
use std::ptr;
fn main() {
    let source = [6u8, 7, 8, 9, 10];
    let mut dest = vec![0u8; 6];
    let r: *const u8 = source.as_ptr();
    let w = dest.as_mut_ptr();
    unsafe {
        ptr::copy_nonoverlapping(r.add(1), w.add(2), 3);
        w.copy_from_nonoverlapping(r.add(4), 1);
        ptr::write(w.add(5), ptr::read(r.add(1)));
    }
    println!("{source:?} {dest:?}");
}
""",
    "overlap": """
fn main() {
    let mut a = [1, 2, 3, 4, 5, 6];
    let q = a.as_mut_ptr();
    unsafe {
        std::ptr::copy(q, q.add(1), 5);
        q.add(2).copy_to(q, 3);
        q.add(4).copy_from(q.add(1), 2);
        q.copy_to_nonoverlapping(q.add(3), 3);
        q.add(6).copy_to_nonoverlapping(q.add(6), 0);
    }
    println!("{a:?}");
}
""",
    "views": """
use std::slice;
fn rewrite(xs: &mut [u16]) {
    let ptr = xs.as_mut_ptr();
    unsafe {
        ptr.add(2).write_unaligned(42);
        let part = slice::from_raw_parts(ptr.add(1), 2);
        println!("{} {:?}", ptr.add(2).read_unaligned(), part);
    }
}
fn main() {
    let mut a = [2u16, 4, 6, 8];
    rewrite(&mut a);
    println!("{a:?}");
}
""",
    "shared": """
fn main() {
    let data = vec![10i64, 12, 14];
    let start: *const i64 = data.as_ptr();
    let last = unsafe { start.add(2) };
    println!("{} {}", unsafe { last.read() }, unsafe { *last.sub(1) });
}
""",
    "state": """
static mut COUNTER: i32 = 0;
fn main() {
    let q = &raw mut COUNTER;
    unsafe {
        q.write(3);
        let old = std::ptr::replace(q, 7);
        println!("{} {}", old, q.read());
    }
}
""",
}
INVALID = {
    "chunk_offset_requires_unsafe": """
let data = [1u8, 2];
let slice = &data[..];
for chunk in slice.chunks_exact(1) {
    let _ = chunk.as_ptr().offset_from(slice.as_ptr());
}
""",
    "borrowed_cursor_cannot_outlive_slice": """
use core::marker::PhantomData;
struct Cursor<'a> { start: *const u8, marker: PhantomData<&'a [u8]> }
impl<'a> Cursor<'a> {
    fn new(bytes: &'a [u8]) -> Self { Self { start: bytes.as_ptr(), marker: PhantomData } }
}
fn escape<'a>() -> Cursor<'a> {
    let bytes = [1u8, 2, 3];
    Cursor::new(&bytes)
}
fn main() { let _ = escape(); }
""",
    "byte_copy_requires_unsafe": SLOT_COPY.replace(
        "unsafe { std::ptr::copy_nonoverlapping(source[1..3].as_ptr(), target, 2); }",
        "std::ptr::copy_nonoverlapping(source[1..3].as_ptr(), target, 2);",
    ),
    "nested_byte_range_blocks_receiver_mutation": BORROWED_BYTE_MUTABLE.replace(
        "    nested[0] = 66;", "    raw.push(9);\n    nested[0] = 66;",
    ),
    "nested_byte_range_blocks_parent_mutation": BORROWED_BYTE_MUTABLE.replace(
        "    nested[0] = 66;", "    whole[0] = 9;\n    nested[0] = 66;",
    ),
    "returned_byte_record_blocks_parent_mutation": BORROWED_BYTE_MUTABLE.replace(
        "    tail.push(92);", "    fresh.push(9);\n    tail.push(92);",
    ),
    "filled_prefix_blocks_receiver_mutation": BORROWED_BYTE_PREFIX.replace(
        "    let prefix = raw.filled();", "    let prefix = raw.filled();\n    raw.push(9);",
    ),
    "filled_prefix_blocks_backing_mutation": BORROWED_BYTE_PREFIX.replace(
        "    let view = fresh.filled();", "    let view = fresh.filled();\n    slots[1].write(9);",
    ),
    "borrowed_byte_record_blocks_caller_read": BORROWED_BYTE_RECORD.replace(
        "    append(&mut raw, 42);", '    println!("{}", bytes[1]);\n    append(&mut raw, 42);',
    ),
    "borrowed_byte_record_cannot_return_local_storage": BORROWED_BYTE_RECORD.replace(
        "fn append(", """fn invalid<'a>() -> Buffer<'a> {
    let mut data = [MaybeUninit::new(12u8)];
    Buffer { data: &mut data[..], filled: 0, initialized: 1 }
}
fn append(""",
    ),
    "initialized_byte_view_blocks_backing_write": INITIALIZED_BYTE_VIEW.replace(
        "    let before =", "    data[2] = 99;\n    let before =",
    ),
    "initialized_byte_view_read_requires_unsafe": INITIALIZED_BYTE_VIEW.replace(
        "unsafe { tail[0].assume_init_read() }", "tail[0].assume_init_read()",
    ),
    "pinned_slice_split_borrows_input": PINNED_SPLIT.replace(
        '    println!("{} {}", first.len(), first[0]);',
        '    println!("{}", slot.len());\n    println!("{} {}", first.len(), first[0]);',
    ),
    "pinned_slice_split_cannot_escape": PINNED_SPLIT.replace("-> &'a [u16]", "-> &'static [u16]"),
    "wrapped_slice_result_cannot_escape": BORROWED_SLICE_RESULT.replace(
        "Completion<Result<&'a [u16], u32>>", "Completion<Result<&'static [u16], u32>>",
    ),
    "wrapped_slice_result_keeps_pin_loan": BORROWED_SLICE_RESULT.replace(
        "    match got {", '    println!("{}", slot.len());\n    match got {',
    ),
    "wrapped_slice_result_keeps_loan_inside_match": BORROWED_SLICE_RESULT.replace(
        'Ok(view) => println!("{} {}", view[0], view.len()),',
        'Ok(view) => { println!("{}", slot.len()); println!("{} {}", view[0], view.len()); },',
    ),
    "slice_result_propagation_cannot_escape": BORROWED_SLICE_RESULT.replace(
        "    let view = tail(input)?;", "    let local = [50u16, 60];\n    let view = tail(&local[..])?;",
    ),
    "reborrow_pinned_slice_binding": PINNED_SLICE.replace(
        '    println!("{} {}", got.len(), got[0]);',
        '    consume(Pin::new(&mut slot), 1);\n    println!("{} {}", got.len(), got[0]);',
    ),
    "return_pinned_slice_as_static": PINNED_SLICE.replace("-> &'a [u16]", "-> &'static [u16]"),
    "mutate_guard_binding": "match 0 { ref mut z if { *z = 2; true } => (), _ => () }",
    "move_guard_binding": "match 0 { ref mut z if { drop(z); true } => (), _ => () }",
    "replace_guard_binding": "match 0 { ref mut z if { std::mem::replace(z, 2); true } => (), _ => () }",
    "guard_mut_address": "match 0 { ref mut z if { let _ = z as *mut i32; true } => (), _ => () }",
    "guard_borrow_used_in_arm": "let r; match 0 { ref mut z if { r = z as &_; true } => { *z = 1; println!(\"{}\", *r); }, _ => () }",
    "guard_borrow_escapes": "let r; match 0 { ref mut z if { r = z as &_; true } => (), _ => return, }; println!(\"{}\", *r);",
    "guard_false_path_uninitialized": "let n; match 0 { ref mut z if { n = *z; false } => (), _ => println!(\"{}\", n) }",
    "guard_assign_reference_outside_arm": "let mut r = &0; match 1 { ref mut z if true => { r = &*z; }, _ => () }; println!(\"{}\", *r);",
    "slice_mut_from_shared": "let a=[1u8];let _p=&a as *mut [u8];",
    "slice_wrong_element": "let a=[1u8];let _p=&a as *const [u16];",
    "slice_safe_deref": "let a=[1u8];let p=&a as *const [u8];let _s=&*p;",
    "borrowed_pointer_slot": "let a=1;let b=2;let mut p:*const i32=&a;let r=&p;p=&b;let _x=unsafe{**r};",
    "wrong_pointer_target": "let a=1;let mut p:*const i32=&a;p=&2u32;",
    "pointer_static": "static P:*const u8=1 as *const u8;",
    "address_pattern_type": "const P:*const u8=1 as *const u8;let p=1 as *const i32;match p{P=>(),_=>()}",
    "literal_mut_cast": "let a = &42 as *mut i32;",
    "literal_safe_deref": "let a = &42 as *const i32; let b = *a;",
    "non_null_const": "let _=std::ptr::NonNull::new(0usize as *const i32);",
    "non_null_mismatch": "let _=std::ptr::NonNull::<u32>::new(0usize as *mut u8);",
    "wide_null": "let _ = std::ptr::null::<[u32]>();",
    "unknown_raw": "let _ = std::ptr::null_mut::<Unknown>();",
    "window_needs_unsafe": "let mut a = [1u8; 3]; let p = a.as_mut_ptr().cast::<[u8;2]>(); let _ = &mut *p;",
    "extra_index": "let a = [1]; unsafe { let _ = a.get_unchecked(0,..); }",
    "safe_utf8": "let _ = std::str::from_utf8_unchecked(&[33u8]);",
    "thin_bytes": "let _ = 123usize as *const [u8];",
    "safe_unchecked": "let a = [1]; let _ = a.get_unchecked(0);",
    "shared_unchecked": "let a = [1]; unsafe { let _ = a.get_unchecked_mut(0); }",
    "wrong_element": "let mut a = [3u8]; let b: &mut [u16;1] = (&mut a[..]).try_into().unwrap();",
    "wrong_extent": "fn put(a: &mut [u8;2]) {} fn main() { put(&mut [3u8]); }",
    "safe_slot": "let n=std::mem::MaybeUninit::new(1i32); let _v=n.assume_init();",
    "immutable_slot": "let n=std::mem::MaybeUninit::<u8>::uninit(); n.write(1);",
    "invalid_align": "#[repr(align(3))] struct Odd(u8); fn main() {}",
    "unresolved_ptr": "let p = ptr::null::<i32>();",
    "union_copy": "#[derive(Copy)] union U{a:i32} fn main(){}",
    "union_clone": "#[derive(Clone)] union U{a:i32} fn main(){}",
    "safe_call": "struct S; impl S { unsafe fn f(){} } fn main(){ S::f(); }",
    "safe_union_read": "union U{a:u32} fn main(){ let u=U{a:1}; let _x=u.a; }",
    "default_lint_denies_direct_null_store": "fn main() { if false { unsafe { *std::ptr::null_mut::<u8>() = 2; } } }",
    "allow_null_lint_still_requires_unsafe": """
#![allow(deref_nullptr)]
fn main() { if false { *std::ptr::null_mut::<u8>() = 2; } }
""",
    "safe_union_modify": "union U{a:u32} fn main(){ let mut u=U{a:1}; u.a+=1; }",
    "two_union_fields": "union U{a:u32,b:u32} fn main(){ let u=U{a:1,b:2}; }",
    "two_c_union_fields": "#[repr(C)] union U{a:u32,b:[u8;4]} fn main(){ let u=U{a:1,b:[0;4]}; }",
    "union_drop_field": "union U{a:String} fn main(){ let u=U{a:String::new()}; }",
    "bad_reborrow": "let p = std::ptr::null::<i32>(); let _a = &raw mut *p;",
    "wrong_reborrow": "let p = 33u32; let _a = &raw const *p;",
    "null_untyped": "let p = core::ptr::null_mut();",
    "unsafe_reset": "unsafe fn a(){} unsafe fn b(){a();} fn c(){a();} c();",
    "safe_assume_init": "struct A; let x: A = std::mem::MaybeUninit::uninit().assume_init();",
    "wrong_raw_type": "let x = 23; let p = &x as *const u32; let a = x + 1i32;",
    "no_unsafe": "let a = [1u8]; let p = a.as_ptr(); let n = p.read();",
    "unsafe_cell_read_needs_unsafe": "let c = std::cell::UnsafeCell::new(42); let _ = *c.get();",
    "unsafe_cell_write_needs_unsafe": "let c = std::cell::UnsafeCell::new(42); c.get().write(41);",
    "unsafe_cell_const_write": "let c = std::cell::UnsafeCell::new(42); unsafe { *c.get().cast_const() = 41; }",
    "unsafe_cell_not_sync": """
fn needs_sync<T: Sync>(_: T) {}
fn main() {
    let c = std::cell::UnsafeCell::new(42);
    needs_sync(&c);
}
""",
    "unsafe_cell_atomic_deref_requires_unsafe": """
use std::cell::UnsafeCell;
use std::ops::Deref;
use std::sync::atomic::AtomicUsize;
struct State(UnsafeCell<AtomicUsize>);
impl Deref for State {
    type Target = AtomicUsize;
    fn deref(&self) -> &Self::Target { &*self.0.get() }
}
fn main() {}
""",
    "unsafe_cell_atomic_deref_wrong_target": """
use std::cell::UnsafeCell;
use std::ops::Deref;
use std::sync::atomic::{AtomicU32, AtomicUsize};
struct State(UnsafeCell<AtomicU32>);
impl Deref for State {
    type Target = AtomicUsize;
    fn deref(&self) -> &Self::Target { unsafe { &*self.0.get() } }
}
fn main() {}
""",
    "unsafe_cell_atomic_deref_private_field": """
use std::ops::Deref;
use std::sync::atomic::AtomicUsize;
mod storage {
    use std::cell::UnsafeCell;
    use std::sync::atomic::AtomicUsize;
    pub struct State { inner: UnsafeCell<AtomicUsize> }
}
impl Deref for storage::State {
    type Target = AtomicUsize;
    fn deref(&self) -> &Self::Target { unsafe { &*self.inner.get() } }
}
fn main() {}
""",
    "unsafe_cell_atomic_deref_cannot_move": """
use std::cell::UnsafeCell;
use std::ops::Deref;
use std::sync::atomic::AtomicUsize;
struct State(UnsafeCell<AtomicUsize>);
impl Deref for State {
    type Target = AtomicUsize;
    fn deref(&self) -> &Self::Target { unsafe { &*self.0.get() } }
}
fn main() { let state = State(UnsafeCell::new(AtomicUsize::new(1))); state.into_inner(); }
""",
    "write_shared": "let a = [1u8]; unsafe { a.as_ptr().write(3); }",
    "wrong_item": "let mut a = [1u8]; unsafe { a.as_mut_ptr().write(3u32); }",
    "incompatible_copy": "let a = [1u8]; let mut b = [0u32]; unsafe { a.as_ptr().copy_to(b.as_mut_ptr(), 1); }",
    "const_dst": "let a = [1u8]; let b = [0u8]; unsafe { a.as_ptr().copy_to(b.as_ptr(), 1); }",
    "no_copy_unsafe": "let a = [1u8]; let mut b = [0u8]; std::ptr::copy_nonoverlapping(a.as_ptr(), b.as_mut_ptr(), 1);",
    "const_write": "let mut n = 0; let p: *const i32 = &raw mut n; unsafe { p.write(2); }",
    "bad_offset": "let a = [1u8]; unsafe { let p = a.as_ptr().offset(1usize); }",
}

# The following would violate Rust pointer preconditions. Never run those
# Rust programs. Invoke only the bounded translations with no native pointers.
GUARDS = {
    "vector_tail_hole": """
        let mut bytes = Vec::<u8>::with_capacity(3);
        bytes.push(7);
        unsafe {
            let tail = bytes.as_mut_ptr().add(bytes.len());
            tail.add(1).write(42);
            bytes.set_len(3);
        }
    """,
    "byte_copy_checks_destination_range": SLOT_COPY.replace(
        "slots[1..3].as_mut_ptr()", "slots[1..2].as_mut_ptr()",
    ),
    "byte_copy_checks_source_range": SLOT_COPY.replace(
        "source[1..3].as_ptr()", "source[1..2].as_ptr()",
    ),
    "byte_copy_leaves_unwritten_slots_uninitialized": SLOT_COPY.replace(
        "source[1..3].as_ptr(), target, 2", "source[1..3].as_ptr(), target, 1",
    ),
    "past_window": "let a=[1u8,2,3];let p=&a[1..2] as *const [u8];unsafe { let _v=p.cast::<u8>().add(1).read(); }",
    "window_past_end": "let mut a = [1u8; 3]; let p = a.as_mut_ptr().cast::<[u8;4]>(); unsafe { let _ = &mut *p; }",
    "bad_utf8": "unsafe { let _ = std::str::from_utf8_unchecked(&[255u8]); }",
    "unwritten_bytes": """
use std::mem::MaybeUninit;
let b = [MaybeUninit::<u8>::uninit(); 1];
let s = &b[..];
unsafe { let _ = std::str::from_utf8_unchecked(&*(s as *const [MaybeUninit<u8>] as *const [u8])); }
""",
    "long_view": "let mut a = [1,2,3]; let b: &mut [i32;2] = (&mut a[..]).try_into().unwrap();",
    "short_view": "let mut a = [1,2,3]; let b: &mut [i32;2] = (&mut a[1..2]).try_into().unwrap();",
    "empty_slot": "let n=std::mem::MaybeUninit::<i32>::uninit(); unsafe { let _v = n.assume_init(); }",
    "past_end": "let a = [2,3]; unsafe { println!(\"{}\", a.as_ptr().add(2).read()); }",
    "underflow": "let a = [2,3]; unsafe { println!(\"{}\", a.as_ptr().sub(1).read()); }",
    "copy_bounds": "let mut a = [2,3]; let p = a.as_mut_ptr(); unsafe { p.copy_to(p.add(1),2); }",
    "overlap": "let mut a = [2,3,4]; let p = a.as_mut_ptr(); unsafe { p.copy_to_nonoverlapping(p.add(1),2); }",
    "negative": "let a = [2,3]; unsafe { println!(\"{}\", a.as_ptr().offset(-1).read()); }",
}


if platform.machine().lower() in {"aarch64", "arm64"}:
    VALID["neon_forwarded_load_and_lane_ops"] = """
use core::arch::aarch64::{uint8x16_t, vgetq_lane_u8, vld1q_u8 as load_bytes};
use std::arch::aarch64::{vpmaxq_u8, vreinterpretq_u16_u8, vshrn_n_u16,
    vreinterpret_u64_u8, vget_lane_u64};

#[target_feature(enable = "neon")]
unsafe fn load(ptr: *const u8) -> uint8x16_t { load_bytes(ptr) }
unsafe fn relay(ptr: *const u8) -> uint8x16_t { load(ptr) }

fn main() {
    let bytes = b"_abcdefghijklmnop";
    unsafe {
        let a = relay(bytes.as_ptr().add(1));
        let b = load(bytes.as_ptr());
        let pairs = vpmaxq_u8(a, b);
        let narrow = vshrn_n_u16::<4>(vreinterpretq_u16_u8(pairs));
        println!("{} {} {}", vgetq_lane_u8(a, 0), vgetq_lane_u8(a, 15),
                 vget_lane_u64(vreinterpret_u64_u8(narrow), 0));
    }
}
"""
    VALID["neon_table_store_and_saturating_multiply"] = """
use core::arch::aarch64::*;
use core::mem::MaybeUninit;

unsafe fn store(dst: *mut u8, value: u8) -> *mut u8 {
    unsafe {
        vst1q_u8(dst, vdupq_n_u8(value));
        dst.add(16)
    }
}

unsafe fn relay_store(dst: *mut u8) -> *mut u8 { unsafe { store(dst, 77) } }

fn main() {
    let source = [0u8, 1, 127, 128, 255, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];
    let mut destination = [0u8; 17];
    let mut slots = [MaybeUninit::<u8>::uninit(); 18];
    unsafe {
        let values = vld1q_u8(source.as_ptr());
        let table = vqtbl1q_u8(vrev64q_u8(values), values);
        let signed = vreinterpretq_s8_u8(table);
        vst1q_u8(destination.as_mut_ptr().add(1), vcgtzq_s8(signed));
        println!("{:?}", destination);
        let end = relay_store(slots.as_mut_ptr().cast::<u8>());
        end.cast::<u16>().write_unaligned(0x3344);
        assert_eq!(slots[15].assume_init(), 77);
        assert_eq!(slots[17].assume_init(), 0x33);

        let input = vdup_n_s32(i32::MIN);
        let product = vqdmulh_n_s32(input, i32::MIN);
        let widened = vshll_n_u16::<16>(vreinterpret_u16_s32(product));
        let lanes = vreinterpretq_u64_u8(vreinterpretq_u8_s16(vreinterpretq_s16_s32(
            vreinterpretq_s32_u32(widened),
        )));
        println!("{} {}", vgetq_lane_u64::<0>(lanes), vgetq_lane_u64::<1>(lanes));
    }
}
"""
    INVALID["neon_load_requires_unsafe"] = """
use core::arch::aarch64::vld1q_u8;
fn main() { let bytes = [1u8; 16]; let _ = vld1q_u8(bytes.as_ptr()); }
"""
    GUARDS["neon_load_cannot_cross_window"] = """
let bytes = [1u8; 16];
unsafe { let _ = std::arch::aarch64::vld1q_u8(bytes.as_ptr().add(1)); }
"""


VALID["byte_cursor_scalar_store"] = """
use std::mem::MaybeUninit;

unsafe fn store(dst: *mut u8, value: u8) {
    unsafe { *dst.add(1) = value; }
}

fn main() {
    let mut slots = [MaybeUninit::<u8>::uninit(); 3];
    let mut bytes = [17u8; 3];
    unsafe {
        store(slots.as_mut_ptr().cast::<u8>(), 72);
        store(bytes.as_mut_ptr(), 81);
        println!("{} {:?}", slots[1].assume_init(), bytes);
    }
}
"""

VALID["byte_cursor_in_record"] = """
use std::mem::MaybeUninit;
struct Buffer { bytes: [MaybeUninit<u8>; 8] }

unsafe fn write(dst: *mut u8) -> *mut u8 {
    unsafe {
        *dst = 65;
        dst.add(1).cast::<u16>().write_unaligned(0x4342);
        dst.add(3)
    }
}

impl Buffer {
    fn fill(&mut self) -> usize {
        unsafe {
            let end = write(self.bytes.as_mut_ptr().cast::<u8>());
            end.offset_from(self.bytes.as_ptr().cast::<u8>()) as usize
        }
    }
}

fn main() {
    let mut buffer = Buffer { bytes: [MaybeUninit::<u8>::uninit(); 8] };
    assert_eq!(buffer.fill(), 3);
    unsafe {
        assert_eq!(buffer.bytes[0].assume_init(), 65);
        assert_eq!(buffer.bytes[1].assume_init(), 66);
        assert_eq!(buffer.bytes[2].assume_init(), 67);
    }
}
"""

VALID["initialized_record_byte_prefix"] = """
use std::{mem::MaybeUninit, slice};
struct Buffer { bytes: [MaybeUninit<u8>; 8] }

unsafe fn write(dst: *mut u8, first: u8) -> *mut u8 {
    unsafe {
        *dst = first;
        dst.add(1).cast::<u16>().write_unaligned(0x4342);
        dst.add(3)
    }
}

impl Buffer {
    fn fill(&mut self, first: u8) -> &str {
        unsafe {
            let end = write(self.bytes.as_mut_ptr().cast::<u8>(), first);
            let len = end.offset_from(self.bytes.as_ptr().cast::<u8>()) as usize;
            let bytes = slice::from_raw_parts(self.bytes.as_ptr().cast::<u8>(), len);
            str::from_utf8_unchecked(bytes)
        }
    }
}

fn main() {
    let mut buffer = Buffer { bytes: [MaybeUninit::<u8>::uninit(); 8] };
    let first = buffer.fill(b'A');
    assert_eq!(first, "ABC");
    let second = buffer.fill(b'H');
    assert_eq!(second, "HBC");
}
"""

INVALID["live_record_byte_prefix"] = VALID["initialized_record_byte_prefix"].replace(
    '    assert_eq!(second, "HBC");',
    '    assert_eq!(first, "ABC");\n    assert_eq!(second, "HBC");',
)

VALID["raw_address_macros"] = """
use core::ptr;
struct Pair { first: u64, bytes: [u8; 2] }
static TABLE: Pair = Pair { first: 42, bytes: [3, 7] };

fn main() {
    let mut dst: usize = 1;
    let writable = core::ptr::addr_of_mut![dst];
    unsafe { *writable = 18; }
    let shared = ptr::addr_of!(TABLE);
    unsafe {
        let data = &*shared;
        println!("{} {} {}", dst, data.first, data.bytes[1]);
    }
}
"""

INVALID["raw_address_of_constant"] = """
const NUMBER: usize = 1;
fn main() { let _ = core::ptr::addr_of!(NUMBER); }
"""

GUARDS["uninitialized_record_byte_prefix"] = (
    VALID["initialized_record_byte_prefix"].split("fn main()", 1)[0]
    .replace("dst.add(3)", "dst.add(4)")
    + """
fn main() {
    let mut buffer = Buffer { bytes: [MaybeUninit::<u8>::uninit(); 8] };
    println!("{}", buffer.fill(b'A'));
}
"""
)

GUARDS["byte_cursor_scalar_store_cannot_cross_window"] = """
let mut slots = [std::mem::MaybeUninit::<u8>::uninit(); 1];
unsafe { *slots.as_mut_ptr().cast::<u8>().add(1) = 42; }
"""


def check(driver, work):
    def call(*args):
        return subprocess.run(args, cwd=work, capture_output=True, timeout=45)

    for name, body in {**VALID, **INVALID}.items():
        path = work / f"{name}.rs"
        path.write_text(body if "fn main()" in body else "fn main() {" + body + "}")
        rust = work / "rust"
        ref = call("rustc", "--edition=2021", "-Awarnings", path, "-o", rust)
        if name in INVALID:
            result = call(driver, "check", path)
            if ref.returncode != 1 or result.returncode != 1 or b"error" not in result.stderr:
                raise AssertionError((name, ref, result))
        else:
            ref.check_returncode()
            ref = call(rust)
            ref.check_returncode()
            result = call(driver, "run", path)
            if result.returncode or (ref.stdout, ref.stderr) != (result.stdout, result.stderr):
                raise AssertionError((name, ref, result))
    for name, body in GUARDS.items():
        path = work / f"guard_{name}.rs"
        path.write_text(body if "fn main()" in body else "fn main() {" + body + "}")
        result = call(driver, "run", path)
        if not result.returncode or b"assertion_failed" not in result.stderr:
            raise AssertionError((name, result))
    print(f"Pointers: {len(VALID)} runtime matches, {len(INVALID)} matching rejections, {len(GUARDS)} bounds guards")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tetanus-pointers-") as tmp:
        check(args.driver.resolve(), Path(tmp))


if __name__ == "__main__":
    main()
