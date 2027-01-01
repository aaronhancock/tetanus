"""Differential checks for Rust implementation lookup and associated types."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

DYNAMIC_DEREF = """
use std::ops::Deref;
trait Read { fn read(&self) -> i32; }
impl Read for i32 { fn read(&self) -> i32 { *self } }
struct Wrap { n: i32 }
impl Deref for Wrap {
    type Target = dyn Read;
    fn deref(&self) -> &Self::Target { &self.n }
}
"""

COUNTER = """
trait Counter { fn inc(&mut self, n: i32) -> i32; fn value(&self) -> i32; }
impl Counter for i32 {
    fn inc(&mut self, n: i32) -> i32 { *self += n; *self }
    fn value(&self) -> i32 { *self }
}
fn bump(c: &mut dyn Counter) -> i32 { c.inc(2) }
fn read(c: &dyn Counter) -> i32 { c.value() }
"""

CALLABLE = """
trait Apply { fn apply(&self, x: i32) -> i32; }
impl<F: Fn(i32) -> i32> Apply for F {
    fn apply(&self, x: i32) -> i32 { self(x) }
}
fn run<T: Apply>(f: T) { println!("{} {}", f.apply(3), f.apply(5)); }
"""

READ_IMPLS = """
trait Read { fn read(&self) -> i32; }
impl Read for i32 { fn read(&self) -> i32 { *self } }
impl Read for u8 { fn read(&self) -> i32 { *self as i32 + 1 } }
"""
IDENTITY = "fn id<T>(x: T) -> T { x }\n"

CALLBACK_RECORD = """
struct Holder<T, F: Fn(T) -> T> { item: T, call: F }
fn wrap<T, F: Fn(T) -> T>(item: T, call: F) -> Holder<T, impl Fn(T) -> T> {
    Holder { item, call }
}
"""

BOUND_RESULT = """
trait X<'a> { type F: FnOnce(&i32) -> &'a i32; }
fn apply<T: for<'a> X<'a> + ?Sized>() { None::<T::F>.map(|f| f(&0)); }
"""

ITER_KEY = """
use std::vec::IntoIter as Cursor;
trait Keyed: Iterator<Item=<Self as Keyed>::Key> { type Key; }
impl Keyed for Cursor<i32> { type Key = i32; }
"""

FIRST = "fn first<I: Iterator>(mut it: I) -> Option<I::Item> { it.next() }"

INHERITED = """
trait Base { type Item; }
trait Derived: Base<Item=<Self as Derived>::Key> { type Key; }
impl Base for i32 { type Item = i32; }
impl Derived for i32 { type Key = i32; }
fn main() { let _x: Box<dyn Derived<Key=i32, Item=i32>> = Box::new(2i32); }
"""

SHARED_UPCAST = """
use std::rc::Rc;
trait Base { fn n(&self) -> i32; }
trait Sub: Base { fn plus(&self) -> i32 { self.n()+1 } }
impl Base for i32 { fn n(&self) -> i32 { *self } }
impl Sub for i32 {}
fn main(){
    let v = Rc::new(7);
    let sub: Rc<dyn Sub> = v.clone();
    let b: Rc<dyn Base> = sub;
    println!("{} {}", b.n(), Rc::strong_count(&v));
    drop(b);
    println!("{}", Rc::strong_count(&v));
}
"""

LENDING = """
trait Read {
    type Item<'a>: 'a where Self: 'a;
    fn read(&self) -> Self::Item<'_>;
}
struct N(i32);
impl Read for N {
    type Item<'x> = &'x i32 where Self: 'x;
    fn read(&self) -> Self::Item<'_> { &self.0 }
}
"""

RECURSIVE_OBJECT = """
trait Source<T> { type Output; }
trait Middle<T>: for<'s> Source<&'s T, Output=bool> where T: 'static {}
trait Read<T>: Middle<T> where T: 'static {
    fn copy_box(&self) -> Box<dyn Read<T, Output=bool>>;
    fn value(&self) -> i32;
}
impl<'s> Source<&'s ()> for i32 { type Output = bool; }
impl Middle<()> for i32 {}
impl Read<()> for i32 {
    fn copy_box(&self) -> Box<dyn Read<()>> { Box::new(*self) }
    fn value(&self) -> i32 { *self }
}
fn main() {
    let a = 42i32.copy_box();
    let b = a.copy_box();
    println!("{} {}", a.value(), b.value());
}
"""

BORROWED_CALLBACK = """
trait Apply<T> { fn apply(&mut self, a:T, b:T) -> T; }
impl<T, F:FnMut(T,T)->T> Apply<T> for F {
    fn apply(&mut self, a:T,b:T) -> T { (*self)(a,b) }
}
fn twice(f:&mut dyn Apply<i32>, n:i32)->i32 { f.apply(n,n) }
fn main(){
    let mut op = |a,b| a*b;
    let r = &mut op;
    let obj = r as &mut dyn Apply<i32>;
    println!("{} {}",twice(obj,5),obj.apply(3,4));
    println!("{}",op(4,8));
}
"""

PROJECTED_METHOD = """
trait Ready {}
impl Ready for i32 {}
trait Check {
    type Item;
    fn read(&self) -> i32 where Self::Item: Ready;
}
struct S;
impl Check for S {
    type Item = i32;
    fn read(&self) -> i32 where Self::Item: Ready { 42 }
}
fn main() {
    let s = S;
    let view: &dyn Check<Item=i32> = &s;
    println!("{} {}", s.read(), view.read());
}
"""
UNSATISFIED_METHOD = PROJECTED_METHOD.replace("impl Ready for i32 {}", "").replace(
    "impl Check for S", "impl<T> Check for T")
CALLS = 'println!("{} {}", s.read(), view.read());'

CALLBACK_OUTPUT = """
trait Output { type Item; }
struct Wrapped<T: Output>(T);
impl<O, F: FnOnce(u8) -> O> Output for (F,) { type Item = O; }
fn direct<T, F: FnOnce(u8) -> T>(_: Wrapped<(F,)>) {}
fn stronger<T, F: FnMut(u8) -> T>(_: Wrapped<(F,)>) {}
fn main() {}
"""

ASSOCIATED_WITNESS = """
trait Input { type Item; type Error; }
trait Output { type Item; }
struct Wrapped<T: Output>(T);
impl<O, F: Input<Item = O, Error = u32>> Output for (F,) { type Item = O; }
impl Input for u8 { type Item = u16; type Error = u32; }
fn read<T, F: Input<Error = u32, Item = T>>(_: Wrapped<(F,)>) -> u8 { 42 }
fn main() { println!("{}", read(Wrapped((2u8,)))); }
"""

REFLEXIVE_PROJECTION = """
trait Source { type Item; type Other; }
trait Separate { type Item; }
struct Wrapped<T: Source<Item = U>, U>(T, U);
fn plain<T: Source, V: Source>(_: Wrapped<T, T::Item>) {}
fn qualified<T: Source + Separate>(_: Wrapped<T, <T as Source>::Item>) {}
fn main() {}
"""

RANKED_OBJECT = """
trait BorrowText<'a, 'b> { fn get(&'a self) -> &'b str; }
impl<'a> BorrowText<'a, 'a> for String {
    fn get(&'a self) -> &'a str { self.as_str() }
}
fn read(boxed: Box<dyn for<'r> BorrowText<'r, 'r>>) { println!("{}", boxed.get()); }
fn main() {
    let text = Box::new(String::from("ok")) as Box<dyn for<'z> BorrowText<'z, 'z>>;
    read(text);
}
"""

BOX_RECEIVER = """
trait Take { fn value(self: Box<Self>) -> i32; }
struct Item(i32);
impl Drop for Item { fn drop(&mut self) { println!("drop {}", self.0); } }
impl Take for Item { fn value(self: Box<Self>) -> i32 { self.0 } }
impl Take for bool { fn value(self: Box<Self>) -> i32 { if *self { 2 } else { 0 } } }
fn run(x: Box<dyn Take>) -> i32 { x.value() }
fn main() { println!("{} {}", run(Box::new(Item(7))), run(Box::new(true))); }
"""

PROJECTED_ENUM = """
trait Source { type Item; }
struct A;
struct B;
impl Source for A { type Item = u16; }
impl Source for B { type Item = String; }
impl<S: Source> Source for Box<S> { type Item = S::Item; }
enum State<T: Source> { Ready(T::Item), Pair(T::Item, T), Named { value: T::Item }, Empty }
struct Wrap<T: Source> { state: State<T> }
fn text(s: State<Box<B>>) -> String {
    match s { State::Ready(n) => n, _ => String::new() }
}
fn number(s: State<A>) -> u16 {
    match s { State::Named { value } => value, State::Pair(n, _) => n, _ => 0 }
}
fn main() {
    let state = Wrap { state: State::<Box<B>>::Ready(String::from("ready")) };
    let pair = State::Pair(21, A);
    println!("{} {} {} {}", text(state.state), number(pair),
        number(State::Named { value: 2 }), number(State::Empty));
}
"""

ANY_CAST = """
use core::any::Any as Erased;
fn is<T: Erased>(x: &dyn Erased) -> bool { x.is::<T>() }
fn erase<T: Erased>(x: T) -> Box<dyn Erased> { Box::new(x) }
fn main() {
    let original = Box::new(4isize);
    let value = original as Box<dyn Erased>;
    let other: Box<dyn std::any::Any> = erase(4i64);
    println!("{} {} {}", is::<isize>(&*value), is::<i64>(&*value), other.is::<i64>());
    let value = match value.downcast::<i64>() {
        Err(v) => v,
        _ => panic!("different Rust type"),
    };
    match value.downcast::<isize>() {
        Ok(n) => println!("{}", *n),
        _ => panic!("missing original value"),
    }
    let text: Box<dyn std::any::Any + Send> = Box::new(String::from("owned"));
    match text.downcast::<String>() {
        Ok(s) => println!("{}", *s),
        _ => panic!("missing owned value"),
    }
}
"""

IO_RESULT_SCOPE = """
mod file_api {
    pub use std::io::{Error, Result};
    pub fn file_value() -> Result<u32> { Ok(17) }
}
mod caller {
    pub fn compute() -> Result<u32, ()> { Ok(25) }
    pub fn read() -> super::file_api::Result<u32> { super::file_api::file_value() }
}
fn main() { println!("{}", caller::compute().unwrap() + caller::read().unwrap()); }
"""

QUALIFIED_ERRORS = """
use std::fmt;
#[derive(Debug)]
struct Closed;
impl std::error::Error for ClosedAlias {}
type ClosedAlias = Closed;
impl fmt::Display for Closed {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { write!(f, "closed") }
}
#[derive(Debug)]
enum Empty { Channel }
impl core::error::Error for Empty {}
impl fmt::Display for Empty {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { write!(f, "empty") }
}
fn output<T: std::error::Error>(value: T) { println!("{}", value); }
fn main() { output(Closed); output(Empty::Channel); }
"""

TUPLE_FACTORY = """
struct Writer<X> { item: Option<X> }
struct Reader<Y> { item: Option<Y> }
impl<X> Writer<X> {
    fn write(self, value: X) -> X { value }
}
impl<Y> Reader<Y> {
    fn read(self, value: Y) -> Y { value }
}
fn endpoints<T>() -> (Writer<T>, Reader<T>) {
    (Writer { item: None }, Reader { item: None })
}
"""

VALID = {
    "lazy_trait_defaults_with_an_inherited_value": """
        trait Base { const WIDTH: i32; }
        trait Values: Base { const COUNT: i32 = Self::WIDTH + 1; }
        trait Dormant { const LEFT: i32 = Self::RIGHT; const RIGHT: i32 = Self::LEFT; }
        struct Defaulted;
        struct Overridden;
        impl Base for Defaulted { const WIDTH: i32 = 20; }
        impl Values for Defaulted {}
        impl Base for Overridden { const WIDTH: i32 = 40; }
        impl Values for Overridden { const COUNT: i32 = 30; }
        impl Dormant for Defaulted {}
        fn main() { println!("{} {}", Defaulted::COUNT, Overridden::COUNT); }
    """,
    "forward_projection_with_duplicate_supertrait_path": """
        trait Decode {
            fn decode<F: Child + Source<u8>>(&self, input: F) -> F::Error;
        }

        struct Reader;
        impl Decode for Reader {
            fn decode<T: Child + Source<u8>>(&self, input: T) -> T::Error {
                input.into_error()
            }
        }

        trait Source<T> {
            type Error;
            fn into_error(self) -> Self::Error;
        }
        trait Child: Source<u8> {}

        impl Source<u8> for i32 {
            type Error = i16;
            fn into_error(self) -> Self::Error { self as i16 }
        }
        impl Child for i32 {}

        fn main() {
            let reader = Reader;
            println!("{}", reader.decode(8i32));
        }
    """,
    "associated_constant_forwarded_by_reference_impl": """
        trait Flag { const ON: bool; }
        struct Yes;
        struct No;
        impl Flag for Yes { const ON: bool = true; }
        impl Flag for No { const ON: bool = false; }
        impl<T: Flag> Flag for &mut T { const ON: bool = T::ON; }
        fn check<T: Flag>() -> bool { T::ON }
        fn main() {
            println!("{} {} {}", check::<&mut Yes>(), check::<&mut No>(),
                check::<&mut &mut Yes>());
        }
    """,
    "enum_and_string_partial_eq": """
        enum Word { Label(String), Empty }
        fn same(word: &Word, text: &str) -> bool {
            match word {
                Word::Label(value) => value.as_str() == text,
                Word::Empty => false,
            }
        }
        impl PartialEq<str> for Word {
            fn eq(&self, other: &str) -> bool { same(self, other) }
        }
        impl PartialEq<&str> for Word {
            fn eq(&self, other: &&str) -> bool { same(self, *other) }
        }
        impl PartialEq<Word> for &str {
            fn eq(&self, other: &Word) -> bool { same(other, *self) }
        }
        fn main() {
            let word = Word::Label("yes".to_owned());
            println!("{} {} {} {}", word == "yes", "no" != word, &word == "yes", Word::Empty != "");
        }
    """,
    "qualified_formatter_result": """
struct Label(u32);
impl core::fmt::Debug for Label {
    fn fmt(&self, formatter: &mut core::fmt::Formatter<'_>) -> std::result::Result<(), core::fmt::Error> {
        write!(formatter, "label {}", self.0)
    }
}
fn main() { println!("{:?}", Label(42)); }
""",
    "unsafe_function_pointer_field": """
struct Handler { scale: usize, callback: Callback }
struct Counter { value: usize }
type Callback = unsafe fn(&Handler, &mut Counter, &[u8], &[u8]) -> Option<usize>;
unsafe fn increment(handler: &Handler, counter: &mut Counter, data: &[u8], needle: &[u8]) -> Option<usize> {
    if needle.len() > data.len() { return None; }
    counter.value += handler.scale * (data.len() - needle.len());
    Some(counter.value)
}
fn main() {
    let handler = Handler { scale: 3, callback: increment };
    let mut counter = Counter { value: 5 };
    let x = unsafe { (handler.callback)(&handler, &mut counter, b"abc", b"b") }.unwrap();
    let f: Callback = handler.callback;
    let y = unsafe { f(&handler, &mut counter, b"x", b"ab") }.unwrap_or(90);
    let g = increment as Callback;
    let z = unsafe { g(&handler, &mut counter, b"abcd", b"b") }.unwrap();
    println!("{} {} {} {}", x, y, z, counter.value);
}
""",
    "integer_inference_from_propagated_assignment": """
fn step(data: &[u8]) -> Option<usize> {
    if data.is_empty() { None } else { Some(1) }
}
fn advance(data: &[u8]) -> Option<usize> {
    let mut offset = 0;
    offset += step(&data[offset..])?;
    Some(offset)
}
fn main() { println!("{:?} {:?}", advance(b"abc"), advance(b"")); }
""",
    "standard_string_group": """
use std::string::{String, ToString};
fn text<T: ToString>(value: T) -> String { value.to_string() }
fn main() { println!("{}", text(42i32)); }
""",
    "qualified_read_bound": """
use std::fs::File;
fn read<R: std::io::Read>(mut input: R) -> usize {
    let mut text = String::new();
    input.read_to_string(&mut text).unwrap()
}
fn main() {
    let mut input = File::open("qualified_read_bound.rs").unwrap();
    println!("{}", read(&mut input));
}
""",
    "sibling_local_structs": """
fn first() {
    #[derive(Debug)]
    struct Visitor { Visitor: i32 }
    impl Visitor { fn tag(&self) -> i32 { self.Visitor } }
    let v = Visitor { Visitor: 42 };
    println!("{:?} {}", v, v.tag());
}
fn second() {
    #[derive(Debug)]
    struct Visitor(i32);
    impl Visitor { fn tag(&self) -> i32 { self.0 } }
    let v = Visitor(7);
    println!("{:?} {}", v, v.tag());
}
fn main() { first(); second(); }
""",
    "sibling_local_enums": """
fn first() {
    #[derive(Debug)]
    enum Field { Name(i32) }
    let f = Field::Name(42);
    println!("{:?}", f);
}
fn second() {
    #[derive(Debug)]
    enum Field { Name(bool) }
    let f = Field::Name(true);
    println!("{:?}", f);
}
fn main() { first(); second(); }
""",
    "unsafe_trait_method_and_early_associated_constant": """
trait Read {
    type Item;
    const WIDTH: u32;
    unsafe fn read(&self) -> Self::Item;
}
struct Item<T>(T);
impl<T: Copy> Read for Item<T> {
    const WIDTH: u32 = 3;
    type Item = T;
    unsafe fn read(&self) -> T { self.0 }
}
fn main() {
    let x = Item(42i32);
    unsafe { println!("{} {}", x.read(), Item::<i32>::WIDTH); }
}
""",
    "standard_reexports_through_facades": """
pub mod facade {
    mod shared { pub use std::*; }
    use core::fmt::{self, Display};
    pub use self::shared::cmp::Reverse;
    pub use self::shared::ffi::CStr;
    pub use self::shared::net;
    pub use core::result::Result as Answer;
    pub use std::error::Error as StdError;
    pub use std::io::{Bytes, Read};

    #[derive(Debug)]
    pub struct Closed;
    impl Display for Closed {
        fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { write!(f, "closed") }
    }
    impl StdError for Closed {}

    pub fn number() -> Answer<i32, Closed> {
        use self::fmt::Write;
        Answer::Ok(42)
    }
}
type Address = facade::net::Ipv4Addr;
fn main() {
    let result = facade::number();
    match result {
        facade::Answer::Ok(value) => println!("{}", value),
        facade::Answer::Err(error) => println!("{}", error),
    }
}
""",
    "block_alloc_crate_import": """
extern crate alloc;
mod data {
    pub fn value() -> i32 {
        use alloc::vec::Vec;
        let mut values: Vec<i32> = Vec::new();
        values.push(42);
        values[0]
    }
}
fn main() { println!("{}", data::value()); }
""",
    "associated_argument_from_expected_result": """
trait Source { type Item; }
struct Words;
impl Source for Words { type Item = u16; }
struct Slot<A: Source> { value: A::Item }
impl<A: Source> Slot<A> {
    fn place(value: A::Item) -> Self { Slot { value } }
}
fn main() {
    let slot: Slot<Words> = Slot::place(13u16);
    println!("{}", slot.value);
}
""",
    "cross_module_named_enum_fields": """
mod model {
    pub enum Entry<T> { Empty, Item { value: T } }
}
mod producer {
    pub fn make() -> crate::model::Entry<i32> { crate::model::Entry::Item { value: 42 } }
}
fn main() {
    let n = match producer::make() {
        model::Entry::Item { value } => value,
        model::Entry::Empty => 0,
    };
    println!("{}", n);
}
""",
    "tuple_constructor_callback": """
struct Wrapper<T>(T);
impl<T> Wrapper<T> {
    fn wrap(x: Option<T>) -> Option<Self> { x.map(Self) }
}
fn main() {
    let a = Wrapper::wrap(Some(17u16)).unwrap();
    let b = Some(String::from("saved")).map(Wrapper).unwrap();
    println!("{} {} {}", a.0, b.0, Wrapper::<i32>::wrap(None).is_none());
}
""",
    "generic_self_associated_call": """
struct Holder<T> { value: T }
impl<T> Holder<T> {
    fn width() -> usize { std::mem::size_of::<T>() }
    fn verify(&self) -> usize { Self::width() }
}
fn main() {
    let a = Holder { value: 1u16 };
    let b = Holder { value: 2u32 };
    println!("{} {} {}", a.verify(), b.verify(), Holder::<u64>::width());
}
""",
    "tuple_factory_method_argument": TUPLE_FACTORY + """
fn main() {
    let (writer, reader) = endpoints();
    let a = writer.write(40u32);
    let b = reader.read(2);
    println!("{}", a + b);
}
""",
    "items_in_nested_const_block": """
struct Outer { value: u32 }
const BASE: u32 = { pub(crate) struct Unused; 40 };
const _: () = {
    {
        #[doc(hidden)]
        pub(crate) struct Projection { pub(crate) value: u32 }
        trait Adjust { fn adjust(&self) -> u32; }
        impl<T> Adjust for T { fn adjust(&self) -> u32 { BASE } }
        impl Outer {
            fn project(&self) -> Projection {
                Projection { value: self.value + self.adjust() }
            }
        }
    }
};
fn main() { println!("{}", Outer { value: 2 }.project().value); }
""",
    "macro_item_keyword_in_const_block": """
struct Outer;
macro_rules! declare { ($vis:vis $keyword:ident $name:ident $field:ident) => {
    #[doc(hidden)] $vis $keyword $name { $field: u32 }
}; }
const _: () = {
    declare! { pub(crate) struct Projection value }
    impl Outer { fn project(&self) -> Projection { Projection { value: 42 } } }
};
fn main() { println!("{}", Outer.project().value); }
""",
    "qualified_error_impls": QUALIFIED_ERRORS,
    "local_error_trait": """
struct Local;
impl Error for Local { fn number(&self) -> u32 { 42 } }
trait Error { fn number(&self) -> u32; }
fn main() { println!("{}", Local.number()); }
""",
    "io_result_alias_scope": IO_RESULT_SCOPE,
    "qualified_unwind_markers": """
mod state {
    use core::cell::UnsafeCell;
    use std::panic as unwind;
    pub struct State(UnsafeCell<u32>);
    impl unwind::RefUnwindSafe for State {}
    impl unwind::UnwindSafe for State {}
    pub fn value() -> State { State(UnsafeCell::new(41)) }
    impl State {
        pub fn read(&self) -> u32 { unsafe { *self.0.get() } }
    }
}
use core::panic::RefUnwindSafe as Stable;
fn check<T: Stable>(_: &T) {}
fn capture<T: std::panic::UnwindSafe>(_: T) {}
fn main() {
    let state = state::value();
    check(&state);
    capture(&state);
    println!("{}", state.read() + 1);
}
""",
    "flat_unwind_imports": """
use std::panic::{self as unwind, RefUnwindSafe as Stable};
use std::cell::UnsafeCell;
impl<T: Stable> Stable for Wrapper<T> {}
struct Wrapper<T>(T);
fn check<T: unwind::UnwindSafe>(_: T) {}
fn main() {
    let item = Wrapper(42);
    check(&item);
    let cell = UnsafeCell::new(item.0);
    println!("{}", cell.into_inner());
}
""",
    "borrowed_any_ranked_trait_object": """
use std::any::Any;
trait AsStr<'a, 'b> { fn get(&'a self) -> &'b str; }
impl<'a> AsStr<'a, 'a> for String { fn get(&'a self) -> &'a str { self } }
fn main() {
    let text: Box<dyn for<'a> AsStr<'a, 'a>> = Box::new(String::from("abc"));
    let erased: Box<dyn Any> = Box::new(text);
    let yes = erased.downcast_ref::<Box<dyn for<'b> AsStr<'b, 'b>>>();
    println!("{}", yes.map(|x| x.get()).unwrap());
    let no = erased.downcast_ref::<Box<dyn for<'a> AsStr<'a, 'static>>>();
    assert!(no.is_none());
}
""",
    "borrowed_any_function_pointer": """
use std::any::Any;
struct Foo<'a>(&'a str);
fn good(s: &String) -> Foo<'_> { Foo(s) }
fn borrow(value: &dyn Any) -> Option<&fn(&String) -> Foo> {
    value.downcast_ref::<fn(&String) -> Foo>()
}
fn main() {
    let data = String::from("loan");
    let erased: Box<dyn Any> = Box::new(good as fn(&String) -> Foo);
    let found = borrow(&*erased);
    println!("{} {}", found.is_some(), erased.downcast_ref::<fn(&String) -> Foo<'static>>().is_none());
    let mapped = found.map(|f| f(&data).0);
    println!("{}", mapped.unwrap());
    println!("{}", found.unwrap()(&data).0);
    match erased.downcast::<fn(&String) -> Foo>() {
        Ok(f) => println!("{}", f(&data).0),
        _ => panic!("missing callback"),
    }
}
""",
    "optional_record_pointer_result_keeps_borrow": """
struct Foo<'a>(&'a str);
fn good(s: &String) -> Foo<'_> { Foo(s) }
fn fixed(_: &String) -> Foo<'static> { Foo("fixed") }
fn tied(s: &String) -> Option<&str> {
    let f = good as fn(&String) -> Foo;
    Some(f(s).0)
}
fn static_map(s: String) -> Option<&'static str> {
    let f = fixed as fn(&String) -> Foo<'static>;
    Some(&s).map(|v| f(v).0)
}
fn main() {
    let s = String::from("loan");
    println!("{} {}", tied(&s).unwrap(), static_map(String::new()).unwrap());
}
""",
    "any_higher_ranked_record_function_identity": """
use std::any::Any;
struct Foo<'a>(&'a str);
fn good(s: &String) -> Foo<'_> { Foo(s) }
fn fixed(_: &String) -> Foo<'static> { Foo("fixed") }
fn main() {
    let s = String::from("loan");
    let direct = good as fn(&String) -> Foo;
    println!("{}", direct(&s).0);
    let weakened: fn(&String) -> Foo = fixed;
    println!("{}", weakened(&s).0);
    let cast: fn(&String) -> Foo = fixed as fn(&String) -> Foo<'static>;
    println!("{}", cast(&s).0);
    let erased: Box<dyn Any> = Box::new(good as fn(&String) -> Foo);
    println!("{} {}", erased.is::<for<'x> fn(&'x String) -> Foo<'x>>(), erased.is::<fn(&String) -> Foo<'static>>());
    match erased.downcast::<fn(&String) -> Foo>() {
        Ok(p) => println!("{}", p(&s).0),
        _ => panic!("missing callback"),
    }
}
""",
    "ranked_object_static_result": """
trait AsStr<'a, 'b> {
    fn get(&'a self) -> &'b str;
}
impl<'a> AsStr<'a, 'static> for String {
    fn get(&'a self) -> &'static str { "static text" }
}
fn get<'b>(x: &'b Box<dyn for<'a> AsStr<'a, 'static>>) -> &'static str { x.get() }
fn main() {
    let s: Box<dyn for<'a> AsStr<'a, 'static>> = Box::new(String::new());
    println!("{}", get(&s));
}
""",
    "any_plain_function_pointer_identity": """
use std::any::Any;
fn plus(n: isize) -> isize { n + 1 }
fn main() {
    let x: Box<dyn Any> = Box::new(plus as fn(isize) -> isize);
    println!("{} {}", x.is::<fn(isize) -> isize>(), x.is::<fn(i64) -> i64>());
    let x = match x.downcast::<fn(i64) -> i64>() {
        Err(v) => v,
        _ => panic!("different Rust type"),
    };
    match x.downcast::<fn(isize) -> isize>() {
        Ok(f) => println!("{} {}", (*f)(41), f(42)),
        _ => panic!("missing function pointer"),
    }
}
""",
    "any_type_identity_and_owned_downcast": ANY_CAST,
    "ranked_object_alpha_renaming": RANKED_OBJECT,
    "boxed_consuming_receiver": BOX_RECEIVER,
    "assumed_callback_output": CALLBACK_OUTPUT,
    "assumed_associated_equality": ASSOCIATED_WITNESS,
    "reflexive_projection": REFLEXIVE_PROJECTION,
    "projected_enum_storage": PROJECTED_ENUM,
    "projected_enum_drop": """
trait Source { type Item; }
struct A;
struct Item(u32);
impl Drop for Item { fn drop(&mut self) { println!("{}", self.0); } }
impl Source for A { type Item = Item; }
enum State<T: Source> { Ready(T::Item), Empty }
fn main() {
    let value = State::<A>::Ready(Item(1));
    let _empty = State::<A>::Empty;
    drop(value);
    println!("done");
}
""",
    "tuple_callback_output": """
trait Stage {
    type Item;
    fn pair<F, U>(self, f: F) -> (Self, F)
    where F: FnOnce(Self::Item) -> U, Self: Sized { (self, f) }
}
impl<T> Stage for (T,) { type Item = T; }
fn main() {
    let ((n,), f) = (8u16,).pair(|x| x + 4);
    println!("{}", f(n));
}
""",
    "comparison_methods": """
fn same<T: Eq>(a:T, b:T) -> bool { a.eq(&b) }
fn less<T: PartialOrd>(a:T, b:T) -> bool { a.lt(&b) }
fn next(t:&mut i32)->i32 { *t+=1; *t }
fn main() {
    let mut t=0;
    println!("{} {} {}",same("rust","rust"),same(8,9),less(4,6));
    println!("{} {} {}", next(&mut t).lt(&next(&mut t)), t, "x".ne("y"));
    let x=9u64;
    println!("{} {} {}", x.ge(&8), x.gt(&9), x.le(&10));
}
""",
    "comparison_borrowed": """
fn same<T:Eq>(a:&T,b:&T)->bool { a.eq(b) }
fn main() {
    let x=f64::NAN;
    println!("{} {} {}", x.ne(&x), x.le(&x), x.ge(&x));
    println!("{} {}", same(&1,&1), same(&"x",&"x"));
}
""",
    "comparison_override": """
struct S(i32);
impl PartialEq for S {
    fn eq(&self,b:&S)->bool { self.0==b.0 }
    fn ne(&self,_:&S)->bool { true }
}
fn main() { println!("{} {}", S(1).ne(&S(1)), S(4).eq(&S(4))); }
""",
    "projected_method": PROJECTED_METHOD,
    "projected_where": PROJECTED_METHOD + "fn call<T:Check>(v:T) where T::Item:Ready {v.read();}",
    "projected_qualified": PROJECTED_METHOD + "fn call<T:Check>(v:T) where <T as Check>::Item:Ready {v.read();}",
    "projected_equal": PROJECTED_METHOD + "fn call<T:Check<Item=i32>>(v:T) {v.read();}",
    "projected_late_item": PROJECTED_METHOD.replace("type Item;", "").replace("Ready;", "Ready; type Item;"),
    "projected_unused": UNSATISFIED_METHOD.replace(CALLS, ""),
    "raw_lifetime": """
macro_rules! spell { ('a) => {1}; ($t:lifetime) => {2}; }
fn pick<'r#a>(x:&'a i32) -> &'r#a i32 { x }
fn main() {
    let value = 17;
    'r#done: loop { break 'done; }
    println!("{} {} {}",stringify!('r#a),spell!('r#a),*pick(&value));
}
""",
    "borrowed_callback": BORROWED_CALLBACK,
    "direct_callback": BORROWED_CALLBACK.split("    let r =")[0] + '    println!("{}", twice(&mut op,6));}',
    "callback_reborrow": BORROWED_CALLBACK.replace("op(4,8)", "twice(r,4)"),
    "shared_callback": BORROWED_CALLBACK.replace("&mut", "&").replace("FnMut", "Fn")
        .replace("let mut op", "let op").replace("let r = & op;", "")
        .replace("r as & dyn Apply<i32>", "&op as &dyn Apply<i32>"),
    "recursive_object": RECURSIVE_OBJECT,
    "shared_box_receiver": """
trait Read { fn read(self) -> u64; }
impl Read for &u64 { fn read(self) -> u64 { *self + 1 } }
fn main() {
    let x = Box::new(13);
    println!("{} {}", x.read(), x.read());
    let y = &10;
    println!("{}", y.read());
}
""",
    "box_before_deref": """
trait Read { fn read(self) -> i32; }
impl Read for &u64 { fn read(self) -> i32 { 1 } }
impl Read for &Box<i32> { fn read(self) -> i32 { 2 } }
fn main() { let x = Box::new(0); println!("{}", x.read()); }
""",
    "lending_receiver": LENDING + """
fn lookup<T: Read>(n: &T) -> <T as Read>::Item<'_> { n.read() }
fn main() {
    let mut n = N(17);
    println!("{}", *lookup(&n));
    n.0 = 23;
    println!("{}", *n.read());
}
""",
    "static_projection": """
trait Source { type Output<'a>; }
fn inspect<T: Source>() where for<'a> T::Output<'a>: 'static {
    let _: &'static T::Output<'_>;
}
struct N;
impl Source for N { type Output<'x> = &'static i32; }
fn require<T: Source>(_: T) where for<'a> T::Output<'a>: 'static {}
fn main() { require(N); }
""",
    "shared_upcast": SHARED_UPCAST,
    "atomic_upcast": SHARED_UPCAST.replace("std::rc::Rc", "std::sync::Arc").replace("Rc", "Arc"),
    "shared_cast": SHARED_UPCAST.replace("let b: Rc<dyn Base> = sub;", "let b = sub as Rc<dyn Base>;"),
    "shared_clone": SHARED_UPCAST.replace("let b: Rc<dyn Base> = sub;", "let b = Rc::clone(&sub);"),
    "borrow_projected": """
use std::borrow::Borrow;
trait A { type B; }
impl A for u8 { type B = i32; }
fn value() -> impl core::borrow::Borrow<<u8 as A>::B> { 42 }
fn main() {
    let x = value();
    let y: &i32 = x.borrow();
    println!("{}", y);
}
""",
    "local_borrow_forward": """
trait Source { type Output: Borrow; }
trait Borrow {}
impl Borrow for i32 {}
impl Source for () { type Output = i32; }
fn main() {}
""",
    "object_string_view": """
trait Text: AsRef<str> {}
impl Text for String {}
fn text(x: &dyn Text) -> &str { x.as_ref() }
fn main() { println!("{}", text(&String::from("hello"))); }
""",
    "opaque_views": """
fn text() -> impl AsRef<str> { String::from("hello") }
fn values() -> impl AsRef<[i32]> { vec![4, 7] }
fn main() {
    let s = text();
    let v = values();
    let name: &str = s.as_ref();
    let items: &[i32] = v.as_ref();
    println!("{} {}", name, items[1]);
}
""",
    "infer_object_supertrait": """
trait Key { type Value; }
struct Id;
impl Key for Id { type Value = i32; }
struct Number(i32);
impl AsRef<i32> for Number { fn as_ref(&self) -> &i32 { &self.0 } }
trait View<K: Key>: AsRef<<K as Key>::Value> {}
impl View<Id> for Number {}
fn read<K: Key>(x: &dyn View<K>) -> &K::Value { x.as_ref() }
fn main() { println!("{}", read(&Number(13))); }
""",
    "inherited_object_item": INHERITED,
    "iterator_supertrait": ITER_KEY + """
        fn sum<I: Keyed<Key=i32>>(it: I) -> i32 { it.fold(0, |a, b| a + b) }
        fn make() -> Cursor<i32> { vec![1,2,3].into_iter() }
        fn main() {
            let mut it = make();
            it.next();
            println!("{}", sum(it));
        }
    """,
    "iterator_item": FIRST + """
        fn main() {
            let v = vec![7,8];
            println!("{} {}", first(v.iter()).unwrap(), first(3..5).unwrap());
        }
    """,
    "returned_callback": CALLBACK_RECORD + """
        fn inc(n: i32) -> i32 { n + 1 }
        fn main() {
            let h = wrap(4, |n| n + 3);
            let k = wrap(4, inc);
            println!("{} {}", (h.call)(h.item), (k.call)(k.item));
        }
    """,
    "dyn_projection": """
        trait Pair { type Part; }
        fn pass<T: Pair + ?Sized>(x: T::Part) -> T::Part { x }
        fn main() { println!("{}", pass::<dyn Pair<Part=i32>>(7)); }
    """,
    "generic_reference_clone": """
        trait Read<T> { fn read(&self) -> T; }
        struct Holder<A>(A);
        impl<U: Clone> Read<U> for Holder<U> {
            fn read(&self) -> U { self.0.clone() }
        }
        fn take<'a, H: Read<&'a u16>>(_: i32, h: H) -> u16 { *h.read() }
        fn main() {
            let h = Holder(&9);
            assert_eq!(take(1, h), 9);
            let n: i32 = (&1i32).clone();
            assert_eq!(n, 1);
        }
    """,
    "shadow_box_debug": """
        #[derive(Debug)] struct Box<T> { v: T }
        struct TtLocalBox;
        fn main() { let b = Box { v: 9 }; println!("{:?}", b); }
    """,
    "recursive_enum_borrows": """
        enum Tree<'a> { Leaf(i32), Pair(&'a Tree<'a>, &'a Tree<'a>) }
        fn pair<'a>(a: &'a Tree<'a>, b: &'a Tree<'a>) -> Tree<'a> { Tree::Pair(a,b) }
        fn total(node: &Tree) -> i32 {
            match *node {
                Tree::Leaf(n) => n,
                Tree::Pair(a,b) => total(a) + total(b),
            }
        }
        fn main() {
            let a = Tree::Leaf(3);
            let b = Tree::Leaf(4);
            let c = pair(&a, &b);
            let r = &a;
            let d = Tree::Pair(&c, r);
            println!("{} {}", total(&c), total(&d));
        }
    """,
    "boxed_display": """
use std::error::Error;
fn main(){let e:Box<dyn Error>="abc".into();println!("{} {:?}",e,e);}
""",
    "boxed_markers": """
use std::error::Error;
fn main(){let e:Box<dyn Error+Sync+Send+Send>=From::from("xyz".to_string());println!("{}",e);}
""",
    "borrowed_message": """
use std::error::Error; fn error(s:&str)->Box<dyn Error>{s.into()}
fn main(){println!("{}",error("hello"));}
""",
    "inherent_alias": """
use std::marker::Send as Safe;
trait T {} impl T for i32 {} impl dyn T+Send+Safe { fn val(&self)->i32 { 37 } }
fn main(){let x=Box::new(1i32) as Box<dyn T+Safe>; println!("{}",x.val());}
""",
    "method_item_inference": READ_IMPLS + """
fn main() {
    let f = Read::read;
    let g = f;
    let h = Read::read;
    println!("{} {} {}", g(&3i32), f(&4i32), h(&5u8));
}
""",
    "specialized_items": IDENTITY + """
struct S;
impl S { fn wrap<T>(x: T) -> T { x } }
fn main() {
    let f = id::<_>;
    let g = f;
    let h = S::wrap::<u32>;
    let ptr: fn(u32) -> u32 = id::<u32>;
    println!("{} {} {} {}", g(2u32), f(3), h(4), ptr(5));
}
""",
    "function_item_map": IDENTITY + """
fn main() {
    let f = id::<u32>;
    let a = Some(3u32).map(f);
    let b = Some(4u32).map(id::<u32>);
    let c = Some(5u32).map(id);
    println!("{} {} {}", a.unwrap(), b.unwrap(), c.unwrap());
}
""",
    "callable_receivers": CALLABLE + """
fn double(x: i32) -> i32 { x * 2 }
fn main() {
    let add = |x: i32| x + 1;
    run(double);
    run(add);
    run(add);
    run(|x: i32| x - 1);
    println!("{}", add(7));
}
""",
    "callable_output_inference": """
trait Producer {}
impl<T: Copy, F: FnMut() -> T> Producer for F {}
fn make() -> i32 { 42 }
fn consume<T: Producer>(_: T) { println!("ok"); }
fn main() { consume(make); }
""",
    "function_pointer_receiver": """
trait Apply { fn apply(&self, n: i32) -> i32; }
impl Apply for fn(i32) -> i32 {
    fn apply(&self, n: i32) -> i32 { self(n) }
}
fn inc(n: i32) -> i32 { n + 1 }
fn run<T: Apply>(f: &T) { println!("{}", f.apply(5)); }
fn main() { let f: fn(i32) -> i32 = inc; run(&f); }
""",
    "mutable_object_reborrow": COUNTER + """
struct Count { n: i32 }
impl Counter for Count {
    fn inc(&mut self, n: i32) -> i32 { self.n += n; self.n }
    fn value(&self) -> i32 { self.n }
}
fn main() {
    let mut x = Count { n: 5 };
    bump(&mut x);
    println!("{}", x.n);
    let mut y = 1;
    let c = &mut y as &mut dyn Counter;
    let d = &mut *c;
    d.inc(3);
    c.inc(2);
    println!("{}", read(c));
    println!("{}", y);
}
""",
    "mutable_object_order": COUNTER + """
fn call(n: i32, c: &mut dyn Counter) { c.inc(n); }
fn main() {
    let mut x = 1;
    call({ x += 1; x }, &mut x);
    println!("{}", x);
}
""",
    "mutable_boxed_object": COUNTER + """
fn main() {
    let mut x = Box::new(1) as Box<dyn Counter>;
    println!("{}", x.inc(2));
    println!("{}", x.value());
}
""",
    "integer_conversion_error": """
use std::num::TryFromIntError as E;
fn main() {
    let a: Result<u8, E> = u8::try_from(999u32);
    let b: Result<u8, std::num::TryFromIntError> = u8::try_from(888u32);
    println!("{} {}", a == b, a != Ok(1));
}
""",
    "dynamic_deref": DYNAMIC_DEREF + """
fn main() {
    let mut w = Wrap { n: 42 };
    let r: &dyn Read = w.deref();
    println!("{} {} {}", r.read(), w.read(), (&*w).read());
    w.n = 19;
    println!("{}", w.read());
}
""",
    "direct_method_first": DYNAMIC_DEREF + """
impl Wrap { fn read(&self) -> i32 { self.n + 1 } }
fn main() {
    let w = Wrap { n: 3 };
    println!("{} {}", w.read(), w.deref().read());
}
""",
    "callback_method": """
struct Wrap<T>(T);
trait Apply<T> {
    fn apply<B, F: FnOnce(&T) -> Option<B>>(&self, f: F) -> Option<B>;
}
impl<T> Apply<T> for Wrap<T> {
    fn apply<B, F: FnOnce(&T) -> Option<B>>(&self, f: F) -> Option<B> { f(&self.0) }
}
fn main() {
    let w = Wrap(5);
    println!("{} {}", w.apply(|x| Some(*x + 1)).unwrap(), w.0);
}
""",
    "callback_forward": """
trait Check<T> { fn check<F: FnMut(&T) -> bool>(&self, f: F) -> bool; }
impl<T> Check<T> for Vec<T> {
    fn check<F: FnMut(&T) -> bool>(&self, f: F) -> bool { self.iter().all(f) }
}
fn positive(n: &i32) -> bool { *n > 0 }
fn main() {
    let v = vec![2, -1, 3];
    let mut seen = 0;
    let ok = v.check(|n| { seen += 1; *n > 0 });
    println!("{} {} {}", ok, seen, v.check(positive));
}
""",
    "projected_storage": """
trait Source { type Data; }
struct Tiny;
struct Text;
impl Source for Tiny { type Data = u8; }
impl Source for Text { type Data = String; }
struct Outer<T: Source> { inner: Packet<T> }
struct Packet<T: Source> { value: T::Data }
fn read<T: Source>(p: Packet<T>) -> T::Data { p.value }
fn main() {
    let a: Packet<Tiny> = Packet { value: 7 };
    let b: Packet<Text> = Packet { value: String::from("hi") };
    let c: Outer<Tiny> = Outer { inner: Packet { value: 9 } };
    println!("{} {} {}", read(a), read(b), c.inner.value);
}
""",
    "projected_drop": """
trait Source { type Data; }
struct Tag;
struct Guard(i32);
impl Drop for Guard { fn drop(&mut self) { println!("{}", self.0); } }
impl Source for Tag { type Data = Guard; }
struct Packet<T: Source>(<T as Source>::Data);
fn main() { let _p: Packet<Tag> = Packet(Guard(8)); println!("before"); }
""",
    "projected_pattern": """
trait Family { type Value; }
struct Flag;
impl Family for Flag { type Value = bool; }
struct Slot<F: Family>(F::Value);
fn show(slot: Slot<Flag>) -> i32 {
    match slot { Slot(true) => 1, Slot(false) => 0 }
}
fn main() { println!("{} {}", show(Slot(true)), show(Slot(false))); }
""",
    "named_variants": """
enum Data<A> { Inline(A), Heap { value: A, len: usize } }
fn size<T>(d: Data<T>) -> usize {
    match d { Data::Inline(_) => 1, Data::Heap {len, ..} => len }
}
fn main() {
    let a = Data::Heap { value: 5u8, len: 3 };
    let b = Data::<u32>::Heap { value: 8, len: 4 };
    println!("{} {} {}",size(a),size(b),size(Data::Inline(1)));
}
""",
    "marker": """
use std::marker::PhantomData as Tag;
struct Handle<T> { id:u8, marker:core::marker::PhantomData<T> }
unsafe impl<T: Send> Send for Handle<T> {}
fn check<T: Send>(_v: T) {}
fn main(){
    let a: Handle<u32> = Handle {id:3,marker:Tag};
    let b = std::marker::PhantomData::<u8>;
    println!("{} {}", a.id, std::mem::size_of::<Tag<u64>>());
    check(a);
    check(b);
}
""",
    "generic_length": """
trait Vector { const BYTES: usize; }
trait Other { const BYTES: usize; }
struct W(u8);
impl Vector for W { const BYTES: usize = 4; }
impl Other for W { const BYTES: usize = 7; }
impl Vector for u8 { const BYTES: usize = 1; }
struct Group<V>(V);
impl<V: Vector> Group<V> {
    const SIZE: usize = 4 * V::BYTES;
    const PAD: usize = Self::SIZE + 2;
    fn count(&self) -> usize { Self::SIZE }
}
fn width<V: Vector>(_x: V) -> usize { V::BYTES }
fn main() {
   let g = Group(W(2));
   let buf = [0u8; Group::<u8>::SIZE];
   println!("{} {} {} {} {}", buf.len(), Group::<W>::SIZE, Group::<u8>::PAD, g.count(), width(W(2)));
}
""",
    "nested_parameter": """
trait First { type A; }
trait Second { type B; }
impl First for u8 { type A = u16; }
impl Second for u16 { type B = u32; }
fn resolve<T: First>(v: <<T as First>::A as Second>::B) -> u32
where T::A: Second<B = u32> { v }
fn main() { println!("{}", resolve::<u8>(9u32)); }
""",
    "inherited_buffer": """
trait Base { type Buffer; }
trait Parent: Base {}
trait Child: Parent { fn fill(&self, buf: &mut Self::Buffer); }
struct Writer;
impl Base for Writer { type Buffer = u32; }
impl Parent for Writer {}
impl Child for Writer { fn fill(&self, buf: &mut Self::Buffer) { *buf = 17; } }
fn main() { let mut n = 0u32; Writer.fill(&mut n); println!("{}", n); }
""",
    "record_constants": """
struct Foo(u32);
const A: Foo = Foo(5);
static B: Foo = A;
#[derive(Clone, Copy)]
struct Bar(u32);
static C: Bar = Bar(7);
fn take(f: Foo) -> u32 { f.0 }
fn main() { let c = C; println!("{} {} {}", take(A), B.0, c.0); }
""",
    "explicit_copy": """
struct Counter { value: u8 }
impl Copy for Counter {}
impl Clone for Counter { fn clone(&self) -> Self { Counter { value: self.value + 1 } } }
fn main() {
    let a = Counter { value: 7 };
    let b = a;
    let c = a.clone();
    println!("{} {} {}", a.value, b.value, c.value);
}
""",
    "iterator_lifetime": """
struct Steps<'a> { amount: &'a i32, value: i32 }
impl<'a> Iterator for Steps<'a> {
    type Item = i32;
    fn next(&mut self) -> Option<Self::Item> {
        if self.value == 0 { return None; }
        self.value -= 1;
        Some(*self.amount)
    }
    fn count(self) -> usize { self.value as usize }
    fn size_hint(&self) -> (usize, Option<usize>) {
        let len = self.value as usize;
        (len, Some(len))
    }
}
impl<'a> DoubleEndedIterator for Steps<'a> {
    fn next_back(&mut self) -> Option<Self::Item> {
        if self.value == 0 { return None; }
        self.value -= 1;
        Some(*self.amount + 1)
    }
}
fn main() {
    let n = 21;
    let mut it = Steps { amount: &n, value: 2 };
    println!("{} {} {} {}", it.size_hint().0, it.next().unwrap(), it.next_back().unwrap(), it.count());
}
""",
    "trait_constants": """
trait Limit { const MAX_LEN: usize; }
struct Row { bytes: [u8; i32::MAX_LEN] }
impl Limit for i32 { const MAX_LEN: usize = i32::MAX.ilog10() as usize + 2; }
impl Limit for u16 { const MAX_LEN: usize = u16::MAX.ilog10() as usize + 1; }
fn main() {
    const ZERO: [u8; i32::MAX_LEN] = [0; i32::MAX_LEN];
    type Word = u16;
    assert_eq!(Word::BITS, 16);
    let row = Row { bytes: ZERO };
    println!("{} {} {}", row.bytes.len(), u16::MAX_LEN, <i32 as Limit>::MAX_LEN);
}
""",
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
    "missing_and_ambiguous_trait_result_lifetimes": """
        trait Names {
            fn missing() -> &str;
            fn ambiguous<'a>(left: &'a str, right: &'a str) -> &str;
        }
        fn main() {}
    """,
    "unused_trait_default_has_unconditional_division_by_zero": """
        trait Invalid { const COUNT: i32 = 1 / 0; }
        fn main() {}
    """,
    "different_arguments_make_a_projection_ambiguous": """
        trait Source<T> { type Error; }
        trait Decode {
            fn run<F: Source<u8> + Source<u16>>(&self, input: F) -> F::Error;
        }
        fn main() {}
    """,
    "ambiguous_from_str_projection_in_unused_function": """
        trait Other { type Err; }
        fn parse<T: std::str::FromStr + Other>(value: &str) -> Result<T, T::Err> {
            value.parse()
        }
        fn main() {}
    """,
    "associated_constant_forwarding_requires_bound": """
        trait Flag { const ON: bool; }
        impl<T> Flag for &mut T { const ON: bool = T::ON; }
        fn main() {}
    """,
    "reverse_comparison_with_uncovered_parameter": """
        enum Local { One }
        impl<T> PartialEq<Local> for T {
            fn eq(&self, _: &Local) -> bool { true }
        }
        fn main() {}
    """,
    "unsafe_function_pointer_call_requires_unsafe": """
unsafe fn increment(n: i32) -> i32 { n + 1 }
fn main() {
    let f: unsafe fn(i32) -> i32 = increment;
    println!("{}", f(4));
}
""",
    "unsafe_function_pointer_cannot_coerce_to_safe": """
unsafe fn increment(n: i32) -> i32 { n + 1 }
fn main() {
    let f: fn(i32) -> i32 = increment;
    println!("{}", f(4));
}
""",
    "duplicate_string_import": """
use std::string::{String, ToString, ToString};
fn main() {}
""",
    "string_import_conflicts_with_type": """
use std::string::{String, ToString};
struct String;
fn main() {}
""",
    "qualified_read_bound_is_distinct": """
trait Read {}
impl Read for bool {}
fn accepts<R: std::io::Read>(_: R) {}
fn main() { accepts(true); }
""",
    "sibling_local_struct_escape": """
fn first() { struct Visitor; let _ = Visitor; }
fn second() { struct Visitor; let _ = Visitor; }
fn main() { let _ = Visitor; }
""",
    "unsafe_trait_method_requires_unsafe_impl_method": """
trait Read { unsafe fn read(&self); }
struct Item;
impl Read for Item { fn read(&self) {} }
fn main() {}
""",
    "unknown_standard_facade_member": """
mod facade { mod shared { pub use std::*; } pub use self::shared::fmt::NotAnItem; }
fn main() {}
""",
    "block_alloc_requires_the_external_crate": """
fn main() { use alloc::vec::Vec; let _: Vec<i32> = Vec::new(); }
""",
    "enum_variant_fields_forbid_visibility_modifier": """
pub enum Entry { Item { pub value: i32 } }
fn main() {}
""",
    "private_struct_field_across_modules": """
mod model { pub struct Entry { value: i32 } }
fn main() { let _ = model::Entry { value: 42 }; }
""",
    "tuple_factory_conflicting_arguments": TUPLE_FACTORY + """
fn main() {
    let (writer, reader) = endpoints();
    writer.write(40u32);
    reader.read(2i64);
}
""",
    "const_local_type_does_not_escape": """
const _: () = { struct Private; };
fn main() { let _ = Private; }
""",
    "qualified_error_duplicate": QUALIFIED_ERRORS.replace(
        "type ClosedAlias = Closed;", "type ClosedAlias = Closed; impl core::error::Error for Closed {}"),
    "qualified_error_missing_debug": QUALIFIED_ERRORS.replace("#[derive(Debug)]\nstruct Closed;", "struct Closed;"),
    "qualified_error_foreign": "impl std::error::Error for u32 {} fn main() {}",
    "io_result_alias_arity": IO_RESULT_SCOPE.replace("file_api::Result<u32>", "file_api::Result<u32, ()>"),
    "unsafe_unwind_impl": """
struct Local;
unsafe impl std::panic::UnwindSafe for Local {}
fn main() {}
""",
    "foreign_unwind_impl": """
impl std::panic::RefUnwindSafe for u32 {}
fn main() {}
""",
    "overlapping_unwind_impls": """
use std::panic::RefUnwindSafe as Stable;
struct Local<T>(T);
impl<T: Stable> Stable for Local<T> {}
impl Stable for Local<i32> {}
fn main() {}
""",
    "shared_unsafe_cell_not_unwind_safe": """
fn need<T: std::panic::UnwindSafe>(_: T) {}
fn main() { need(&std::cell::UnsafeCell::new(42)); }
""",
    "borrowed_any_requires_static_ranked_object": """
use std::any::Any;
trait AsStr<'a, 'b> { fn get(&'a self) -> &'b str; }
fn never_static<'a>(erased: &dyn Any, _: &'a str) -> bool {
    erased.downcast_ref::<Box<dyn for<'b> AsStr<'b, 'b> + 'a>>().is_some()
}
fn main() {}
""",
    "borrowed_any_prevents_owning_downcast": """
use std::any::Any;
fn inc(x: i32) -> i32 { x + 1 }
fn main() {
    let erased: Box<dyn Any> = Box::new(inc as fn(i32) -> i32);
    let borrow = erased.downcast_ref::<fn(i32) -> i32>();
    let _owned = erased.downcast::<fn(i32) -> i32>();
    println!("{}", borrow.unwrap()(2));
}
""",
    "borrowed_any_cannot_escape_owner": """
use std::any::Any;
fn inc(x: i32) -> i32 { x + 1 }
fn bad() -> Option<&'static fn(i32) -> i32> {
    let erased: Box<dyn Any> = Box::new(inc as fn(i32) -> i32);
    erased.downcast_ref::<fn(i32) -> i32>()
}
fn main() { let _ = bad(); }
""",
    "option_map_cannot_extend_string_borrow": """
fn bad(s:String)->Option<&'static str>{ let x=Some(&s); x.map(|v| v.as_str()) }
fn main(){println!("{}", bad(String::from("hi")).unwrap());}
""",
    "optional_record_pointer_result_cannot_extend_borrow": """
struct Foo<'a>(&'a str);
fn good(s: &String) -> Foo<'_> { Foo(s) }
fn bad(s: String) -> Option<&'static str> {
    let f = good as fn(&String) -> Foo;
    Some(f(&s).0)
}
fn main() { let _ = bad(String::new()); }
""",
    "stored_record_pointer_cannot_extend_borrow": """
struct Foo<'a>(&'a str);
fn good(s: &String) -> Foo<'_> { Foo(s) }
fn bad(s: String) -> &'static str { let f = good as fn(&String)->Foo; f(&s).0 }
fn main() { println!("{}", bad(String::from("hi"))); }
""",
    "elided_record_result_cannot_borrow_local": """
struct Foo<'a>(&'a str);
fn bad(_: &String) -> Foo<'_> {
    let local = String::from("local");
    Foo(&local)
}
fn main() {}
""",
    "record_pointer_static_result_can_be_shortened": """
struct Foo<'a>(&'a str);
fn good(s: &String) -> Foo<'static> { Foo("ok") }
fn bad(s: String) -> &'static str { let f: fn(&String)->Foo = good; f(&s).0 }
fn main() { println!("{}", bad(String::from("hi"))); }
""",
    "record_pointer_cannot_extend_borrow": """
struct Foo<'a>(&'a str);
fn good(s: &String) -> Foo<'_> { Foo(s) }
fn bad(s: String) -> &'static str { let f: fn(&String)->Foo = good; f(&s).0 }
fn main() { println!("{}", bad(String::from("hi"))); }
""",
    "record_pointer_coercion_cannot_strengthen_result": """
struct Foo<'a>(&'a str);
fn good(s: &String) -> Foo<'_> { Foo(s) }
fn bad(s: String) -> &'static str { let f: fn(&String)->Foo<'static> = good; "test" }
fn main() { println!("{}", bad(String::from("hi"))); }
""",
    "ranked_object_static_argument_rejects_local": """
trait Need<'a, 'b> { fn len(&'a self, s: &'b str) -> usize; }
impl<'a> Need<'a, 'static> for String {
    fn len(&'a self, s: &'static str) -> usize { s.len() }
}
fn main() {
    let val: Box<dyn for<'a> Need<'a, 'static>> = Box::new(String::new());
    let local = String::from("local");
    val.len(local.as_str());
}
""",
    "any_requires_static_return": ANY_CAST.replace("fn erase<T: Erased>", "fn erase<T>"),
    "any_requires_static_local": """
use core::any::Any as Erased;
fn erase<T>(value: T) { let _boxed: Box<dyn Erased> = Box::new(value); }
fn main() {}
""",
    "any_rejects_nonstatic_reference": """
fn main() {
    let value = String::from("hello");
    let _boxed: Box<dyn std::any::Any> = Box::new(&value);
}
""",
    "any_downcast_moves_receiver": """
fn main() {
    let boxed: Box<dyn std::any::Any> = Box::new(4i32);
    let _ = boxed.downcast::<i32>();
    println!("{}", boxed.is::<i32>());
}
""",
    "any_downcast_requires_owned_receiver": """
fn main() {
    let boxed: Box<dyn core::any::Any> = Box::new(4i32);
    let loan = &boxed;
    let _ = loan.downcast::<i32>();
}
""",
    "ranked_object_fixed_lifetime": RANKED_OBJECT.replace(
        "BorrowText<'z, 'z>", "BorrowText<'z, 'static>").replace("read(text);", "println!(\"{}\", text.get());"),
    "ranked_object_distinct_lifetimes": RANKED_OBJECT.replace(
        "for<'z> BorrowText<'z, 'z>", "for<'z, 'w> BorrowText<'z, 'w>").replace(
        "read(text);", "println!(\"{}\", text.get());"),
    "ranked_object_return_keeps_receiver_borrowed": RANKED_OBJECT.replace(
        "read(text);", 'let result = text.get(); drop(text); println!("{}", result);'),
    "borrowed_box_receiver_cannot_escape": """
trait Borrowed { fn get<'a>(&'a self) -> &'a (); }
fn escape(value: Box<dyn Borrowed>) -> &'static () { value.get() }
fn main() {}
""",
    "ranked_object_outlives_impl": """
trait Relates<'a, 'b> {}
impl<'a: 'b, 'b> Relates<'a, 'b> for () {}
fn main() { let _ = Box::new(()) as Box<dyn for<'a, 'b> Relates<'a, 'b>>; }
""",
    "boxed_receiver_from_borrow": BOX_RECEIVER.replace(
        "fn run(x: Box<dyn Take>) -> i32 { x.value() }",
        "fn run(x: Box<dyn Take>) -> i32 { let loan = &x; loan.value() }"),
    "boxed_receiver_used_twice": BOX_RECEIVER.replace(
        "fn run(x: Box<dyn Take>) -> i32 { x.value() }",
        "fn run(x: Box<dyn Take>) -> i32 { let _ = x.value(); x.value() }"),
    "projected_enum_wrong_payload": PROJECTED_ENUM.replace("Pair(21, A)", "Pair(21u32, A)"),
    "projected_enum_missing_bound": PROJECTED_ENUM.replace("number(State::Empty)", "number(State::<u8>::Empty)"),
    "projected_enum_distinct_owners": PROJECTED_ENUM.replace(
        "let pair = State::Pair(21, A);", "let pair = State::<Box<A>>::Ready(21);"),
    "projected_enum_noninjective": PROJECTED_ENUM.replace(
        "let pair = State::Pair(21, A);", "let _ = State::Ready(21u16); let pair = State::Pair(21, A);"),
    "projected_enum_missing_member": PROJECTED_ENUM.replace("Ready(T::Item)", "Ready(T::Other)"),
    "projected_enum_escaping_reference": """
trait Source { type Item; }
struct A<'a>(&'a i32);
impl<'a> Source for A<'a> { type Item = &'a i32; }
enum State<T: Source> { Ready(T::Item) }
fn escape<'a>() -> State<A<'a>> {
    let n = 9;
    State::Ready(&n)
}
fn main() {}
""",
    "assumed_callback_wrong_input": CALLBACK_OUTPUT.replace("FnMut(u8)", "FnMut(u16)"),
    "assumed_callback_fixed_lifetime": (
        CALLBACK_OUTPUT.replace("FnOnce(u8) -> O", "FnOnce(&u8) -> O")
        .replace("FnOnce(u8) -> T", "FnOnce(&'static u8) -> T")
        .replace("FnMut(u8)", "FnMut(&u8)")
    ),
    "assumed_associated_wrong_equality": ASSOCIATED_WITNESS.replace(
        "Input<Error = u32, Item = T>", "Input<Error = u16, Item = T>"),
    "projection_wrong_owner": REFLEXIVE_PROJECTION.replace("Wrapped<T, T::Item>", "Wrapped<T, V::Item>"),
    "projection_wrong_member": REFLEXIVE_PROJECTION.replace("Wrapped<T, T::Item>", "Wrapped<T, T::Other>"),
    "projection_wrong_trait": REFLEXIVE_PROJECTION.replace("as Source>::Item", "as Separate>::Item"),
    "projection_ambiguous": REFLEXIVE_PROJECTION.replace("T: Source, V", "T: Source + Separate, V"),
    "projection_standard_ambiguity": REFLEXIVE_PROJECTION.replace("T: Source, V", "T: Source + Iterator, V"),
    "comparison_missing_bound": "fn f<T>(x:T,y:T)->bool{x.eq(&y)} fn main(){}",
    "comparison_wrong_type": "fn main(){let x=1i32; x.eq(&1u32);}",
    "comparison_unborrowed": "fn main(){let x=1; x.eq(1);}",
    "comparison_extra_ref": 'fn main(){let a="a"; a.eq(&"b");}',
    "projected_missing": PROJECTED_METHOD + "fn call<T:Check>(v:T) {v.read();}",
    "projected_wrong": PROJECTED_METHOD + "fn call<T:Check<Item=bool>>(v:T) {v.read();}",
    "projected_direct": UNSATISFIED_METHOD.replace(CALLS, "s.read();"),
    "projected_dyn": UNSATISFIED_METHOD.replace(CALLS, "view.read();"),
    "projected_concrete": UNSATISFIED_METHOD.replace(CALLS, "").replace("impl<T> Check for T", "impl Check for S"),
    "projected_unknown": UNSATISFIED_METHOD.replace(CALLS, "").replace("trait Ready {}", ""),
    "callback_overlap": BORROWED_CALLBACK.replace("twice(obj,5)", "op(1,2)"),
    "callback_alias_overlap": BORROWED_CALLBACK.replace("twice(obj,5)", "twice(r,5)"),
    "callback_second_loan": BORROWED_CALLBACK.replace("twice(obj,5)", "twice(&mut op,5)"),
    "callback_wrong_return": BORROWED_CALLBACK.replace("a*b", "a==b"),
    "callback_immutable": BORROWED_CALLBACK.replace("mut op =", "op ="),
    "bad_inherited_output": RECURSIVE_OBJECT.replace("Read<()>>", "Read<(), Output=u32>>"),
    "fresh_local_lifetime": """
trait Source { type Item<'a>; }
fn inspect<T: Source>(_: &'static T::Item<'_>) {
    let _: &'static T::Item<'_>;
}
fn main() {}
""",
    "missing_owner_bound": "trait A {type X<'a>; fn x(&self)->Self::X<'_>;} fn main() {}",
    "wrong_family_arity": "trait A {type X<'a> where Self:'a; fn x(&self)->Self::X<'_, '_>;} fn main() {}",
    "wrong_family_trait": "trait A {type X<'a>;} trait B {type X;} fn f<T:B>(_:T::X<'static>){} fn main(){}",
    "missing_impl_bound": "trait A {type X<'a> where Self:'a;} struct N<T>(T);"
                          "impl<T> A for N<T> {type X<'b>=&'b T;} fn main(){}",
    "loan_during_mutation": LENDING + """
fn main() { let mut n = N(17); let x = n.read(); n.0 = 4; println!("{}", *x); }
""",
    "borrowed_projection": LENDING + """
fn require<T: Read>(_: T) where for<'a> T::Item<'a>: 'static {}
fn main() { require(N(1)); }
""",
    "escaping_receiver": LENDING.replace("-> Self::Item<'_> {", "-> Self::Item<'static> {") + "fn main() {}",
    "shared_missing_impl": SHARED_UPCAST.replace("impl Sub for i32 {}", ""),
    "shared_moved": SHARED_UPCAST.replace("b.n()", "sub.n()"),
    "shared_hidden_method": SHARED_UPCAST.replace("b.n()", "b.plus()"),
    "shared_downcast": SHARED_UPCAST.replace("drop(b);", "let bad: Rc<dyn Sub> = b;"),
    "unimported_borrow": "fn value() -> impl Borrow<i32> { 1 } fn main() {}",
    "wrong_borrow_projection": """
trait A { type B; }
impl A for u8 { type B = bool; }
fn value() -> impl std::borrow::Borrow<<u8 as A>::B> { 42 }
fn main() {}
""",
    "ambiguous_object_argument": """
trait View<T> {}
struct A;
impl View<i32> for A {}
impl View<bool> for A {}
fn read<T>(x: &dyn View<T>) {}
fn main() { read(&A); }
""",
    "missing_as_ref": "trait View: AsRef<i32> {} struct A; impl View for A {} fn main() {}",
    "opaque_view_temporary": """
fn text() -> impl AsRef<str> { String::from("hello") }
fn main() { let y: &str = text().as_ref(); println!("{}", y); }
""",
    "opaque_view_hidden": """
fn text() -> impl AsRef<str> { String::from("hello") }
fn main() { let x = text(); let y: &String = x.as_ref(); }
""",
    "missing_object_item": INHERITED.replace(", Item=i32", ""),
    "inconsistent_object_item": INHERITED.replace(", Item=i32", ", Item=u32"),
    "wrong_supertrait_item": ITER_KEY.replace("type Key = i32", "type Key = u32") + "fn main() {}",
    "ambiguous_item": FIRST.replace("I: Iterator", "I: Iterator + IntoIterator")
        + "fn main() { let _ = first(vec![1,2].into_iter()); }",
    "item_outlives_vector": FIRST + """
        fn main() {
            let x = { let v = vec![1,2]; first(v.iter()).unwrap() };
            println!("{}", x);
        }
    """,
    "callback_strengthening": CALLBACK_RECORD.replace("wrap<T, F: Fn(", "wrap<T, F: FnOnce(")
        + "fn main() { let _ = wrap(4, |n| n + 3); }",
    "wrong_returned_callback": CALLBACK_RECORD
        + "fn main() { let _ = wrap(4, |_| true); }",
    "static_pointer_result": BOUND_RESULT
        + "fn main(){ apply::<dyn for<'x> X<'x, F=fn(&i32)->&'static i32>>(); }",
    "elided_pointer_result": BOUND_RESULT
        + "fn main(){ apply::<dyn for<'x> X<'x, F=fn(&i32)->&i32>>(); }",
    "wrong_pointer_argument": BOUND_RESULT
        + "fn main(){ apply::<dyn for<'x> X<'x, F=fn(&u32)->&'x i32>>(); }",
    "unconstrained_projection": """
        trait Pair { type Part; }
        fn test<T: Pair + ?Sized>() { let a: T::Part = 3; }
        fn main() { test::<dyn Pair<Part=i32>>(); }
    """,
    "concrete_clone_reference": "fn main() { let n: &i32 = (&1i32).clone(); }",
    "generic_clone_value": """
        struct Holder<A>(A);
        impl<U: Clone> Holder<U> { fn read(&self) -> U { self.0.clone() } }
        fn main() { let h = Holder(&9u16); let n: u16 = h.read(); }
    """,
    "borrowed_from_string": """
use std::error::Error;
fn main(){let e:&dyn Error=From::from("x");}
""",
    "send_only": """
use std::error::Error;
fn main(){let e:Box<dyn Error+Send>=From::from("x");}
""",
    "moved_message": """
use std::error::Error;
fn main(){let x="a".to_string();let e:Box<dyn Error>=x.into();println!("{}",x);}
""",
    "add_markers": """
use std::error::Error;
fn main(){let e:Box<dyn Error>="abc".into();let b:Box<dyn Error+Send+Sync>=e;}
""",
    "wrong_markers": """
trait T {} impl T for i32 {} impl dyn T+Send {fn val(&self) {}}
fn main(){let x=Box::new(1i32) as Box<dyn T>;x.val();}
""",
    "method_item_ambiguous": READ_IMPLS + "fn main() { let f = Read::read; }",
    "method_item_conflict": READ_IMPLS + "fn main() { let f = Read::read; let g = f; f(&3i32); g(&4u8); }",
    "item_arg_type": IDENTITY + "fn main() { let f = id::<u32>; f(2i32); }",
    "item_type_count": IDENTITY + "fn main() { let f = id::<u32, i32>; }",
    "item_bound": "fn copy<T: Copy>(x: T) -> T { x } fn main() { let f = copy::<String>; }",
    "item_no_inference": IDENTITY + "fn main() { let _ = id::<_>; }",
    "item_alias_conflict": IDENTITY + "fn main() { let f = id::<_>; let g = f; f(2u32); g(3i32); }",
    "unsafe_mapper": "unsafe fn f(n: u32) -> u32 { n } fn main() { let _ = Some(3u32).map(f); }",
    "unsafe_callable": CALLABLE + "unsafe fn f(x:i32)->i32{x} fn main(){run(f);}",
    "wrong_callable_input": CALLABLE + "fn main(){run(|x:bool| 1i32);}",
    "wrong_callable_result": CALLABLE + "fn f(x:i32)->u32{0} fn main(){run(f);}",
    "wrong_callable_arity": CALLABLE + "fn f()->i32{0} fn main(){run(f);}",
    "callable_output_bound": """
trait Producer {}
impl<T: Copy, F: FnOnce() -> T> Producer for F {}
fn make() -> String { String::new() }
fn consume<T: Producer>(_: T) {}
fn main() { consume(make); }
""",
    "callable_static_input": """
trait Read {}
impl<F: Fn(&i32) -> i32> Read for F {}
fn take<T: Read>(_: T) {}
fn main() { take(|x: &'static i32| *x); }
""",
    "item_is_not_pointer": """
trait Apply {}
impl Apply for fn(i32) -> i32 {}
fn run<T: Apply>(_: T) {}
fn inc(n: i32) -> i32 { n + 1 }
fn main() { run(inc); }
""",
    "shared_object_mutation": COUNTER + """
fn main() { let x = 1; let c = &x as &dyn Counter; c.inc(1); }
""",
    "mutable_object_alias": COUNTER + """
fn both(a: &mut dyn Counter, b: &mut dyn Counter) {}
fn main() { let mut x = 1; both(&mut x, &mut x); }
""",
    "mixed_object_alias": COUNTER + """
fn both(a: &i32, b: &mut dyn Counter) {}
fn main() { let mut x = 1; both(&x, &mut x); }
""",
    "mutable_object_move": COUNTER + """
fn main() { let mut x = 1; let c = &mut x as &mut dyn Counter; let a = c; let b = c; }
""",
    "mutable_object_nested": COUNTER + """
fn main() { let mut x = 1; let c = &mut x as &mut dyn Counter; c.inc(c.inc(2)); }
""",
    "mutable_object_live_shared": COUNTER + """
fn main() {
    let mut x = 1;
    let c = &mut x as &mut dyn Counter;
    let r: &dyn Counter = c;
    c.inc(1);
    println!("{}", r.value());
}
""",
    "wrong_conversion_error": """
use std::num::TryFromIntError;
fn main() { let x: Result<u8, TryFromIntError> = u8::try_from(2u8); }
""",
    "derived_copy_requires_copy": """
#[derive(Copy,Clone)] struct W<T>(T);
fn take<T:Copy>(x:T){}
fn main(){take(W(String::from("hi")));}
""",
    "derived_clone_requires_clone": """
#[derive(Clone)] struct W<T>(T);
struct X;
fn take<T:Clone>(x:T){}
fn main(){take(W(X));}
""",
    "unsize_wrapper": DYNAMIC_DEREF + """
fn main(){ let w = Wrap { n: 4 }; let r: &dyn Read = &w; println!("{}", r.read()); }
""",
    "mutate_deref_owner": DYNAMIC_DEREF + """
fn main(){ let mut w = Wrap { n: 4 }; let r = w.deref(); w.n = 3; println!("{}", r.read()); }
""",
    "return_local_in_loop": """
trait Read { fn read(&self) -> u8; }
struct View<'a> { n: &'a u8 }
impl<'a> Read for View<'a> { fn read(&self) -> u8 { *self.n } }
fn bad<'a>() -> Box<dyn Read + 'a> {
    loop {
        let local = 7u8;
        let v = View { n: &local };
        return Box::new(v) as Box<dyn Read + 'a>;
    }
}
fn main() {}
""",
    "break_needs_value": "fn f()->i32{loop{break;}} fn main(){}",
    "callback_receiver_overlap": """
struct Wrap(i32);
impl Wrap { fn apply<F: FnOnce(i32) -> i32>(&self, f: F) -> i32 { f(self.0) } }
fn main() {
    let mut w = Wrap(5);
    println!("{}", w.apply(|x| { w.0 += 1; x }));
}
""",
    "callback_immutable_direct": """
struct Wrap(i32);
impl Wrap { fn apply<F: FnMut(i32) -> i32>(&self, f: F) -> i32 { f(self.0) } }
fn main() { println!("{}", Wrap(2).apply(|x| x + 1)); }
""",
    "callback_bad_input": """
struct Wrap<T>(T);
impl<T> Wrap<T> { fn apply<F: FnOnce(&T) -> bool>(&self, f: F) -> bool { f(&self.0) } }
fn main() { println!("{}", Wrap(2i32).apply(|x: &u8| *x == 1)); }
""",
    "projection_no_bound": "trait Family {type V;} struct Slot<T>(<T as Family>::V); fn main(){}",
    "projection_missing": "trait Family {} struct Slot<T:Family>(Option<T::V>); fn main(){}",
    "projection_ambiguous": (
        "trait A {type V;} trait B {type V;} struct Slot<T:A+B>(T::V); fn main(){}"),
    "projection_mismatch": (
        "trait Family {type V;} impl Family for u8 {type V=bool;} struct Slot<T:Family>(T::V);"
        "fn main(){let x:Slot<u8>=Slot(42);}"),
    "implied_conflict": (
        "trait Parent {type Key;} trait Child: Parent<Key=u32> {} "
        "impl Parent for u8 {type Key=u32;} impl Child for u8 {} "
        "fn main(){ let x:&dyn Child<Key=bool> = &1u8; }"),
    "non_send_marker": "fn check<T:Send>(a:T){} fn main(){check(std::marker::PhantomData::<*const u8>);}",
    "safe_marker_impl": "struct X; impl Send for X{} fn main(){}",
    "named_variant_width": "enum Data<T>{Item{n:T}} fn main(){let _=Data::<u8>::Item{n:2u16};}",
    "unbound_length": "struct S<T>(T); impl<T> S<T> {const N:usize=T::SIZE;} fn main(){}",
    "wrong_length": "trait A{const K:u8;} struct S<T>(T); impl<T:A> S<T>{const N:usize=T::K;} fn main(){}",
    "unmet_length": "trait A{} struct S<T>(T); impl<T:A> S<T>{const N:usize=2;} fn main(){let n=S::<u8>::N;}",
    "recursive_length": "struct S<T>(T); impl<T> S<T>{const N:usize=Self::N;} fn main(){let _=S::<u8>::N;}",
    "wrong_inherited_buffer": """
trait Base { type Buffer; }
trait Child: Base { fn fill(&self, buf: &mut Self::Buffer); }
struct Writer;
impl Base for Writer { type Buffer = u32; }
impl Child for Writer { fn fill(&self, buf: &mut u8) {} }
fn main() {}
""",
    "static_move": "struct S; static X: S = S; fn consume(_: S) {} fn main() {consume(X);}",
    "const_borrow_move": "struct S; const X: S = S; const Y: S = *&X; fn main() {}",
    "copy_drop": "#[derive(Clone)] struct X; impl Copy for X{} impl Drop for X{fn drop(&mut self) {}} fn main(){}",
    "no_clone": "struct X; impl Copy for X{} fn main(){}",
    "bad_copy": "#[derive(Clone)] struct X(String); impl Copy for X{} fn main(){}",
    "no_base_iterator": "struct S; impl DoubleEndedIterator for S { fn next_back(&mut self)->Option<u8>{None} } fn main(){}",
    "iterator_signature": "struct S; impl Iterator for S {type Item=u8; fn next(&mut self)->Option<u8>{None} fn count(&self)->usize{0}} fn main(){}",
    "missing_constant": "trait T {const X:u32;} impl T for u32 {} fn main(){}",
    "wrong_constant": "trait T {const X:u32;} impl T for u32 {const X:u8=1;} fn main(){}",
    "dyn_const": "trait T {const X:u32;} fn reject(_: &dyn T){} fn main(){}",
    "ambiguous_const": "trait A{const X:usize;} trait B{const X:usize;} impl A for u8{const X:usize=1;} impl B for u8{const X:usize=2;} fn main(){let a=[1;u8::X];}",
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
