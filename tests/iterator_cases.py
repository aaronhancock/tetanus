"""Compare iterator and callback lowering and type errors with rustc."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from textwrap import dedent

ROOT = Path(__file__).resolve().parents[1]

FACTORY = """
    fn make(mut n: i32) -> impl FnMut(i32) -> i32 {
        move |x| { n += x; n }
    }
"""

PROGRAMS = {
    "fuse_stops_polling_after_none": """
        struct Counter { polls: i32 }
        impl Iterator for Counter {
            type Item = i32;
            fn next(&mut self) -> Option<i32> {
                self.polls += 1;
                println!("poll {}", self.polls);
                if self.polls == 2 { None } else { Some(self.polls) }
            }
        }
        fn main() {
            let mut iterator: std::iter::Fuse<Counter> = Counter { polls: 0 }.fuse();
            println!("{}", iterator.next().unwrap());
            println!("{}", iterator.next().is_none());
            println!("{}", iterator.next().is_none());
        }
    """,
    "fuse_specializes_for_fused_iterator": """
        struct Exhausted { polls: i32 }
        impl Iterator for Exhausted {
            type Item = i32;
            fn next(&mut self) -> Option<i32> {
                self.polls += 1;
                println!("poll {}", self.polls);
                None
            }
        }
        impl std::iter::FusedIterator for Exhausted {}
        fn main() {
            let mut iterator = Exhausted { polls: 0 }.fuse();
            let _ = iterator.next();
            let _ = iterator.next();
        }
    """,
    "borrowed_read_bytes_in_generic_record": """
        use std::io::{self, Read};

        struct Reader<R: Read> { bytes: io::Bytes<R> }
        impl<R: Read> Reader<R> {
            fn new(reader: R) -> Self { Self { bytes: reader.bytes() } }
            fn next(&mut self) -> Option<io::Result<u8>> { self.bytes.next() }
        }
        fn main() {
            let input = [0u8, 255];
            let mut reader = Reader::new(&input[..]);
            println!("{} {}", reader.next().unwrap().unwrap(), reader.next().unwrap().unwrap());
            println!("{}", reader.next().is_none());
        }
    """,
    "owned_vector_iterator_field": """
        use std::vec as collections;

        struct Item { label: String }
        struct Rows { iter: collections::IntoIter<Item> }
        impl Rows {
            fn new(input: Vec<Item>) -> Self { Rows { iter: input.into_iter() } }
            fn front(&mut self) -> Option<Item> { self.iter.next() }
            fn back(&mut self) -> Option<Item> { self.iter.next_back() }
        }
        fn main() {
            let mut rows = Rows::new(vec![
                Item { label: "first".to_owned() },
                Item { label: "middle".to_owned() },
                Item { label: "last".to_owned() },
            ]);
            let first = rows.front().unwrap();
            let last = rows.back().unwrap();
            println!("{} {} {}", first.label, last.label, rows.iter.len());
            let middle = rows.front().unwrap();
            println!("{} {}", middle.label, rows.back().is_none());
        }
    """,
    "owned_into_iterator_collects_and_drops": """
        struct Input { n: i32 }
        struct Cursor { n: i32 }
        impl IntoIterator for Input {
            type Item = i32;
            type IntoIter = Cursor;
            fn into_iter(self) -> Cursor { Cursor { n: self.n } }
        }
        impl Iterator for Cursor {
            type Item = i32;
            fn next(&mut self) -> Option<i32> {
                println!("next {}", self.n);
                if self.n == 0 { None } else { self.n -= 1; Some(self.n) }
            }
        }
        impl Drop for Cursor {
            fn drop(&mut self) { println!("drop {}", self.n); }
        }
        fn consume(n: i32) -> Vec<i32> { Input { n }.into_iter().collect() }
        fn main() {
            println!("{:?}", consume(2));
            println!("{:?}", consume(0));
        }
    """,
    "borrowed_records_outlive_cursor": """
        struct Row { name: String }
        struct Rows { data: Vec<Row> }
        impl Rows {
            fn iter(&self) -> impl Iterator<Item = &Row> { self.data.iter() }
        }
        fn main() {
            let rows = Rows { data: vec![
                Row { name: String::from("first") },
                Row { name: String::from("second") },
                Row { name: String::from("third") },
            ] };
            let mut iter = rows.iter();
            let first = iter.next().unwrap();
            let second = iter.next().unwrap();
            for row in iter { println!("{}", row.name); }
            println!("{} {}", first.name, second.name);
        }
    """,
    "borrowed_iterator_argument": """
        struct Row { name: String }
        fn first<'a>(mut cursor: impl Iterator<Item = &'a Row>) -> &'a Row {
            cursor.next().unwrap()
        }
        fn main() {
            let rows = vec![Row { name: String::from("loan") }];
            let mut cursor = rows.iter();
            let a = cursor.next().unwrap();
            drop(cursor);
            println!("{} {}", a.name, first(rows.iter()).name);
        }
    """,
    "borrowed_opaque_item_in_mapped_record": """
        struct Row { n: i32 }
        trait Marker {}
        impl Marker for Row {}
        impl<R: Marker> Marker for &R {}
        fn first<'a>(mut cursor: impl Iterator<Item = &'a Row>) -> impl Marker + 'a {
            cursor.next().unwrap()
        }
        struct Label<'a> { text: String, marker: Box<dyn Marker + 'a> }
        impl<'a> Label<'a> {
            fn new<R: Marker + 'a>(text: &str, item: R) -> Label<'a> {
                println!("creating {}", text);
                Label { text: text.to_owned(), marker: Box::new(item) }
            }
        }
        fn main() {
            let rows = vec![Row { n: 11 }];
            let item = first(rows.iter());
            let names = ["one", "two"]
                .iter()
                .map(|&text| Label::new(text, &item))
                .map(|label| label.text)
                .collect::<Vec<_>>();
            println!("{:?}", names);
        }
    """,
    "stored_map_lazy": """
        fn lo() -> i32 { println!("lo"); 1 }
        fn hi() -> i32 { println!("hi"); 4 }
        fn emit(x: i32) -> i32 { println!("map {}", x); x * 3 }
        fn first<I: IntoIterator<Item = i32>>(it: I) {
            for x in it { println!("first {}", x); break; }
        }
        fn ignore<I: IntoIterator<Item = i32>>(_: I) { println!("ignore"); }
        fn main() {
            let mut it = (lo()..hi()).map(|x| emit(x));
            println!("made");
            println!("{:?}", it.next());
            println!("{:?}", it.next());
            drop(it);
            first((1..4).map(emit));
            ignore((1..4).map(emit));
            println!("done");
        }
    """,
    "stored_map_moves_and_collects": """
        struct Row { n: i32 }
        fn collect<I: IntoIterator<Item = Row>>(it: I) {
            let mut it = it.into_iter();
            println!("{}", it.next().unwrap().n);
            let rows = it.collect::<Vec<_>>();
            println!("{} {}", rows.len(), rows[0].n);
        }
        fn main() {
            let rows = (1..4).rev().map(|n| n * 2).map(|n| Row { n });
            collect(rows);
        }
    """,
    "stored_map_drop_order": """
        struct Item(i32);
        impl Drop for Item { fn drop(&mut self) { println!("drop {}", self.0); } }
        fn main() {
            let it = (0..4).map(|n| Item(n));
            for value in it {
                println!("{}", value.0);
                if value.0 == 1 { break; }
            }
            let it = (4..6).map(|n| Item(n));
            println!("{}", it.count());
        }
    """,
    "scan_tuple": """
        fn sequence(n: u32) -> impl Iterator<Item = u128> {
            (0..n).scan((2, 3), |pair, _| {
                *pair = (pair.1, pair.0 + pair.1);
                Some(*pair)
            }).map(&|(_, next)| next)
        }
        fn main() { println!("{:?}", sequence(110).collect::<Vec<_>>()); }
    """,
    "scan_stop": """
        fn main() {
            let mut calls = 0;
            let values = (1..9).scan(1, |state, x| {
                calls += 1;
                *state += x;
                if x == 3 { None } else { Some(*state) }
            }).collect::<Vec<_>>();
            println!("{:?} {}", values, calls);
        }
    """,
    "scan_order": """
        fn mark(x: i32) -> i32 { print!("{} ", x); x }
        fn main() {
            (mark(0)..mark(2)).scan(mark(1), |_, x| Some(mark(x)));
            let total = (mark(2)..mark(5))
                .scan(mark(6), |s, x| { *s += x; Some(*s) })
                .fold(mark(7), |a, x| a + x);
            println!("{}", total);
            for v in (mark(2)..mark(4)).scan(mark(8), |s, x| { *s += x; Some(*s) }) {
                print!("{} ", v);
            }
        }
    """,
    "discard_nested": """
        fn main() {
            let x = 1;
            || || || { println!("not called"); x };
            println!("{}", x);
        }
    """,
    "factory_arguments": FACTORY + """
        fn twice<F: FnMut(i32) -> i32>(mut f: F) -> i32 { f(1) + f(2) }
        fn send<T: Send>(_: T) {}
        fn main() {
            let c = make(3);
            send(c);
            let n = make(2)(3);
            println!("{} {}", n, twice(make(3)));
        }
    """,
    "forward_mut": """
        fn start<F: FnMut() -> i32>(mut f: F) -> F { f(); f }
        fn main() {
            let mut x = 7;
            let mut c = start(|| { x += 1; x });
            println!("{}", c());
            println!("{}", x);
        }
    """,
    "forward_once_copy": """
        fn wrap<F: FnOnce() -> i32>(f: F) -> F { f }
        fn main() {
            let mut x = 7;
            let c = wrap(move || { x += 1; x });
            println!("{} {}", c(), c());
        }
    """,
    "cast_dyn_argument": """
        use std::hint::black_box as opaque;
        trait A { fn value(&self) -> i32; }
        impl A for i32 { fn value(&self) -> i32 { *self } }
        fn read(x: &dyn A) -> i32 { x.value() }
        fn main() {
            let f = opaque(read as fn(&dyn A) -> i32);
            let mut n = 2;
            let x = core::hint::black_box({ n += 1; n });
            println!("{} {}", f(&x), n);
        }
    """,
    "cast_into_callback": """
        fn next() -> impl Into<fn(i32) -> i32> { (move |x| x + 1) as fn(i32) -> i32 }
        fn main() {
            let f: fn(i32) -> i32 = next().into();
            println!("{} {}", f(4), next().into()(7));
        }
    """,
    "discard_hint": """
        use std::hint;
        struct Item(i32);
        impl Drop for Item { fn drop(&mut self) { println!("{}", self.0); } }
        fn main() {
            let a = Item(1);
            let b = Item(2);
            let _ = a;
            hint::black_box(b);
            let _ = hint::black_box(Item(3));
            drop(hint::black_box(Item(4)));
            println!("end");
        }
    """,
    "inspect_lazy": """
        fn source() -> Option<i32> { println!("source"); Some(7) }
        fn main() {
            let unused = source().into_iter().inspect(|_| println!("never"));
            let mut seen = 0;
            let first = (1..5).inspect(|n| seen += *n).filter(|n| *n > 2).next();
            println!("{:?} {}", first, seen);
        }
    """,
    "inspect_remaining": """
        fn main() {
            let values = vec![2, 3, 4];
            let mut it = values.into_iter();
            it.next();
            let mut seen = 0;
            let sum = it.inspect(|&x| seen += x).map(|x| x * 2).sum::<i32>();
            println!("{} {}", seen, sum);
            for x in (1..4).inspect(|_| seen += 1) {
                println!("{}", x);
                if x == 2 { break; }
            }
            println!("{}", seen);
        }
    """,
    "inspect_shared": """
        fn main() {
            let values = vec![2, 3, 4];
            let found = values.iter().inspect(|x| println!("{}", **x)).copied().find(|x| *x == 3);
            println!("{:?} {:?}", found, values);
        }
    """,
    "forward_shared_items": """
        fn values<'a>(data: &'a [usize]) -> impl Iterator<Item=usize> + 'a {
            data.iter().map(|x| x).map(|x| *x)
        }
        fn main() {
            let a = [1usize, 4, 7];
            for x in values(&a) { println!("{}", x); }
            let total: usize = a.iter().map(|x| x).map(|y| y).copied().sum();
            println!("{}", total);
        }
    """,
    "flat_map_owned": """
        fn pair(x: i32) -> impl Iterator<Item=i32> {
            Some(x).into_iter().flat_map(|n| vec![n, n+1])
        }
        fn main() {
            let mut it = 1..4;
            it.next();
            let a: Vec<_> = it.flat_map(|n| 0..n).collect();
            let b: Vec<_> = (1..4).flat_map(pair).collect();
            let sum = (1..4).flat_map(|x| [x, x+1]).flat_map(|n| Some(n)).sum::<i32>();
            println!("{:?} {:?} {}", a, b, sum);
        }
    """,
    "flat_map_short_circuit": """
        fn main() {
            let _ = Some(1).into_iter().flat_map(|x| vec![1/(x-1)]);
            let a = (1..4).flat_map(|x| (0..4).map(move |y| 12/(2-y)+x)).next();
            let b = (1..4).flat_map(|x| Some(x).into_iter().flat_map(|y| vec![y,y+1]))
                .find(|v| *v > 2);
            println!("{:?} {:?}", a, b);
            for x in (1..4).flat_map(|n| vec![n,n+10]) {
                if x > 10 { break; }
                println!("{}", x);
            }
        }
    """,
    "labeled_blocks": """
        fn pick(n: u8) -> i32 {
            'answer: {
                if n == 0 { break 'answer 10; }
                'inner: {
                    if n == 1 { break 'inner; }
                    loop { break 'answer 30; }
                }
                20
            }
        }
        fn main() {
            let mut count = 0;
            'outer: loop {
                count += 1;
                'check: {
                    if count < 3 { continue 'outer; }
                    break 'check;
                }
                break;
            }
            let owned = 'text: { break 'text String::from("done"); };
            println!("{} {} {} {} {}", pick(0), pick(1), pick(2), count, owned);
        }
    """,
    "block_guards": """
        fn select(n: u8) -> i32 {
            let mut calls = 0;
            let result = 'answer: {
                match n {
                    0 => break 'answer 4,
                    v if { calls += 1; if v == 2 { break 'answer 5; } v == 1 } => 6,
                    v if { calls += 1; v == 3 } => 7,
                    _ => 8,
                }
            };
            println!("{} {}", result, calls);
            result
        }
        fn main() { for n in 0u8..5 { select(n); } }
    """,
    "one_item": """
        use std::iter::once as single;
        fn main() {
            let mut calls = 0;
            let mut it = single({ calls += 1; calls });
            println!("{} {} {}", calls, it.next().unwrap(), it.next().is_none());
            let v = core::iter::once({ calls += 1; calls }).next().unwrap();
            println!("{} {}", calls, v);
            for n in std::iter::once(1).map(|x| x + 1) { println!("{}", n); }
        }
    """,
    "one_borrow": """
        use std::iter::once;
        struct Field { n: i32 }
        impl Field {
            fn values(&self) -> impl Iterator<Item = &i32> { once(&self.n) }
        }
        fn main() {
            let mut field = Field { n: 7 };
            let mut it = field.values();
            println!("{}", it.next().unwrap());
            drop(it);
            field.n = 8;
            for &n in field.values() { println!("{}", n); }
        }
    """,
    "optional_sequence": """
        fn take(v: &mut Option<Vec<i32>>) -> Option<impl Iterator<Item = i32>> {
            v.take().map_or(None, |items| Some(items.into_iter()))
        }
        fn main() {
            let mut input = Some(vec![4, 9]);
            let mut values = take(&mut input).unwrap();
            println!("{} {} {}", values.next().unwrap(), values.next().unwrap(), input.is_none());
            println!("{}", take(&mut input).is_none());
        }
    """,
    "choice_into_iter": """
        fn main() {
            let x = Some(7);
            let mut it = x.into_iter();
            println!("{} {} {}", it.next().unwrap(), it.next().is_none(), x.unwrap());
            let ok: Result<i32, i32> = Ok(6);
            println!("{}", ok.into_iter().next().unwrap());
            let err: Result<i32, i32> = Err(2);
            println!("{} {}", err.into_iter().count(), None::<i32>.into_iter().next().is_none());
            let total = std::iter::once(4).map(|n| n * 2).sum::<i32>();
            println!("{}", total);
        }
    """,
    "returned_pointer": """
        struct Item(i32);
        fn number()->fn(Item)->i32{|x|x.0}
        fn plus(n:i32)->i32{n+1}
        fn get()->fn(i32)->i32{plus}
        fn double()->fn(i32)->i32{return |x|x*2;}
        fn main(){
            let f=get();
            println!("{} {} {}",f(2),double()(5),number()(Item(6)));
        }
    """,
    "pointer_fields": """
        struct Pair(fn(i32)->i32,fn(i32)->i32);
        struct Handler{invoke:fn(i32)->i32}
        fn plus(n:i32)->i32{n+1}
        fn main(){
            let pair=Pair(plus,|x|x*2);
            let h=Handler{invoke:plus};
            println!("{} {} {}",(pair.0)(4),(pair.1)(4),(h.invoke)(4));
        }
    """,
    "fold_order": """
        fn source()->Vec<i32>{println!("source");vec![1,2,3]}
        fn seed()->i32{println!("seed");4}
        fn add(a:i32,b:i32)->i32{a+b}
        fn main(){
            println!("{}",source().into_iter().fold(seed(),|n,v|n*10+v));
            println!("{}",(1..=4).fold(0,add));
            println!("{}",(2..2).fold(seed(),add));
            let mut it=1..5;
            it.next();
            println!("{}",it.fold(0,add));
        }
    """,
    "fold_capture": """
        fn main(){
            let mut calls=0;
            let v=vec![1,2,3];
            let x=v.iter().filter(|n|**n>1).fold(0,|a,&b|{calls+=1;a+b});
            let s=v.iter().fold(String::new(),|mut s,_|{s.push_str("a");s});
            println!("{} {} {} {}",x,calls,s,v.len());
        }
    """,
    "pointer_result_loans": """
        fn id(x:&i32)->&i32{x}
        fn apply(f:fn(&i32)->&i32,x:&i32)->&i32{f(x)}
        fn first<'a>(x:&'a i32,_:&i32)->&'a i32{x}
        fn main(){
            let n=3;
            let f:for<'a,'b> fn(&'a i32,&'b i32)->&'a i32=first;
            let r=f(&n,&7);
            println!("{} {} {}", *r, *apply(id,&n), *apply(|x|x,&n));
        }
    """,
    "pointer_shortening": """
        fn global(_: &i32)->&'static i32{&42}
        fn main(){
            let f:fn(&i32)->&'static i32=global;
            let g:fn(&i32)->&i32=f;
            let n=5;
            let a:&'static i32=f(&n);
            let h:fn(&'static i32)->&'static i32=|x|x;
            let r=h(&6);
            println!("{} {} {}",a,g(&n),r);
        }
    """,
    "disjoint_pattern_captures": """
        struct Pair { left: i32, right: i32 }
        fn main() {
            let mut pair = (3, 4);
            let mut a = || { let (ref mut x, _) = pair; *x += 2; };
            let mut b = || { match pair { (_, ref mut y @ _) => *y *= 3 } };
            a();
            b();
            a();
            println!("{} {}", pair.0, pair.1);

            let mut data = Pair { left: 7, right: 8 };
            let mut edit = || {
                match data { Pair { left: ref mut x, right: _ } => *x += 2 }
            };
            data.right = 1;
            edit();
            println!("{} {}", data.left, data.right);
        }
    """,
    "restore_option": """
        fn replace(mut value: Option<String>) {
            match value {
                Some(s) => { value = Some(s.to_string()); }
                None => {}
            }
            println!("{}", value.unwrap_or(String::from("empty")));
        }
        fn main() {
            replace(Some(String::from("text")));
            replace(None);
            let mut item = Some(Box::new(8));
            let take = move || {
                match item {
                    Some(n) => { item = Some(n); }
                    None => {}
                }
                item.unwrap()
            };
            println!("{}", *take());
        }
    """,
    "outer_value_jumps": """
        fn select(input: Option<i32>) -> i32 {
            'out: loop {
                let mut v = input;
                while let Some(n) = v.take() { break 'out n; }
                break 9;
            }
        }
        fn main() {
            let mut n = 0;
            'outer: loop {
                n += 1;
                let x: i32 = loop {
                    match n {
                        1 => continue 'outer,
                        2 => break 8,
                        _ => break 'outer,
                    }
                };
                println!("{}", x);
            }
            let s = 'answer: loop { loop { break 'answer String::from("ok"); } };
            println!("{} {} {} {}", s, n, select(Some(5)), select(None));
            loop { break 3; };
        }
    """,
    "loop_write_only": """
        fn main() {
            let mut x: i32;
            let mut n = 0;
            while n < 3 { x = { n += 1; n }; }
            let mut total = 0u64;
            for item in Vec::new() { total += &item; }
            println!("{} {}", n, total);
        }
    """,
    "nested_loop_result": """
        fn answer() -> u8 { loop { break 7; } }
        fn main() {
            let n: u64 = loop { loop { break; } break 12; };
            println!("{} {}", answer(), n);
            for ref mut a in std::iter::once(1) {
                *a += 2;
                println!("{}", *a);
            }
        }
    """,
    "resume_map": """
        use std::collections::HashMap;
        fn main() {
            let mut h = HashMap::new();
            let pairs = [(1, 10), (2, 20), (3, 30)];
            for &(k, v) in &pairs { h.insert(k, v); }
            let mut it = h.iter();
            let mut sum = 0;
            let mut count = 0;
            for (&k, &v) in it.by_ref() {
                sum += k + v;
                count += 1;
                if count == 1 { continue; }
                break;
            }
            for (&k, &v) in it { sum += k + v; }
            h.insert(4, 40);
            println!("{} {} {}", sum, count, h.len());
        }
    """,
    "unsafe_closure_body": """
        unsafe fn value() -> i32 { 7 }
        fn main() {
            let g = || unsafe { value() };
            let table = [g, || 1];
            let v = table[0]();
            println!("{} {}", v, g());
        }
    """,
    "select_function": """
        fn sum(a:i32, b:i32)->i32 { a+b }
        fn next(n:&mut i32)->i32 { *n+=1; *n }
        fn main(){
            let mut n=0;
            let chosen = match next(&mut n) {
                1 => |a,b| a*10+b,
                _ => sum,
            };
            let x=chosen(next(&mut n), next(&mut n));
            let table=[sum, |a,b| a-b];
            let y=table[(next(&mut n)%2) as usize](x,5);
            println!("{} {} {}",x,y,n);
        }
    """,
    "typed_functions": """
        fn twice(n:i32)->i32 { n*2 }
        fn main(){
            let a:fn(i32)->i32 = match false { true=>twice, false=>|v|v+1 };
            let b:[fn(i32)->i32;2] = [|v|v-1,twice];
            println!("{} {} {}",a(3),b[0](4),b[1](5));
        }
    """,
    "unsafe_choice": """
        unsafe fn inc(n:i32)->i32 { n+1 }
        fn main(){
            let functions = [|n|n-1,inc];
            for f in &functions { println!("{}", unsafe { f(9) }); }
        }
    """,
    "discard_grouped_closure": """
        fn main(){
            let mut n = 0;
            let _ = (|| { n += 1; });
            println!("{}", n);
        }
    """,
    "for_each_remaining": """
        fn values() -> impl Iterator<Item=i32> { (1..4).map(|x| x*2) }
        fn main() {
            let mut it = values();
            println!("{:?}", it.next());
            it.for_each(|x| println!("{}", x));
            let mut r = 1..4;
            println!("{:?}", r.next());
            r.for_each(|x| println!("{}", x));
            let mut items = vec![];
            (0..3).for_each(|x| match Ok(x) as Result<_, ()> {
                Ok(n) => items.push(n),
                Err(()) => (),
            });
            println!("{:?}", items);
        }
    """,
    "for_each_captures": """
        fn report(n: i32) { println!("{}", n); }
        fn main() {
            let mut total = 0;
            (1..5).map(|x| x * 2).for_each(|x| total += x);
            println!("{}", total);
            (1..4).for_each(move |x| { total += x; println!("{}", total); });
            println!("{}", total);
            let numbers = vec![2, 3, 4];
            let update = |n: &i32| total += *n;
            numbers.iter().for_each(update);
            println!("{}", total);
            let range = 1..4;
            range.for_each(report);
            (1..1).for_each(|_| panic!());
        }
    """,
    "empty_and_boxed_iterator": """
        fn empty() -> impl Iterator<Item = [(); { |x: u32| x; 4 }]> {
            std::iter::empty()
        }
        fn boxed() -> Box<dyn Iterator<Item=i32>> {
            Box::new(vec![1,2].into_iter().chain(vec![3,4]))
        }
        fn main() {
            for _item in empty() { panic!() }
            for x in boxed() { println!("{}", x); }
        }
    """,
    "length_closure": """
        fn values() -> [i32; { unsafe { || { later() } }; 2 }] { [3,4] }
        unsafe fn later() { panic!() }
        fn main() { println!("{}", values().len()); }
    """,
    "generic_custom_iterator": """
        struct Repeat<T>{value:T,left:usize}
        impl<T:Copy> Iterator for Repeat<T>{
            type Item=T;
            fn next(&mut self)->Option<T>{
                if self.left==0 {None} else {self.left-=1;Some(self.value)}
            }
        }
        impl<T:Copy> DoubleEndedIterator for Repeat<T> {
            fn next_back(&mut self)->Option<T>{self.next()}
        }
        impl<T:Copy> ExactSizeIterator for Repeat<T>{}
        impl<T:Copy> std::iter::FusedIterator for Repeat<T>{}
        struct Times<T>(T);
        impl<T:Copy> IntoIterator for Times<T>{
            type Item=T;
            type IntoIter=Repeat<T>;
            fn into_iter(self)->Self::IntoIter{Repeat{value:self.0,left:2}}
        }
        fn main(){
            for x in Times(9i32){println!("{}",x);}
            let mut it=Repeat{value:4i32,left:3};
            println!("{}",it.next_back().unwrap());
            for x in it {println!("{}",x);}
            for x in (Repeat{value:5u32,left:4}).skip(1).take(2) {println!("{}",x);}
        }
    """,
    "borrowed_iterator_argument": """
        fn static_count<I: Iterator<Item=&'static i32>>(it:I)->usize { it.count() }
        trait Count {
            fn count_units<'a, I: Iterator<Item=&'a ()>>(&self, it:I)->usize {
                let selected = it.filter(|_| true);
                selected.count()
            }
        }
        struct Counter;
        impl Count for Counter {}
        fn main() {
            let xs = vec![(), (), ()];
            println!("{} {}", Counter.count_units(xs.iter()), xs.len());
        }
    """,
    "owned_iterator_argument": """
        fn total<I: Iterator<Item=i32>>(it:I)->i32 {
            let twice = it.map(|n| n * 2);
            twice.sum()
        }
        fn main() {
            let v = vec![2, 4, 7];
            println!("{}", total(v.into_iter()));
        }
    """,
    "custom_collection": """
use std::iter::FromIterator;
struct Total(i32);
impl Extend<i32> for Total {
    fn extend<I: IntoIterator<Item=i32>>(&mut self, xs:I) { for x in xs { self.0 += x; } }
}
impl FromIterator<i32> for Total {
    fn from_iter<I: IntoIterator<Item=i32>>(xs:I) -> Self {
        let mut out = Total(0);
        out.extend(xs);
        out
    }
}
fn main() {
    let mut v:Total = (1..5).map(|x|x*2).collect();
    v.extend([2,3]);
    let w = Total::from_iter([3,4]);
    println!("{} {}",v.0,w.0);
}
""",
    "repeat": """
        use core::iter::repeat;
        fn main() {
            let mut xs: Vec<i32> = repeat(7).take(2).collect();
            xs.extend(repeat(8).take(xs.len()));
            let ys = std::iter::repeat(1u32).take(0).collect::<Vec<_>>();
            println!("{xs:?} {ys:?}");
        }
    """,
    "mapped_strings": """
        fn main() {
            let numbers = vec![-73, 0, 2048];
            let strings: Vec<String> = numbers.iter().map(|i| i.to_string()).collect();
            let empty: Vec<i32> = Vec::new();
            let none = empty.iter().map(|i| i.to_string()).collect::<Vec<String>>();
            println!("{numbers:?} {strings:?} {none:?}");
            let labels: Vec<_> = numbers.iter().map(|i| format!("id={i}")).collect();
            println!("{}", labels.join(" / "));
        }
    """,
    "string_ownership": """
        fn main() {
            let tag = String::from("café");
            let names: Vec<String> = (0..3).map(|_| tag.clone()).collect();
            let clones: Vec<String> = names.iter().cloned().collect();
            let filtered: Vec<String> = names.iter().map(|s| s.to_string())
                .filter(|s| s.len() > 2).collect();
            let owned: Vec<String> = clones.into_iter().map(|s| s).collect();
            println!("{tag} {names:?} {filtered:?} {owned:?}");
        }
    """,
    "selected_strings": """
        fn main() {
            let values = vec![1, 22, 333];
            let selected = values.iter().map(|x| x.to_string()).find(|s| s.len() > 1);
            let words: Vec<String> = values.iter().map(|x| x.to_string()).collect();
            let first = words.iter().next().cloned();
            let later = words.iter().find(|&s| s.len() == 3).cloned();
            println!("{selected:?} {first:?} {later:?} {words:?}");
        }
    """,
    "generic_pointer": """
        fn add_one(n: i32) -> i32 { n + 1 }
        fn identity<T>(x: T) -> T { x }
        fn apply<T>(op: fn(T) -> T, x: T) -> T { op(x) }
        fn main() {
            println!("{} {}", apply(add_one, 7), apply::<i32>(identity, 9));
        }
    """,
    "function_pointer": """
        fn add_one(n: i32) -> i32 { n + 1 }
        fn twice(f: fn(i32) -> i32, value: i32) -> i32 { f(value) + f(value) }
        fn apply(x: i32, f: fn(i32) -> i32) -> i32 { f(x) }
        fn main() {
            let direct = twice(add_one, 5);
            let local = |x: i32| x * 3;
            println!("{} {} {}", direct, twice(local, 3), apply(9, |y| y - 1));
        }
    """,
    "pointer_pipeline": """
        fn make() -> i32 { 6 }
        fn show(n: i32) { println!("{}", n); }
        fn pipe<T>(source: fn() -> T, sink: fn(T)) { sink(source()); }
        fn compose(f: fn(i32)->i32, g: fn(i32)->i32, x:i32)->i32 { g(f(x)) }
        fn main() {
            let source: fn() -> i32 = make;
            let sink: fn(value: i32) = show;
            pipe(source, sink);
            let f: fn(i32)->i32 = |x| x+1;
            let g: fn(i32)->i32 = |x| x*2;
            println!("{} {} {}", compose(f,g,4), compose(g,f,4), compose(f,f,4));
        }
    """,
    "function_pointer_arguments": """
        fn add(x: i32, y: i32) -> i32 { x + y }
        fn input() -> i32 { println!("input"); 4 }
        fn supply() -> i32 { 7 }
        fn calculate(f: fn(i32, i32) -> i32, n: i32) -> i32 { f(n, n) }
        fn repeat(f: fn() -> i32) -> i32 { f() * 2 }
        fn main() { println!("{} {}", calculate(add, input()), repeat(supply)); }
    """,
    "reverse": """
        fn main() {
            for n in (1..4).rev() { println!("{n}!"); }
            for n in (0u8..=0).rev() { println!("{n}"); }
            for n in (254u8..=255).rev() { println!("{n}"); }
            for n in (-128i8..=-126).rev() { println!("{n}"); }
            for n in (5..2).rev() { println!("unexpected {n}"); }
            for n in (4..=2).rev() { println!("unexpected {n}"); }
            let nums: Vec<i32> = (0..=6).rev().filter(|n| *n % 2 == 0).collect();
            println!("{nums:?}");
        }
    """,
    "range_cursor": """
        fn main() {
            let bounds = 0..5;
            let mut countdown = bounds.rev();
            println!("{:?}", countdown.next());
            for n in countdown {
                if n == 2 { continue; }
                println!("{n}");
            }
            let mut range = 3..6;
            println!("{:?}", range.next());
            for n in range { println!("{n}"); }
        }
    """,
    "stored_iterator": """
        fn main() {
            let values = vec![11, 12, 13];
            let mut it = values.iter();
            println!("{:?}", it.next());
            for n in it { println!("Got: {n}"); }
            let second = values.iter();
            for &n in second { println!("{}", n * 2); }
            for value in values.iter() { println!("{value}"); }
            let mut owned = values.into_iter();
            println!("{:?}", owned.next());
            for n in owned { println!("{n}"); }
        }
    """,
    "discarded_map": """
        fn never(n: &i32) -> i32 { println!("unexpected {n}"); *n }
        fn main() {
            let numbers = vec![1, 2, 3];
            numbers.iter().map(|x| x + 1);
            numbers.iter().map(never);
            println!("{numbers:?}");
        }
    """,
    "named_map": """
        fn square(n: i32) -> i32 { n * n }
        fn double(n: &i32) -> i32 { *n * 2 }
        fn identity<T>(item: T) -> T { item }
        fn main() {
            let values = vec![2, 3, 4];
            let doubled: Vec<i32> = values.iter().map(double).collect();
            let squares: Vec<i32> = (1..5).rev().map(square).map(identity).collect();
            let strings: Vec<String> = values.iter().map(ToString::to_string).collect();
            println!("{doubled:?} {squares:?} {strings:?}");
        }
    """,
    "remaining_items": """
        fn twice(n: &i32) -> i32 { *n * 2 }
        fn main() {
            let values = vec![2, 4, 6];
            let mut it = values.iter();
            println!("{:?}", it.next());
            let doubled: Vec<i32> = it.map(twice).collect();
            let range = 2..6;
            let sum: i32 = range.map(|n| n + 1).sum();
            let borrowed = values.iter();
            for n in borrowed.map(twice) { println!("{n}"); }
            println!("{doubled:?} {sum}");
        }
    """,
    "variant_map": """
        fn main() {
            #[derive(Debug)]
            enum Status { Value(u32), Stop }
            let statuses: Vec<Status> = (0u32..4).map(Status::Value).collect();
            println!("{statuses:?}");
        }
    """,
    "callback_order": """
        fn visit(x: i32) -> i32 { println!("visit {x}"); x + 10 }
        fn start() -> i32 { println!("start"); 0 }
        fn end() -> i32 { println!("end"); 5 }
        fn main() {
            (start()..end()).map(visit);
            for n in (start()..end()).rev().map(visit) {
                if n == 13 { continue; }
                if n == 11 { break; }
                println!("yield {n}");
            }
            let values = vec![0, 1, 2, 3];
            for &n in values.iter().filter(|&&x| x > 1) { println!("{}", n); }
        }
    """,
}

REJECTED = {
    "borrowed_read_bytes_cannot_escape": """
        use std::io::{self, Read};
        fn invalid<'a>(_input: &'a [u8]) -> io::Bytes<&'a [u8]> {
            let local = [1u8];
            let borrowed = &local[..];
            borrowed.bytes()
        }
        fn main() {}
    """,
    "borrowed_cursor_escapes": """
        struct Row { n: i32 }
        fn bad() -> impl Iterator<Item = &'static Row> {
            let rows = vec![Row { n: 1 }];
            rows.iter()
        }
        fn main() {}
    """,
    "borrowed_record_prevents_mutation": """
        struct Row { n: i32 }
        fn main() {
            let mut rows = vec![Row { n: 1 }];
            let mut iter = rows.iter();
            let row = iter.next().unwrap();
            drop(iter);
            rows.push(Row { n: 2 });
            println!("{}", row.n);
        }
    """,
    "borrowed_cursor_use_after_move": """
        struct Row { n: i32 }
        fn main() {
            let rows = vec![Row { n: 1 }];
            let mut iter = rows.iter();
            let moved = iter;
            println!("{}", moved.count());
            let _ = iter.next();
        }
    """,
    "stored_map_used_after_drop": """
        fn main() { let mut it = (0..3).map(|n| n); drop(it); let _ = it.next(); }
    """,
    "stored_map_immutable_next": """
        fn main() { let it = (0..3).map(|n| n); let _ = it.next(); }
    """,
    "stored_map_wrong_item": """
        fn take<I: IntoIterator<Item = u64>>(_: I) {}
        fn main() { take((0i32..3).map(|n| n)); }
    """,
    "stored_map_wrong_callback_type": """
        fn main() { let it = (0..3).map(|_: bool| 1); drop(it); }
    """,
    "scan_result": "fn main() { (1..3).scan(0, |s, x| *s + x).count(); }",
    "scan_parameter": "fn main() { (1..3).scan(0, |s: i32, x| Some(s + x)).count(); }",
    "scan_borrow": "fn main() { (1..3).scan(0, |s, _| Some(s)).count(); }",
    "discard_nested_unknown": "fn main(){|| || || missing;}",
    "discard_nested_mutation": "fn main(){let mut x=1; || || {x+=1;};}",
    "factory_immutable": FACTORY + "fn main(){let f=make(0); f(1);}",
    "factory_moved": FACTORY + "fn send<T: Send>(_:T){} fn main(){let f=make(2); send(f); send(f);}",
    "factory_shared": FACTORY + "fn take<F: Fn(i32)->i32>(f:F){} fn main(){take(make(0));}",
    "factory_wrong_result": """
        fn bad() -> impl Fn() -> i32 { move || true }
        fn send<T: Send>(_: T) {}
        fn main() { send(bad()); }
    """,
    "non_send_capture": """
        use std::rc::Rc;
        fn make() -> impl Fn() -> i32 { let x=Rc::new(1); move || *x }
        fn send<T: Send>(_: T) {}
        fn main() { send(make()); }
    """,
    "forward_borrow": """
        fn wrap<F: Fn() -> i32>(f: F) -> F { f }
        fn main() { let mut x=1; let c=wrap(|| x); x=2; println!("{}", c()); }
    """,
    "forward_consumed": """
        fn start<F: FnOnce() -> i32>(f: F) -> F { f(); f }
        fn main() { let c=start(|| 3); println!("{}", c()); }
    """,
    "capture_cast": "fn main(){let a=1;let f=(|x|x+a) as fn(i32)->i32;}",
    "cast_static": "fn f(x:&'static i32)->i32{*x} fn main(){let p=f as fn(&i32)->i32;}",
    "wrong_opaque_pointer": "fn f()->impl Into<fn(i32)->bool>{(|x|x+1) as fn(i32)->i32} fn main(){}",
    "opaque_pointer_move": ("fn f()->impl Into<fn(i32)->i32>{(|x|x+1) as fn(i32)->i32} "
                            "fn main(){let p=f();p.into()(1);p.into()(2);}"),
    "hint_move": 'fn main(){let s=String::new();let x=std::hint::black_box(s);println!("{}",s);}',
    "hint_wrong_type": "fn main(){std::hint::black_box::<bool>(1);}",
    "inspect_result": "fn main(){ (1..4).inspect(|x| *x).count(); }",
    "inspect_parameter": "fn main(){ (1..4).inspect(|x: i32| {}).count(); }",
    "inspect_alias": "fn main(){ let mut v=vec![1,2]; v.iter().inspect(|_|v.push(2)).count(); }",
    "inspect_then_map": "fn main(){ let mut n=0; (1..4).inspect(|_|n+=1).map(|_|n).count(); }",
    "map_then_inspect": "fn main(){ let mut n=0; (1..4).map(|_|n).inspect(|_|n+=1).count(); }",
    "inspect_twice": "fn main(){ let mut n=0; (1..4).inspect(|_|n+=1).inspect(|_|n+=2).count(); }",
    "inspect_loop": "fn main(){ let mut n=0; for x in (1..4).inspect(|_|n+=1){let y=n;} }",
    "flat_map_borrow": """
        fn main(){let _=(1..4).flat_map(|x| (0..4).map(|y| x+y)).next();}
    """,
    "flat_map_scalar": "fn main(){let _ = (1..4).flat_map(|x| x).count();}",
    "flat_map_capture": "fn main(){let v=vec![1,2];let _=(1..4).flat_map(|_|v).count();}",
    "map_local_escape": """
        fn bad() -> impl Iterator<Item=&'static i32> {
            let a = [3,2];
            a.iter().map(|x| x)
        }
        fn main() {}
    """,
    "map_local_reference": """
        fn main(){let a=vec![1,2];let _=a.into_iter().map(|x| &x).copied().sum::<i32>();}
    """,
    "block_unlabeled_break": "fn main(){'a:{break;}}",
    "block_cross_continue": "fn main(){loop{'a:{continue;}break;}}",
    "block_target_continue": "fn main(){'a:{continue 'a;}}",
    "block_tail_type": "fn main(){let x='a:{break 'a 1;false};}",
    "block_escape": "fn main(){let r='a:{let x=3;break 'a &x;};println!(\"{}\",r);}",
    "block_loan": "fn main(){let mut x=3;let r='a:{break 'a &x;};x=4;println!(\"{}\",r);}",
    "opaque_iterator_drop": """
        struct Field { n: i32 }
        impl Field {
            fn values(&self) -> impl Iterator<Item = &i32> { std::iter::once(&self.n) }
        }
        fn main() {
            let mut field = Field { n: 7 };
            let mut it = field.values();
            println!("{}", it.next().unwrap());
            field.n = 8;
        }
    """,
    "once_live": """use std::iter::once;fn main(){let mut x=1;let mut it=once(&x);x=2;println!("{}",it.next().unwrap());}""",
    "once_receiver": """struct Foo{x:i32} impl Foo{fn inside(&self)->impl Iterator<Item=&i32>{std::iter::once(&self.x)}} fn main(){let mut a=Foo{x:3};let mut it=a.inside();a.x=4;println!("{}",it.next().unwrap());}""",
    "once_next_loan": """use std::iter::once;fn main(){let mut x=1;let mut it=once(&x);let v=it.next().unwrap();x=2;println!("{}",v);}""",
    "once_local_return": """fn foo<'a>()->impl Iterator<Item=&'a i32>{let x=3;std::iter::once(&x)}fn main(){}""",
    "once_collect_loan": """use std::iter::once;fn main(){let mut x=1;let v=once(&x).collect::<Vec<_>>();x=2;println!("{}",v[0]);}""",
    "once_immutable": """fn main(){let it=std::iter::once(3);let x=it.next();}""",
    "once_static": """fn bad<'a>(x:&'a i32)->impl Iterator<Item=&'static i32>{std::iter::once(x)} fn main(){}""",
    "once_stored_loop": """fn main(){let mut x=1;let it=std::iter::once(&x);for n in it{x=2;println!("{}",n);}}""",
    "once_direct_loop": """fn main(){let mut x=1;for n in std::iter::once(&x){x=2;println!("{}",n);}}""",
    "returned_capture": "fn get(x:i32)->fn(i32)->i32{move |n|n+x}fn main(){}",
    "pointer_field_output": "struct S(fn(i32)->i32);fn main(){let s=S(|x|x==1);}",
    "pointer_field_static": "struct S(fn(&i32));fn only(x:&'static i32){}fn main(){let s=S(only);}",
    "pointer_field_unknown": "struct S(fn(Unknown));fn main(){}",
    "fold_alias": "fn main(){let mut v=vec![1];let n=v.iter().fold(0,|a,&b|{v.push(b);a+b});}",
    "fold_arity": "fn main(){let n=(1..5).fold(0,|a|a);}",
    "fold_result": "fn main(){let n=(1..5).fold(0,|a,b|a==b);}",
    "copied_string": "fn main(){let s=String::new();let o=Some(&s);let bad=o.copied();}",
    "fallback_escape": """
        fn bad<'a,'b>(v:Vec<&'a i32>,w:Vec<&'b i32>)->Option<&'a i32>{
            v.get(0).cloned().or_else(||w.get(0).cloned())
        }
        fn main(){}
    """,
    "pointer_return_static": "fn id(x:&i32)->&i32{x} fn main(){let f:fn(&i32)->&'static i32=id;}",
    "pointer_closure_static": "fn main(){let f:fn(&i32)->&'static i32=|x|x;}",
    "pointer_undeclared_alias": "type Bad=fn()->&'a i32; fn main(){}",
    "pointer_ambiguous": "fn f(_:fn(&i32,&i32)->&i32){} fn main(){}",
    "pointer_wrong_source": """
        fn first<'a>(a:&'a i32,_:&i32)->&'a i32{a}
        fn main(){let f:for<'a,'b> fn(&'a i32,&'b i32)->&'b i32=first;}
    """,
    "pointer_shortened_escape": """
        fn global(_:&i32)->&'static i32{&12}
        fn main(){let f:fn(&i32)->&i32=global;let n=2;let a:&'static i32=f(&n);}
    """,
    "pointer_static_argument": """
        fn id(x:&i32)->&i32{x}
        fn main(){let f:fn(&'static i32)->&'static i32=id;let n=1;let x=f(&n);}
    """,
    "pointer_wrapper_escape": "fn f(a:fn(&i32)->&i32,x:&i32)->&'static i32{a(x)} fn main(){}",
    "pointer_wrapper_write": """
        fn id(x:&i32)->&i32{x}
        fn apply(f:fn(&i32)->&i32,x:&i32)->&i32{f(x)}
        fn main(){let mut n=3;let v=apply(id,&n);n=4;println!("{}",*v);}
    """,
    "refutable_field": "fn main(){let mut x=(1,Some(2));match x{(ref mut a,None)=>*a=1}}",
    "constant_field": "const N:i32=3;fn main(){let mut x=(1,2);match x{(ref mut a,N)=>*a=1}}",
    "pattern_before_closure": """
        fn main(){
            let mut x=(1,2);
            let (ref mut a,_)=x;
            let mut f=||{x.0+=1;};
            *a=2;
            f();
        }
    """,
    "overlapping_pattern_captures": """
        fn main() {
            let mut pair = (1, 2);
            let mut a = || { let (ref mut x, _) = pair; *x += 1; };
            let mut b = || { match pair { (ref mut x, _) => *x += 1 } };
            a();
            b();
        }
    """,
    "immutable_match_field": "fn main(){let x=(1,2);match x{(ref mut a,_)=>*a=4}}",
    "aliased_field": "fn main(){let mut x=(1,2);let (ref mut a,_)=x;x.0=4;*a=1;}",
    "read_moved_option": """
        fn main(){
            let mut x=Some(String::from("s"));
            match x { Some(s)=>{ x=x; }, None=>{} }
            println!("{}", x.unwrap());
        }
    """,
    "consumed_option_closure": """
        fn main() {
            let x=Some(String::from("s"));
            let take=move || x.unwrap();
            take();
            take();
        }
    """,
    "wrong_outer_type": "fn main(){let x:u32='a:loop{loop{break 'a false;}};}",
    "missing_local_value": "fn main(){'a:loop{let x:i32=loop{break;};break;}}",
    "break_unit_while": "fn main(){while true {break ();}}",
    "break_unit_outer_for": "fn main(){'a:for i in 0..2{loop{break 'a ();}}}",
    "uninitialized_loop_read": 'fn main(){let mut x:i32;while false{x=2;}println!("{}",x);}',
    "uninitialized_loop_update": "fn main(){let mut x:i32;while false{x+=2;}}",
    "wrong_loop_assignment": "fn main(){let mut x:i32;while false{x=false;}}",
    "bad_loop_result": "fn f() -> i32 { loop { break; } } fn main() {}",
    "break_argument_outside_loop": "fn f(_: i32) {} fn main() { f(break); }",
    "reuse_map_iterator": """
        use std::collections::HashMap;
        fn main() {
            let mut h = HashMap::new();
            h.insert(1, 2);
            let it = h.iter();
            for (&k, &v) in it {}
            for (&k, &v) in it {}
        }
    """,
    "immutable_by_ref": """
        use std::collections::HashMap;
        fn main() {
            let mut h = HashMap::new();
            h.insert(1, 2);
            let it = h.iter();
            for (&k, &v) in it.by_ref() {}
        }
    """,
    "mutate_borrowed_map": """
        use std::collections::HashMap;
        fn main() {
            let mut h = HashMap::new();
            h.insert(1, 2);
            let it = h.iter();
            h.clear();
            for (&k, &v) in it {}
        }
    """,
    "unsafe_selection_site": "unsafe fn f()->i32{1} fn main(){let g=||f();unsafe{let _=[g,||1];}}",
    "unsafe_invocation_site": "unsafe fn f()->i32{1} fn main(){let g=||f();unsafe{g();}}",
    "choice_capture": "fn f(x:i32)->i32{x} fn main(){let a=1;let _=[f,|x|x+a];}",
    "choice_result": "fn f(x:i32)->i32{x} fn main(){let _=[f,|x| x>0];}",
    "choice_parameter": "fn f(x:i32)->i32{x} fn main(){let _=[|x:u8|x as i32,f];}",
    "choice_unsafe": "unsafe fn f(){} fn main(){let g=match 0{0=>||{},_=>f};g();}",
    "choice_unsafe_array": "unsafe fn f(){} fn main(){let a=[f,||{}];a[1]();}",
    "choice_unsafe_annotation": "unsafe fn f(){} fn main(){let g:fn()=match 1{0=>f,_=>||{}};}",
    "discard_bad_body": "fn main(){let _=(||{let y:bool=1;});}",
    "for_each_cast_payload": "fn main(){(0..3).for_each(|x|{let _ = Ok(x) as Result<bool, ()>;});}",
    "for_each_consumed": "fn main(){let mut r=0..2; r.for_each(|_|{}); r.next();}",
    "for_each_result": "fn main(){ (1..3).for_each(|x| x + 1); }",
    "for_each_move": "fn main(){let s=String::new(); (0..3).for_each(move |_| drop(s));}",
    "for_each_source": "fn main(){let mut v=vec![1]; v.iter().for_each(|x| v.push(*x));}",
    "for_each_immutable": "fn main(){let n=0; (1..3).for_each(|x| n+=x);}",
    "unsafe_length_call": """
        fn f()->[(); { ||{bad()}; 2 }] { [();2] }
        unsafe fn bad() {}
        fn main() {}
    """,
    "invalid_length_closure": "fn f()->[();{ |x:i32| x+true; 2 }]{[();2]} fn main(){}",
    "empty_wrong_item": """
        fn f()->Box<dyn Iterator<Item=i32>> { Box::new(std::iter::empty::<bool>()) }
        fn main(){}
    """,
    "borrowed_boxed_iterator": """
        fn leak<'a>(a:&'a [i32])->Box<dyn Iterator<Item=&'a i32>> { Box::new(a.iter()) }
        fn main(){}
    """,
    "iterator_missing_copy": """
        struct S<T>(T);
        impl<T:Copy> Iterator for S<T> {
            type Item=T;
            fn next(&mut self)->Option<T>{None}
        }
        fn main(){for _ in S(String::from("x")) {}}
    """,
    "exact_size_without_iterator": """
        struct S; impl ExactSizeIterator for S {} fn main(){}
    """,
    "iterator_item_mismatch": """
        struct S;
        struct It;
        impl Iterator for It {type Item=u8;fn next(&mut self)->Option<u8>{None}}
        impl IntoIterator for S {type Item=i32;type IntoIter=It;fn into_iter(self)->It{It}}
        fn main(){}
    """,
    "iterator_static_item": """
        fn count<I: Iterator<Item=&'static i32>>(it:I)->usize { it.count() }
        fn main(){let xs=vec![1,2,3]; count(xs.iter());}
    """,
    "iterator_static_source": """
        fn count<I: Iterator + 'static>(it:I)->usize { it.count() }
        fn main(){let xs=vec![1,2,3]; count(xs.iter());}
    """,
    "iterator_reference_mismatch": """
        fn count<I: Iterator<Item=i32>>(it:I)->usize { it.count() }
        fn main(){let xs=vec![1,2,3]; count(xs.iter());}
    """,
    "iterator_wrong_item": """
        fn count<I: Iterator<Item=bool>>(it:I)->usize { it.count() }
        fn main(){let xs=vec![1,2,3]; count(xs.into_iter());}
    """,
    "wrong_collection_item": """
use std::iter::FromIterator;
struct Total(i32);
impl Extend<i32> for Total {
    fn extend<I: IntoIterator<Item=i32>>(&mut self, xs:I) { for x in xs { self.0 += x; } }
}
impl FromIterator<i32> for Total {
    fn from_iter<I: IntoIterator<Item=i32>>(xs:I) -> Self {
        let mut out = Total(0);
        out.extend(xs);
        out
    }
}
fn main() {
    let mut v:Total = (1..5).map(|x|x*2).collect();
    v.extend([true,false]);
    let w = Total::from_iter([3,4]);
    println!("{} {}",v.0,w.0);
}
""",
    "string_wrong_collection": """
        fn main() {
            let v = vec![1, 2];
            let out: Vec<i32> = v.iter().map(|n| n.to_string()).collect();
        }
    """,
    "string_capture_move": """
        fn main() {
            let tag = String::from("tag");
            let out: Vec<String> = (0..2).map(|_| tag).collect();
        }
    """,
    "string_borrow_move": """
        fn main() {
            let names = vec![String::from("name")];
            let out: Vec<String> = names.iter().map(|&name| name).collect();
        }
    """,
    "string_deref_move": """
        fn main() {
            let names = vec![String::from("name")];
            let out: Vec<String> = names.iter().map(|name| *name).collect();
        }
    """,
    "string_copied": """
        fn main() {
            let names = vec![String::from("name")];
            let out: Vec<String> = names.iter().copied().collect();
        }
    """,
    "map_unsafe_callback": """
        unsafe fn raw(x: i32) -> i32 { x }
        fn main() { let n = (0..3).map(raw).count(); }
    """,
    "pointer_local_capture": "fn main(){let x=1; let f:fn()->i32=||x;}",
    "pointer_local_unsafe": "unsafe fn bad(){} fn main(){let f:fn()=bad;}",
    "pointer_local_output": "fn main(){let f:fn(i32)->bool=|n|n+1;}",
    "pointer_second_type": "fn f(a:fn(),b:fn(i32)){} fn g(){} fn main(){f(g,g);}",
    "pointer_second_body": "fn f(a:fn(),b:fn(i32)){b(true);} fn main(){}",
    "pointer_wrong_input": """
        fn g(x: bool) -> i32 { 1 }
        fn f(op: fn(i32) -> i32) -> i32 { op(2) }
        fn main() { f(g); }
    """,
    "pointer_wrong_output": """
        fn g(x: i32) -> bool { true }
        fn f(op: fn(i32) -> i32) -> i32 { op(2) }
        fn main() { f(g); }
    """,
    "pointer_wrong_arity": """
        fn g(x: i32, y: i32) -> i32 { x + y }
        fn f(op: fn(i32) -> i32) -> i32 { op(2) }
        fn main() { f(g); }
    """,
    "pointer_capture": """
        fn f(op: fn(i32) -> i32) -> i32 { op(2) }
        fn main() { let n = 3; f(|x| x + n); }
    """,
    "pointer_unsafe": """
        unsafe fn raw(x: i32) -> i32 { x }
        fn f(op: fn(i32) -> i32) -> i32 { op(2) }
        fn main() { unsafe { f(raw); } }
    """,
    "pointer_uncalled_bad_body": "fn f(op: fn(i32) -> i32) -> i32 { op(true) } fn main() {}",
    "pointer_unbound_return": "fn f(op: fn() -> &i32) { } fn main() {}",
    "pointer_shadowed": """
        fn named(x: i32) -> i32 { x }
        fn f(op: fn(i32) -> i32) -> i32 { op(2) }
        fn main() { let named = 3; f(named); }
    """,
    "wrong_arity": "fn f(x:i32, y:i32)->i32{x+y} fn main(){let n=(1..4).map(f).count();}",
    "wrong_borrow": "fn f(x:i32)->i32{x} fn main(){let v=vec![1]; let n=v.iter().map(f).count();}",
    "wrong_variant": "enum S { A(u8) } fn main(){let n=(1u32..4).map(S::A).count();}",
    "unit_variant": "enum S { A } fn main(){let n=(1..4).map(S::A).count();}",
    "wrong_receiver": "fn main(){let n=(1..4).map(ToString::to_string).count();}",
    "range_ref_pattern": "fn main(){for &n in (1..3).rev() {}}",
}


DIAGNOSTICS = {
    "scan_result": b"scan expects an owned Option result",
    "scan_parameter": b"expected i32, found &mut i32",
    "scan_borrow": b"borrowed payloads are unsupported",
    "unsafe_selection_site": b"unsafe function call",
    "unsafe_invocation_site": b"unsafe function call",
    "choice_unsafe": b"unsafe function call",
    "choice_unsafe_array": b"unsafe function call",
    "choice_capture": b"noncapturing closure",
    "for_each_cast_payload": b"expected bool, found i32",
    "for_each_consumed": b"use of moved value",
    "for_each_result": b"expected (), found i32",
    "for_each_move": b"reusable callback cannot move a captured value",
    "for_each_source": b"cannot mutate the iterator source",
    "for_each_immutable": b"assignment requires a mutable binding",
    "string_wrong_collection": b"expected Vec<i32>, found Vec<String>",
    "string_capture_move": b"cannot move a captured String",
    "string_borrow_move": b"cannot move a String through a borrowed closure pattern",
    "string_deref_move": b"cannot move a String out of a shared reference",
    "string_copied": b"String is not Copy",
}


def invoke(command, cwd, env, *, reject=False, diagnostic=None):
    proc = subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=60)
    if reject:
        success = proc.returncode > 0 and b"error" in proc.stderr.lower()
        if diagnostic is not None and diagnostic not in proc.stderr:
            raise AssertionError(f"{command!r}: missing {diagnostic!r} in {proc.stderr!r}")
    else:
        success = proc.returncode == 0
    if not success:
        raise AssertionError(f"{command!r} exit {proc.returncode}\n{proc.stdout!r}\n{proc.stderr!r}")
    return proc.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    driver = args.driver.resolve()
    blood = os.environ.get("BLOOD") or str(ROOT / ".toolchain/bin/blood")
    env = dict(os.environ, BLOOD=str(Path(shutil.which(blood) or blood).resolve()))
    with tempfile.TemporaryDirectory(prefix="tetanus-iter-") as tmp:
        root = Path(tmp)
        for name, source in {**PROGRAMS, **REJECTED}.items():
            path = root / f"{name}.rs"
            path.write_text(dedent(source).lstrip())
            exe = root / name
            reject = name in REJECTED
            invoke(["rustc", "--edition=2021", path, "-o", exe], root, env, reject=reject)
            if reject:
                invoke([driver, "check", path], root, env, reject=True, diagnostic=DIAGNOSTICS.get(name))
            else:
                expected = invoke([exe], root, env)
                actual = invoke([driver, "run", path], root, env)
                if actual != expected:
                    raise AssertionError(f"{name}: expected {expected!r}, got {actual!r}")
            print(f"ok {name}", flush=True)
    print(f"{len(PROGRAMS)} iterator and callback programs matched and {len(REJECTED)} invalid cases were rejected")


if __name__ == "__main__":
    main()
