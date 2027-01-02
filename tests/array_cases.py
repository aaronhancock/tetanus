"""Check constant array sizes, repeated values and dynamic vector counts."""

import argparse
import os
from pathlib import Path
import tempfile

from opaque_cases import ROOT, exercise

# Each expression is evaluated in both type and repeat positions.
VALID = [
    "{const N: usize=M+1; const M: usize=2; N}",
    "{const N: usize=1; ({const N: usize=2; N})+N}",
    "2 + 3 * 4", "(8 - 1) / 2", "14 % 4", "0b101 ^ 0x2", "(1 << 4u32) | 1",
    "0o20 >> 2", "{ 3 + 2 }", "const { 4 + 1 }", "true as usize", r"'\n' as usize",
    "4u8 as usize", "usize::MAX - usize::MAX", "!usize::MAX", "usize::BITS as usize", "u16::BITS as usize",
    "(usize::MAX << 2) & 15", "0usize", "1_2usize",
    "if false || true { 3 } else { 1 / 0 }",
]
INVALID = {
    "{const N: usize=1; const N: usize=2; N}": "duplicate local constant",
    "{const N: usize=true; N}": "expected usize",
    "{const N: usize=N; N}": "array length expression is too complex",
    "1u64": "expected usize",
    "true": "expected usize",
    "1 + 2i32": "expected usize",
    "1usize - 2": "overflow",
    "usize::MAX + 1": "overflow",
    "usize::MAX * 2": "overflow",
    "1 << 64": "shift overflow",
    "1 / 0": "division by zero",
    "1 % 0": "division by zero",
    "18446744073709551616": "integer literal out of range for 'usize'",
    "dynamic": "constant array length",
    "unknown": "constant array length",
}

PATTERN_ERRORS = {
    "copy_from_slice_overlapping_source": (
        "let mut bytes = [1u8, 2]; bytes[..1].copy_from_slice(&bytes[1..]);",
        "copy_from_slice borrows overlapping storage",
    ),
    "chunks_hold_shared_borrow": (
        "let mut data = [1u8, 2, 3]; let rest = &data[..]; "
        'for chunk in rest.chunks_exact(2) { data[0] = 9; println!("{}", chunk.len()); }',
        "assignment requires a mutable binding or field",
    ),
    "same_element": ("let mut a = [1, 2]; let [ref x, ..] = a; let [ref mut y, ..] = a; *y += *x;",
                     "overlapping array pattern borrows"),
    "possible_overlap": ("let mut a = [1, 2]; let v: &mut [i32] = &mut a; "
                         "if let [ref x, ..] = *v { if let [.., ref mut y] = *v { *y += *x; } }",
                         "overlapping array pattern borrows"),
    "whole_copy": ("let mut a = [1, 2]; let [ref mut x, ..] = a; let whole @ [..] = a; *x = 2;",
                   "array element is mutably borrowed"),
    "element_reborrow": ("let mut a = [1, 2]; let [ref mut x, ..] = a; let z = &*x; "
                         "let [ref mut y, ..] = a; *y = *z;", "ref mut requires a writable"),
    "rest_reborrow": ("let mut a = [1, 2]; let [_, ref mut tail @ ..] = a; let z = &tail[0]; "
                      "let [_, ref mut y] = a; *y = *z;", "ref mut requires a writable"),
    "guard_write": ("let mut a = [1, 2]; match a { [ref mut x, ..] if { *x = 9; true } => {}, _ => () }",
                    "assignment requires a mutable"),
    "arity": ("let [a] = [1, 2];", "wrong number"),
    "rest": ("let [.., x, ..] = [1, 2];", "duplicate rest"),
    "name": ("let [x, x] = [1, 2];", "duplicate array binding"),
    "refutable": ("let [x] = s;", "refutable array"),
    "non_exhaustive": ("match s { [] => (), [_, _, ..] => () }", "not exhaustive"),
    "guard": ("match s { [..] if true => () }", "not exhaustive"),
    "borrow_mismatch": ("let same = &[1, 2] == *s;", "expected &[i32; 2]"),
    "guard_mut": ("match [1] { [mut x] if { x += 1; true } => (), _ => () }", "mutable binding"),
    "unsized": ("if let &[x, rest @ ..] = s {}", "unsized slice"),
    "live_loan": ("let mut a = [1, 2]; let [ref x, ..] = a; a[0] = 3; let _y = *x;", "mutable binding"),
}

RUNTIME = {
    "integer_inferred_from_indexed_assignment": """
        struct Lookup;
        impl Lookup {
            const BIAS: u8 = 12;
            const fn shuffle(extra: bool) -> [u8; 4] {
                let mut data = [0u8; 4];
                let index = 1usize;
                let leading = if extra { 7 } else { 6 };
                data[index + 1] = leading;
                let trailing = leading - 1;
                data[index] = trailing;
                let mut count = 0;
                while count < 2 {
                    data[3] = Self::BIAS + count;
                    count += 1;
                }
                data
            }
        }
        const TABLE: [u8; 4] = Lookup::shuffle(true);
        fn main() { println!("{:?} {:?}", TABLE, Lookup::shuffle(false)); }
    """,
    "array_element_inferred_from_return_field": """
        struct Lookup { values: [u64; 3] }
        impl Lookup {
            const fn build(start: u64) -> Self {
                let mut values = [0; 3];
                let mut index = 0;
                while index < values.len() {
                    values[index] = start + index as u64;
                    index += 1;
                }
                Self { values }
            }
        }
        const LOOKUP: Lookup = Lookup::build(42);
        fn main() { println!("{:?}", LOOKUP.values); }
    """,
    "array_and_slice_as_ref": """
        fn from_slice(bytes: &[u8]) -> &[u8] {
            let view = bytes.as_ref();
            view
        }
        fn from_array(bytes: &[u8; 3]) -> &[u8] { bytes.as_ref() }
        fn main() {
            let bytes = [7u8, 12, 3];
            let a = from_slice(&bytes);
            let b = from_array(&bytes);
            println!("{} {} {}", a[0], b[1], a.len());
        }
    """,
    "checked_slice_ranges": """
        fn checked(xs: &[u8], start: usize, end: usize) -> Option<usize> {
            let selected = xs.get(start..=end)?;
            Some(selected.len())
        }
        fn suffix(xs: &[u8], start: usize) -> Option<usize> {
            let selected = xs.get(start..)?;
            Some(selected.len())
        }
        fn main() {
            let bytes = [10u8, 20, 30, 40];
            println!("{:?} {:?} {:?} {:?}", checked(&bytes, 1, 2), checked(&bytes, 2, 1),
                     checked(&bytes, 0, usize::MAX), checked(&bytes, 0, 4));
            println!("{:?} {:?} {:?}", suffix(&bytes, 4), suffix(&bytes, 5), suffix(&bytes, 1));
            assert!(bytes.get(..4).is_some());
            assert!(bytes.get(..).is_some());
            assert!(bytes.get(..=usize::MAX).is_none());
        }
    """,
    "lexicographic_array_order": """
        fn values(marker: u8, first: f32) -> [f32; 2] {
            println!("{}", marker);
            [first, 3.0]
        }
        fn main() {
            let lhs = [1u8, 2];
            let rhs = [1u8, 3];
            println!("{} {} {} {}", lhs < rhs, lhs <= lhs, rhs > lhs, lhs >= rhs);
            println!("{}", values(1, f32::NAN) < values(2, 1.0));
            let empty: [u8; 0] = [];
            println!("{} {}", empty < empty, empty <= empty);
        }
    """,
    "compound_assignment_from_boxed_array": """
        struct Table { masks: Box<[u16; 2]> }
        impl Table {
            fn search(&self, bytes: &[u8]) -> bool {
                let mut result = !1;
                for &byte in bytes.iter() {
                    result |= self.masks[usize::from(byte)];
                    result <<= 1;
                    if result & 2 == 0 { return true; }
                }
                false
            }
        }
        fn main() {
            let table = Table { masks: Box::from([0u16, 1u16]) };
            println!("{} {}", table.search(&[0]), table.search(&[1]));
        }
    """,
    "box_owns_copy_of_borrowed_slice": """
        extern crate alloc;
        fn owned(bytes: &[u8]) -> alloc::boxed::Box<[u8]> {
            alloc::boxed::Box::from(bytes)
        }
        fn main() {
            let mut input = [6u8, 7];
            let output = owned(&input);
            input[1] = 9;
            println!("{} {}", output[1], input[1]);
            let fixed: Box<[u8; 4]> = Box::from([0; 4]);
            let empty: Box<[u8; 0]> = Box::from([]);
            println!("{} {} {}", output.len(), fixed.len(), empty.is_empty());
        }
    """,
    "inferred_constant_table_and_box": """
        const fn make_table() -> [i16; 8] {
            let mut table = [0; 8];
            let mut index = 0;
            while index < 8 {
                table[index] = if index == 1 { -1 } else { (index as i16) * 4 };
                _ = &mut index;
                index += 1;
            }
            table
        }
        static TABLE: [i16; 8] = make_table();
        fn main() {
            let mut boxed: Box<[u16; 256]> = Box::from([0; 256]);
            boxed[255] = u16::MAX;
            let pair = Box::<[u8; 2]>::from([124, 255]);
            println!("{} {} {} {} {} {}", TABLE[0], TABLE[1], TABLE[7],
                     boxed[255], pair[0], pair[1]);
        }
    """,
    "slice_chunks_and_byte_arrays": """
struct Reader<'a> { bytes: &'a [u8], position: usize }
impl<'a> Reader<'a> {
    fn step(&mut self) {
        let rest = &self.bytes[self.position..];
        for chunk in rest.chunks_exact(2) {
            let word = u16::from_be_bytes(chunk.try_into().unwrap());
            self.position += chunk.len();
            println!("{} {}", self.position, word);
        }
        let exact: Result<[u8; 3], std::array::TryFromSliceError> = rest.try_into();
        println!("{} {}", exact.is_err(), i16::from_le_bytes([0, 255]));
    }
}
fn main() {
    let input = [1u8, 2, 3, 4, 5, 6];
    let mut reader = Reader { bytes: &input, position: 1 };
    reader.step();
    let slice = &input[1..3];
    let fixed: Result<[u8; 2], std::array::TryFromSliceError> = TryFrom::try_from(slice);
    let empty: Result<[u8; 0], std::array::TryFromSliceError> = (&input[..0]).try_into();
    println!("{} {}", fixed.unwrap()[1], empty.is_ok());
}
""",
    "whole_array_parameter": """
fn sum(a @ [b, mid @ .., c]: [i32; 4]) -> i32 { a[2] + b + mid[0] + c }
fn shared(a @ &[b, mid @ .., c]: &[i32; 4]) -> i32 { a[2] + b + mid[0] + c }
struct Field(i32);
fn owned(all @ [Field(first), ..]: [Field; 2]) -> i32 { first + all[1].0 }
struct Guard(i32);
impl Drop for Guard { fn drop(&mut self) { println!("drop {}", self.0); } }
fn discard(all @ [..]: [Guard; 2]) { println!("{}", all[0].0); }
fn main() {
    let values = [1, 2, 3, 4];
    println!("{} {} {}", sum(values), shared(&values), owned([Field(2), Field(5)]));
    discard([Guard(1), Guard(2)]);
}
""",
    "optional_mutable_split": """
fn split<'a,T>(items: &'a mut [T]) -> Option<(&'a mut T, &'a mut [T])> {
    match *items {
        [ref mut head, ref mut rest @ ..] => Some((head,rest)),
        [] => None,
    }
}
fn update(items:&mut [i32]) {
    let pending = split(items);
    match pending {
        Some((head,rest)) => {
            *head += 10;
            rest.reverse();
        }
        None => (),
    }
}
fn main() {
    update(&mut []);
    let mut one = [1];
    update(&mut one);
    let mut many = [1,2,3,4];
    update(&mut many);
    println!("{:?} {:?}",one,many);
}
""",
    "optional_slice_const_and_match": """
#[derive(Clone, PartialEq)]
struct N(u8);
const DATA: [N; 4] = [N(1), N(2), N(3), N(4)];
const OPTIONAL: Option<&[N]> = if let [_, tail @ .., _] = &DATA as &[_] { Some(tail) } else { None };
fn middle(xs:&[N]) -> Option<&[N]> {
    match xs { [_, tail @ .., _] => Some(tail), _ => None }
}
fn main() {
    assert!(OPTIONAL == middle(&DATA));
    assert!(middle(&[N(1)]).is_none());
    println!("{}", middle(&DATA).unwrap().len());
}
""",
    "optional_slice_copy": """
fn echo(view: Option<&[i32]>) -> Option<&[i32]> { view }
fn main(){
    let mut xs=[1,2,3,4];
    let view = Some(&xs as &[i32]);
    let another = echo(view);
    println!("{} {}",view.unwrap()[0],another.unwrap()[1]);
    xs[0] = 8;
    println!("{}",xs[0]);
}
""",
    "owned_temporary_rest": """
#[derive(Debug, PartialEq, Clone)]
struct N(u8);
fn promoted() -> &'static [N;2] {
    let [_, ref rest @ .., _] = &[N(1), N(2), N(3), N(4)];
    rest
}
fn main() {
    let [_, rest @ .., _] = ([N(1), N(2), N(3), N(4)]);
    let [_, again @ .., _] = ([N(1), N(2), N(3), N(4)]);
    println!("{:?} {:?} {:?}", rest, again, promoted());
}
""",
    "mutable_slice_tail": """
        fn update(v: &mut [i32]) {
            match *v {
                [ref mut head, ref mut tail @ ..] => {
                    *head += 10;
                    tail.reverse();
                }
                [] => (),
            }
        }
        fn reverse_tail(v: &mut [i32]) {
            let [_, ref mut tail @ ..] = *v else { return };
            tail.reverse();
        }
        fn main() {
            let mut a = [1, 2, 3, 4];
            update(&mut a);
            println!("{:?}", a);
            reverse_tail(&mut a);
            println!("{:?}", a);
            update(&mut []);
            reverse_tail(&mut []);
        }
    """,
    "wide_pattern": """
        fn main() {
            let xs: [u8; 1 << 20] = [42; 1 << 20];
            let [a, .., b] = xs;
            println!("{} {} {}", a, b, std::mem::size_of::<[u8; 1 << 20]>());
        }
    """,
    "large_rows": """
        fn main() {
            let mut rows: Vec<_> = (0..11).map(|n| [(n % 3) as u8; 70000]).collect();
            rows.sort();
            println!("{} {} {} {}", rows.len(), rows[0][1], rows[6][69999], rows[10][0]);
        }
    """,
    "lexicographic_sort": """
        fn main() {
            let mut rows = vec![[3i32, 2], [1, 2], [1, -2], [1, 2], [1, 0]];
            rows.sort_unstable();
            for i in 0..rows.len() { println!("{} {}", rows[i][0], rows[i][1]); }
            let mut fixed = [[0u8, 1], [0, 0]];
            fixed.sort();
            println!("{}", fixed[0][1]);
        }
    """,
    "parameter_static_text": """
        fn show<T: 'static + std::fmt::Display>(value: T) { println!("{}", value); }
        fn main() {
            let [word] = ["literal"];
            show(word);
        }
    """,
    "parameter_drop_order": """
        struct Item { id: u8 }
        impl Drop for Item {
            fn drop(&mut self) { println!("drop {}", self.id); }
        }
        fn pick([a, b, c]: [Item; 3], first: bool) -> Item {
            match first { true => a, false => c }
        }
        fn take([item]: [Item; 1]) -> Item { item }
        fn main() {
            let input = [Item { id: 1 }, Item { id: 2 }, Item { id: 3 }];
            let result = pick(input, false);
            let other = pick([Item { id: 4 }, Item { id: 5 }, Item { id: 6 }], true);
            let last = take([Item { id: 7 }]);
            println!("kept {} {} {}", result.id, other.id, last.id);
        }
    """,
    "parameter_borrows": """
        fn add([left, right]: &[i32; 2]) -> i32 { *left + *right }
        fn parts([a, tail @ ..]: [i32; 3]) -> i32 { a + add(&tail) }
        fn main() { println!("{}", parts([1, 2, 3])); }
    """,
    "slice_constants": r"""
        const RAW: &[u8] = b"a\xFF";
        const ALIAS: &[u8] = RAW;
        const N: u8 = ALIAS[1];
        const ZERO: &[u8] = b"";
        const KEY: &i32 = &42;
        fn lookup(x: &[u8], enabled: bool) -> i32 {
            match x {
                ALIAS if enabled => 1,
                b"a\xFF" => 2,
                ZERO => 3,
                [_, _] => 4,
                _ => 5,
            }
        }
        fn main() {
            let bytes: &'static [u8] = b"a\xFF";
            println!("{} {} {}", lookup(bytes, true), lookup(bytes, false), N);
            println!("{} {} {}", lookup(b"", true), lookup(b"ab", true), lookup(b"a", true));
            println!("{}", match &42 { KEY => 1, _ => 0 });
        }
    """,
    "mutable_slice_parts": """
        fn change(s: &mut [i32]) {
            if let [ref mut first, ref mut rest @ .., ref mut last] = *s {
                *first += 1;
                *last += 3;
                if rest.len() > 0 { rest[0] += 2; }
            }
            if let [ref first, _, ..] = *s {
                if let [.., ref mut last] = *s { *last += *first; }
            }
        }
        fn main() {
            let mut a = [1, 2, 3, 4];
            change(&mut a);
            let [ref x, ..] = a;
            let [_, ref mut y, ..] = a;
            *y += *x;
            println!("{:?}", a);
        }
    """,
    "mutable_array_parts": """
        fn show(items: &[&i32]) { println!("{} {}", *items[0], *items[1]); }
        fn main() {
            let mut a = [1, 2, 3];
            let [ref mut x, ..] = a;
            let [ref mut x, ref mut y, ..] = a;
            *x += 10;
            *y += 20;
            show(&[x, y]);
            match a { [ref mut z, ..] if *z > 0 => *z = 2, _ => () }
            println!("{:?}", a);
        }
    """,
    "disjoint_moves": """
        fn main() {
            let a = [(String::from("a"), String::from("b")), (String::from("c"), String::from("d"))];
            let [(x, _), ..] = a;
            let [(_, y), rest @ ..] = a;
            println!("{} {} {}", x, y, rest[0].1);
            let b = [String::from("e"), String::from("f"), String::from("g")];
            match b { [first, ..] => println!("{}", first) }
            match b { [_, ref tail @ ..] => println!("{} {}", tail[0], tail[1]) }
        }
    """,
    "aggregate_defaults": """
        #[derive(Default)] struct Marker;
        struct NoDefault;
        fn main() {
            let empty: [NoDefault; 0] = Default::default();
            let markers: [Marker; 32] = Default::default();
            let mut a: [(String, i32); 3] = Default::default();
            a[0].0.push_str("hello");
            println!("{} {} {} {} {}", empty.len(), markers.len(), a[0].0, a[1].0.len(), a[2].1);
        }
    """,
    "const_parameters": """
        const BASE: usize = 2;
        fn width<T, const N: usize>(a: &[T; N]) -> usize { N }
        fn fill<const N: usize>(x: u8) -> [u8; N] { [x; N] }
        fn main() {
            let a = fill::<{ BASE + 1 }>(7);
            let b: [u8; 4] = fill(5);
            let c: [_; 2] = fill::<_>(9);
            assert_eq!(c, [9u8; 2]);
            let d: [_; 2] = fill::<(((_)))>(8);
            assert_eq!(d, [8u8; 2]);
            println!("{} {} {} {}", width(&a), width::<u8, 4>(&b), a[2], b[3]);
        }
    """,
    "slice_branches": """
        fn edges(values: &[i32]) -> i32 {
            match values {
                [first, middle @ .., last] if first < last => *last - *first + middle.len() as i32,
                [_, ..] => -1,
                [] => 0,
            }
        }
        fn main() {
            println!("{} {} {} {}", edges(&[]), edges(&[8]), edges(&[2,3,4,8]), edges(&[9,1]));
            let a: &[i32] = &[2, 4];
            let b: &[i32] = &[2, 4, 8];
            println!("{} {} {}", a < b, a != b, b >= a);
        }
    """,
    "slice_let": """
        fn count(values: &[i32]) -> i32 {
            let [head, rest @ ..] = values else { return 0 };
            if let &[a, b] = rest { *head + a + b } else { -1 }
        }
        fn main() {
            let mut left: &[_] = &[2, 4, 6];
            while let [n, tail @ ..] = left {
                println!("{} {}", n, count(left));
                left = tail;
            }
            println!("{}", count(left));
        }
    """,
    "array_let": """
        struct Line(u8, u8, u8);
        struct Seed;
        impl From<Seed> for [u8; 2] { fn from(_: Seed) -> Self { [2, 4] } }
        impl From<Seed> for [u8; 3] { fn from(_: Seed) -> Self { [3, 6, 9] } }
        fn main() {
            let [a, b] = Seed.into();
            let [x, mut inner @ .., y] = [a, 7, 8, b];
            inner[1] += 2;
            let [_, none @ .., _] = inner;
            let Line(start, .., end) = Line(x, 0, y);
            let (.., out) = (start, end);
            println!("{} {} {} {}", start, out, inner[1], none.len());
        }
    """,
    "temporary_borrow": """
        fn main() {
            let data = &mut [0u8; {1 + 4}];
            data[0] = 9;
            println!("{} {}", data.len(), data[0]);
        }
    """,
    "associated": """
        struct Chunk;
        impl Chunk {
            const WIDTH: usize = 4;
            const BYTES: usize = Self::WIDTH * 2;
            fn bytes() -> usize { Self::BYTES }
        }
        fn main() {
            let a: [u8; Chunk::BYTES] = [3; Chunk::BYTES];
            println!("{} {} {}", Chunk::bytes(), Chunk::WIDTH, a.len());
        }
    """,
    "named_sizes": """
        static STEP: usize = 1;
        const BASE: usize = 1 + 2;
        const COUNT: usize = BASE * 2;
        const OFFSET: isize = 2;
        fn main() {
            let bare: [bool; 1 as usize];
            let a: [u8; COUNT + OFFSET as usize] = [7; STEP << 3];
            println!("{} {}", a.len(), a[7]);
        }
    """,
    "repeat_owned": """
        struct Item { id: i32 }
        impl Drop for Item {
            fn drop(&mut self) { println!("drop {}", self.id); }
        }
        fn main() {
            let empty = [Item { id: 1 }; 0];
            println!("empty {}", empty.len());
            let _ = [Item { id: 2 }; 1];
            let x = Item { id: 3 };
            let one = [x; 1];
            let _ = one;
            let boxed = [Box::new(7); 1];
            println!("{} {}", one[0].id, *boxed[0]);
        }
    """,
    "repeat_compound": """
        fn main() {
            let pair = (1, 2);
            let tuples = [pair; 4];
            let nested = [[true, false]; 3];
            let mut text = String::from("hello");
            let words = [text.as_str(); 3];
            println!("{} {} {} {}", pair.0, tuples[2].1, nested[1][0], words[2]);
            text.clear();
        }
    """,
    "repeat_once": """
        fn value() -> i32 { println!("evaluated"); 9 }
        fn main() {
            let a = [value(); 3 + 1];
            let b = [value(); 0];
            println!("{} {} {}", a.len(), a[3], b.len());
        }
    """,
    "dynamic_vector": """
        fn main() {
            let n: usize = 4;
            let x = vec![1; n + 2];
            println!("{}", x.len());
        }
    """,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    driver = parser.parse_args().driver.resolve()
    if (ROOT / ".toolchain/bin/blood").is_file():
        os.environ.setdefault("BLOOD", str(ROOT / ".toolchain/bin/blood"))
    with tempfile.TemporaryDirectory(prefix="tetanus-array-") as tmp:
        work = Path(tmp)
        for i, size in enumerate(VALID):
            source = f"fn main() {{ let arr: [i32; {size}] = [3; {size}]; }}"
            exercise(driver, work, f"constant_{i}", source)
        for i, (size, reason) in enumerate(INVALID.items()):
            prefix = "fn main() {let dynamic: usize = 1;"
            for kind, body in (("type", "let a: [u8; SIZE] = [1];"),
                               ("repeat", "let a = [1; SIZE];")):
                source = prefix + body.replace("SIZE", size) + "}"
                exercise(driver, work, f"{kind}_{i}", source, reason)
        for name, stmt in [
            ("field", "let [(again,_),..] = a;"),
            ("range", "let [prefix @ ..,_] = a;"),
            ("read", "match a { [ref first,..] => {} }"),
            ("whole", "let b = a;"),
        ]:
            source = "fn main(){let a:[(String,String);3]=Default::default(); let [(x,_),..]=a;" + stmt + "}"
            reason = "partially moved array" if name == "whole" else "moved array element"
            exercise(driver, work, "overlap_" + name, source, reason)
        for name, ty in [("length", "[i32;33]"), ("missing", "[NoDefault;2]"), ("ref", "(&i32,i32)")]:
            exercise(driver, work, "default_" + name,
                     f"struct NoDefault; fn main(){{let a:{ty}=Default::default();}}", "unsupported associated item")
        exercise(driver, work, "unordered_rows",
                 "fn main(){let mut xs=vec![[0.0f32,1.0f32]];xs.sort();}",
                 "array sort requires ordered elements")
        exercise(driver, work, "unequal", "fn main(){let a:[u8;1+2]=[1;4];}", "expected [u8; 3]")
        exercise(driver, work, "uninit", "fn main(){let a:[u8;3];let b=a;}", "use of uninitialized binding 'a'")
        exercise(driver, work, "const_index",
                 "const A:[u8;2]=[1,2];const B:u8=A[2];fn main(){}", "constant array index out of bounds")
        exercise(driver, work, "const_slice_bounds",
                 'const A:&[u8]=b"a";const B:u8=A[1];fn main(){}', "bounds")
        exercise(driver, work, "slice_pattern_on_array",
                 'const A:&[u8]=b"a";fn f(x:&[u8;1]){match x{A=>(),_=>()}}fn main(){}',
                 "expected &[u8; 1], found &[u8]")
        exercise(driver, work, "array_pattern_on_slice",
                 'const A:&[u8;1]=b"a";fn f(x:&[u8]){match x{A=>(),_=>()}}fn main(){}',
                 "expected &[u8], found &[u8; 1]")
        exercise(driver, work, "array_element_lifetime",
                 "fn keep<T: 'static>(_:T){} fn main(){let text=String::new();let [x]=[&*text];keep(x);}",
                 "does not live long enough")
        exercise(driver, work, "parameter_duplicate",
                 "fn f([x]:[u8;1], x:u8){} fn main(){}", "duplicate parameter binding")
        exercise(driver, work, "parameter_refutable",
                 "fn f([0,x]:[u8;2]){} fn main(){}", "refutable array parameter")
        exercise(driver, work, "unused_parameter_arity",
                 "fn f<T>([x]:[T;2]){} fn main(){}", "wrong number of array elements")
        exercise(driver, work, "parameter_width",
                 "fn f<const N:usize>([x,..]:[i32;N]){} fn main(){f([1,2]);}", "without a fixed length")
        exercise(driver, work, "parameter_generic_move",
                 "fn f<T>(&[x]:&[T;1]){} fn main(){f(&[2]);}", "cannot move a non-Copy")
        exercise(driver, work, "unknown_width",
                 "fn f<const N:usize>(a:[u8;N]){let [head,..]=a;} fn main(){}", "without a fixed length")
        exercise(driver, work, "width_mismatch",
                 "fn f<const N:usize>(a:[u8;N]){} fn main(){f::<2>([1u8;3]);}", "expected 2")
        exercise(driver, work, "const_type",
                 "fn f<const N:usize>(){} fn main(){f::<1u32>();}", "expected usize")
        exercise(driver, work, "borrowed_slice_tail", """
            fn update(v: &mut [i32]) {
                match *v {
                    [_, ref mut tail @ ..] => {
                        if let [ref x, ..] = *tail {
                            tail.reverse();
                            println!("{}", x);
                        }
                    }
                    [] => (),
                }
            }
            fn main() {}
        """, "slice is already borrowed")
        for name, (body, reason) in PATTERN_ERRORS.items():
            source = "fn main() { let s: &[i32] = &[1, 2]; " + body + " }"
            exercise(driver, work, name, source, reason)
        exercise(driver, work, "optional_slice_live_loan", """
fn borrow(xs: &[i32]) -> Option<&[i32]> { Some(xs) }
fn main() {
    let mut xs = [0];
    let view = borrow(&xs);
    xs[0] = 1;
    assert_eq!(view.unwrap()[0], 0);
}
""", "assignment requires a mutable")
        exercise(driver, work, "optional_slice_escapes_branch", """
fn bad<'a>(b:bool) -> Option<&'a [i32]> {
    let mut xs = [0];
    xs[0] += 1;
    if b { Some(&xs as &[i32]) } else { None }
}
fn main(){}
""", "does not live long enough")
        exercise(driver, work, "split_option_live_loan", """
fn split(items:&mut [i32])->Option<(&mut i32,&mut [i32])>{
    match *items { [ref mut x,ref mut xs @ ..]=>Some((x,xs)), []=>None }
}
fn main(){
    let mut data=[5,9];
    match split(&mut data) {
        Some((head,rest))=>{data[0]=42;*head+=1;rest.reverse();}
        None=>(),
    }
}
""", "while exclusively borrowed")
        exercise(driver, work, "split_option_static", """
fn split(items:&mut [i32])->Option<(&'static mut i32,&'static mut [i32])>{
    match *items { [ref mut x,ref mut xs @ ..]=>Some((x,xs)), []=>None }
}
fn main(){}
""", "must borrow its input slice")
        exercise(driver, work, "whole_array_parameter_moves_twice",
                 "fn f(a @ [b, ..]: [String; 2]) {} fn main() {}",
                 "cannot bind both a non-Copy array and its elements")
        exercise(driver, work, "whole_array_parameter_duplicate_name",
                 "fn f(a @ [a, ..]: [i32; 2]) {} fn main() {}", "duplicate array binding")
        exercise(driver, work, "byte_array_width",
                 "fn main() { let _ = u64::from_le_bytes([1, 2]); }",
                 "expected [u8; 8], found [u8; 2]")
        for name, source in RUNTIME.items():
            exercise(driver, work, name, source, execute=True)
    print(f"Arrays and patterns matched Rust on {len(VALID)} valid, {2 * len(INVALID) + 31 + len(PATTERN_ERRORS)} invalid "
          f"and {len(RUNTIME)} executions")


if __name__ == "__main__":
    main()
