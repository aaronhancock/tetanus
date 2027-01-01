"""Compare Tetanus async lowering with Rust 2021 and a local one-poll driver."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

# Bind the selected driver paths in the Rust oracle without network or Cargo
# dependencies. Pending is a test failure. No test fixture needs a scheduler.
DRIVER = """
pub fn block_on<F: std::future::Future>(f: F) -> F::Output {
    let mut f = std::pin::pin!(f);
    let mut cx = std::task::Context::from_waker(std::task::Waker::noop());
    match f.as_mut().poll(&mut cx) {
        std::task::Poll::Ready(output) => output,
        std::task::Poll::Pending => panic!("fixture unexpectedly suspended"),
    }
}
pub mod executor { pub use super::block_on; }
pub mod future { pub use super::block_on; }
"""

BORROWED_ITEM = """
use std::future::Future;
async fn step(input: &mut i32) -> i32 {
    print!("poll ");
    *input += 1;
    *input
}
fn build<'a, F, R>(make: F, input: &'a mut i32) -> R
where F: FnOnce(&'a mut i32) -> R, R: Future<Output = i32> {
    make(input)
}
"""

OPAQUE_CAPTURE = """
use std::future::Future;
trait Callback<'a> { type Output; }
impl<'a, F, Task, T> Callback<'a> for F
where F: FnOnce(&'a mut ()) -> Task, Task: Future<Output=T> + 'a {
    type Output = T;
}
fn accept<F, T: 'static>(_: F) where for<'a> F: Callback<'a, Output=T> {}
async fn work(_: &mut ()) -> impl Send {}
fn main() { accept(work); }
"""

PASS = {
    "returned_ready": ("""
use std::future::Future;
mod worker {
    use std::future;
    pub trait Work {
        type Task: future::Future<Output = Box<i32>>;
        fn task(value: i32) -> Self::Task;
    }
    pub struct Worker;
    impl Work for Worker {
        type Task = future::Ready<Box<i32>>;
        fn task(value: i32) -> Self::Task {
            let result = future::ready({ print!("made "); Box::new(value) });
            result
        }
    }
}
fn consume<F: Future<Output = Box<i32>> + Unpin>(value: F) -> i32 {
    *pollster::block_on(value)
}
fn main() {
    use worker::{Work, Worker};
    let value = Worker::task(42);
    print!("poll ");
    println!("{}", consume(value));
}
""", "made poll 42\n"),
    "plain_future_module_import": ("""
mod worker {
    use std::future;
    pub async fn answer() -> u32 { future::ready(42u32).await }
}
fn main() { println!("{}", pollster::block_on(worker::answer())); }
""", "42\n"),
    "enum_variant_imports_in_modules": ("""
mod state {
    pub enum Item { Value(i32), Empty }
}
mod public_api {
    use super::state::Item as Alias;
    pub use Alias::Value as Entry;
    pub use super::state::Item::*;
}
mod worker {
    use super::public_api::{Empty, Entry};
    pub async fn value() -> i32 {
        use super::state::Item::Value as Payload;
        let data = Entry(42);
        match data { Payload(n) => n, Empty => 0 }
    }
}
fn main() { println!("{}", pollster::block_on(worker::value())); }
""", "42\n"),
    "qualified_async_functions": ("""
mod outer {
    pub mod first {
        pub async fn read(value: i32) -> i32 { value + 1 }
    }
    pub mod second {
        pub async fn read(value: i32) -> i32 { value + 20 }
    }
    use self::first::read as one;
    pub async fn both() -> i32 {
        let future = one(1);
        future.await + self::second::read(20).await
    }
}
use outer::both as answer;
fn main() { println!("{}", pollster::block_on(answer())); }
""", "42\n"),
    "scoped_async_imports": ("""
mod first {
    use std::future::ready as make;
    pub async fn read() -> i32 { make(20).await }
}
mod second {
    use std::future::poll_fn as make;
    pub async fn read() -> i32 {
        make(|_cx| std::task::Poll::Ready(22)).await
    }
}
use pollster::block_on as sync_wait;
async fn both() -> i32 { crate::first::read().await + second::read().await }
fn main() { println!("{}", sync_wait(both())); }
""", "42\n"),
    "standard_reexports_with_module_async": ("""
mod shim {
    pub use std::sync::{self, mpsc, Arc};
    pub use std::thread::{self, AccessError};
}
mod task {
    use crate::shim::{mpsc, Arc, AccessError};
    std::thread_local! { static KEY: u32 = const { 42 }; }
    fn ready() -> Result<u32, AccessError> { KEY.try_with(|value| *value) }
    pub async fn value() -> u32 {
        let (tx, rx): (mpsc::Sender<u32>, mpsc::Receiver<u32>) = mpsc::channel();
        tx.send(*Arc::new(ready().unwrap())).unwrap();
        rx.recv().unwrap()
    }
}
fn main() { println!("{}", pollster::block_on(task::value())); }
""", "42\n"),
    "qualified_standard_call_before_async_lookup": ("""
use std::ptr::{self};
struct Reader;
impl Reader { async fn read(&self) -> i32 { 2 } }
struct Other;
impl Other { fn read() -> i32 { 0 } }
fn main() {
    let value = 40;
    let ptr = &value as *const i32;
    let n = unsafe { ptr::read(ptr) };
    let other = unsafe { core::ptr::read(ptr) };
    println!("{} {other}", n);
}
""", "40 40\n"),
    "field_named_like_async_method": ("""
struct Sender { closed: bool }
impl Sender { async fn closed(&self) -> bool { self.closed } }
struct SendError;
impl SendError { fn closed() -> u8 { 1 } }
fn main() {
    let mut sender = Sender { closed: false };
    if !sender.closed { sender.closed = true; }
    println!("{}", sender.closed);
}
""", "true\n"),
    "ordinary_field_method": ("""
struct Holder { value: String }
struct Other;
impl Other { async fn len(&self) -> usize { 12 } }
fn main() {
    let holder = Holder { value: String::from("abc") };
    let other = Other;
    println!("{} {}", holder.value.len(), pollster::block_on(other.len()));
}
""", "3 12\n"),
    "poll_local_drop": ("""
struct Guard<T>(T);
impl<T> Drop for Guard<T> { fn drop(&mut self) { print!("drop "); } }
async fn run() {
    let mut value = Guard(String::from("first"));
    println!("{}", value.0);
    value = Guard(String::from("second"));
    println!("{}", value.0);
    drop(value);
    let _last = Guard(3u32);
    async {}.await;
    print!("awaited ");
}
fn main() {
    drop(run());
    println!("built");
    pollster::block_on(run());
    println!("done");
}
""", "built\nfirst\ndrop second\ndrop awaited drop done\n"),
    "scoped_async_destructor": ("""
mod cleanup { pub fn report() { print!("drop "); } }
async fn run() {
    struct Guard<T>(T);
    impl<T> Drop for Guard<T> { fn drop(&mut self) { cleanup::report(); } }
    let guard = Guard(42i32);
    println!("{}", guard.0);
    drop(guard);
    println!("done");
}
fn main() { pollster::block_on(run()); }
""", "42\ndrop done\n"),
    "qualified_future_arguments": ("""
async fn leaf(n: i32) -> i32 { print!("leaf "); n + 1 }
async fn next(input: impl core::future::Future<Output = i32>) -> i32 {
    input.await + 1
}
fn drive<F: std::future::Future<Output = i32>>(task: F) -> i32 {
    pollster::block_on(task)
}
fn input() -> i32 { print!("arg "); 38 }
fn main() {
    let task = next(next(leaf(input())));
    print!("built ");
    println!("{}", pollster::block_on(task));
    println!("{}", drive(next(next(leaf(39)))));
    drop(next(next(leaf(input()))));
    println!("discarded");
}
""", "arg built leaf 41\nleaf 42\narg discarded\n"),
    "nested_future_layout": ("""
async fn unit() { print!("wrong poll "); }
async fn capture(_: u64, _: u8) -> u32 { print!("wrong poll "); 4 }
async fn next<T: std::future::Future<Output = u32>>(task: T) -> u32 { task.await }
fn input() -> u64 { print!("make "); 7 }
fn main() {
    println!("{} {}", std::mem::size_of_val(&unit()), core::mem::align_of_val(&unit()));
    let size = std::mem::size_of_val(&next(next(capture(input(), 5))));
    let alignment = core::mem::align_of_val(&next(capture(1, 2)));
    let expected = 88;
    assert!(size == expected);
    println!("{size} {alignment}");
}
""", "1 1\nmake 88 8\n"),
    "eager_future_factory": ("""
use std::future::Future;
struct Client(String);
impl Client {
    fn log(&self) { print!("{} ", self.0); }
}
async fn step(n: i32) -> i32 { n + 1 }
fn make(n: i32) -> impl Future<Output = i32> + Send {
    print!("make{n} ");
    let _scratch = std::rc::Rc::new(0);
    let client = Client(String::from("poll"));
    let value: i32 = n + 2;
    async move {
        client.log();
        step(value).await
    }
}
fn relay<F: Future + Send>(future: F) -> F { future }
async fn direct(n: i32) -> i32 { make(n).await }
fn main() {
    let first = make(1);
    let pending = make(2);
    let second = relay(pending);
    drop(first);
    print!("drive ");
    let result = pollster::block_on(second);
    println!("{result}");
    println!("{}", pollster::block_on(direct(3)));
}
""", "make1 make2 drive poll 5\nmake3 poll 6\n"),
    "eager_future_opaque_output": ("""
use std::future::Future;
fn make() -> impl Future + Send {
    print!("make ");
    let n: i32 = 4;
    async move {
        println!("poll {n}");
        n + 1
    }
}
fn main() {
    drop(make());
    let pending = make();
    print!("drive ");
    let _ = pollster::block_on(pending);
}
""", "make make drive poll 4\n"),
    "borrowed_function_item": (BORROWED_ITEM + """
fn main() {
    let mut input = 41;
    let abandoned = build(step, &mut input);
    print!("built ");
    drop(abandoned);
    println!("{input}");
    let future = build(step, &mut input);
    print!("built ");
    let result = pollster::block_on(future);
    println!("{result} {input}");
}
""", "built 41\nbuilt poll 42 42\n"),
    "function_items": ("""
use std::future::Future;
async fn work(n: i32) -> i32 { print!("poll "); n + 1 }
async fn other(n: i32) -> i32 { print!("other "); n * 2 }
fn input(n: i32) -> i32 { print!("arg "); n }
fn call<F, R>(constructor: F, n: i32, drive: bool) -> i32
where F: FnOnce(i32) -> R, R: Future<Output = i32> {
    let future = constructor(input(n));
    print!("built ");
    if drive { pollster::block_on(future) } else { drop(future); 0 }
}
fn main() {
    let constructor = work;
    println!("{}", call(constructor, 41, false));
    println!("{}", call(constructor, 41, true));
    println!("{}", call(other, 21, true));
}
""", "arg built 0\narg built poll 42\narg built other 42\n"),
    "inline_future_arguments": ("""
use std::future::Future;
fn wrap<F: Future>(value: F) -> F { print!("wrap "); value }
fn input() -> String { print!("arg "); String::from("oak") }
async fn run(name: String) -> usize {
    let abandoned = wrap(async { print!("never "); 0usize });
    drop(abandoned);
    let moved = wrap(async move {
        let n = name.len();
        print!("{name} ");
        n + 39
    });
    print!("before ");
    moved.await
}
fn main() { println!("{}", pollster::block_on(run(input()))); }
""", "arg wrap wrap before oak 42\n"),
    "nested_inline_future_arguments": ("""
use std::future::Future;
fn wrap<F: Future>(task: F) -> F { print!("wrap "); task }
fn main() {
    let task = wrap(async {
        print!("outer ");
        wrap(async { print!("inner "); 42 }).await
    });
    print!("before ");
    println!("{}", pollster::block_on(task));
}
""", "wrap before outer wrap inner 42\n"),
    "direct_generic_future_argument": ("""
use std::future::Future;
async fn child(n: i32) -> i32 { print!("poll "); n + 1 }
fn input(n: i32) -> i32 { print!("arg "); n }
fn forward<F: Future<Output = i32>>(_: i32, future: F) -> F {
    print!("forward ");
    future
}
async fn run() -> i32 {
    let abandoned = forward(input(0), child(input(10)));
    drop(abandoned);
    forward(input(1), child(input(41))).await
}
fn main() { println!("{}", pollster::block_on(run())); }
""", "arg arg forward arg arg forward poll 42\n"),
    "inline_future_in_module": ("""
use std::future::Future;
fn wrap<F: Future>(task: F) -> F { print!("wrap "); task }
mod site {
    fn suffix() -> usize { 39 }
    pub fn run() -> usize {
        let text: String = String::from("elm");
        let task = super::wrap(async move { print!("{text} "); text.len() + suffix() });
        print!("before ");
        pollster::block_on(task)
    }
}
fn main() { println!("{}", site::run()); }
""", "wrap before elm 42\n"),
    "shadowed_pin": ("""
mod Box { pub fn pin<F>(future: F) -> F { print!("pin "); future } }
async fn value() -> i32 { 1 }
fn main() { println!("{}", pollster::block_on(Box::pin(value()))); }
""", "pin 1\n"),
    "function_item_frame_layout": ("""
async fn empty() {}
async fn mixed(_: u8, _: u32) {}
fn main() {
    let first = empty;
    let second = mixed;
    let x = first();
    let y = second(1, 2);
    println!("{} {} {}", std::mem::size_of_val(&x), std::mem::size_of_val(&y),
             std::mem::align_of_val(&y));
}
""", "1 8 4\n"),
    "sync_future_consumer": ("""
use std::future::Future;
fn forget<R, Work, F>(_: Work, callback: F, n: i32) -> i32
where Work: Future<Output = R>, F: FnOnce(R) {
    print!("body ");
    n
}
fn drive<R, Work: Future<Output = R>>(job: Work) -> R {
    print!("drive ");
    pollster::block_on(job)
}
async fn work(n: i32) -> (i32,) { print!("poll "); (n + 1,) }
fn input(label: &str, n: i32) -> i32 { print!("{label} "); n }
fn main() {
    let x = forget(work(input("arg", 2)), { |info| println!("{}", info.0) }, input("extra", 8));
    print!("{x} ");
    let x = drive(work(input("ready", 3)));
    println!("{}", x.0);
}
""", "arg extra body 8 ready drive poll 4\n"),
    "generic_send": ("""
use std::future::Future;
use std::pin::Pin;
fn read<T: Sync + Copy>(x: &'static T) -> Pin<Box<dyn Future<Output=T> + Send>> {
    Box::pin(async move { print!("read "); *x })
}
fn fetch<T: Sync + Copy>(x: &'static T) -> impl Future<Output=T> + Send {
    async move { read(x).await }
}
fn main() {
    let future = fetch(&42);
    print!("start ");
    println!("{}", pollster::block_on(future));
}
""", "start read 42\n"),
    "async_callback_mut": ("""
async fn twice(mut f: impl AsyncFnMut() -> i32) -> i32 { f().await + f().await }
fn main() {
    let mut x = 3;
    let n = pollster::block_on(twice(async || { x += 1; x }));
    println!("{} {}", n, x);
}
""", "9 5\n"),
    "async_callback": ("""
use std::future::Future;
async fn drive<Fut: Future>(operation: impl Fn() -> Fut) { operation().await; }
async fn apply(f: impl AsyncFn(i32, i32) -> i32, n: i32) -> i32 { f(5, n).await }
async fn plus(n: i32) -> i32 { n + 1 }
fn main() {
    apply(async |a, b| { print!("never "); a + b }, 1);
    let future = apply(async |a, b| { print!("poll "); plus(a + b).await }, 2);
    print!("start ");
    println!("{}", pollster::block_on(future));
    pollster::block_on(drive(async || { async {}.await; println!("done"); }));
}
""", "start poll 8\ndone\n"),
    "qualified_methods": ("""
trait Later { async fn value(&self) -> i32; }
trait Now { fn value(&self) -> i32; }
struct N(i32);
impl Later for N { async fn value(&self) -> i32 { self.0 + 1 } }
impl Now for N { fn value(&self) -> i32 { self.0 } }
fn main() {
    let n = N(4);
    println!("{} {}", Now::value(&n), pollster::block_on(Later::value(&n)));
}
""", "4 5\n"),
    "mixed_method_receivers": ("""
use std::future::Future;
use std::pin::Pin;
use std::task::{Context, Poll};
trait SyncSend { fn send(&self, value: i32) -> i32; }
struct Mutable;
impl SyncSend for Mutable {
    fn send(&self, value: i32) -> i32 { print!("sync "); value + 1 }
}
impl Mutable {
    async fn send(&mut self, value: i32) -> i32 { print!("wrong "); value }
}
struct Shared;
impl SyncSend for Shared {
    fn send(&self, value: i32) -> i32 { print!("wrong "); value }
}
impl Shared {
    async fn send(&self, value: i32) -> i32 { print!("async "); value + 2 }
}
struct Permit(i32);
impl Permit {
    fn send(self, value: i32) -> i32 { print!("permit "); self.0 + value }
}
struct Builder;
struct Ready(i32);
impl Builder {
    fn send(&self, value: i32) -> Ready { print!("ready "); Ready(value) }
}
impl Future for Ready {
    type Output = i32;
    fn poll(self: Pin<&mut Self>, _: &mut Context<'_>) -> Poll<i32> {
        print!("poll ");
        Poll::Ready(self.0)
    }
}
fn make_permit() -> Permit { print!("receiver "); Permit(10) }
fn argument(n: i32) -> i32 { print!("argument "); n }
async fn run() -> i32 {
    let mut borrower = Mutable;
    let a = borrower.send(argument(1));
    let shared = Shared;
    let b = shared.send(argument(2)).await;
    let c = make_permit().send(argument(3));
    let builder = Builder;
    a + b + c + builder.send(argument(4)).await
}
fn main() { println!("{}", pollster::block_on(run())); }
""", "argument sync argument async receiver argument permit argument ready poll 23\n"),
    "lending_future": ("""
trait Read {
    type Item<'a> where Self: 'a;
    async fn read(&self) -> Self::Item<'_>;
}
struct N(i32);
impl Read for N {
    type Item<'x> = &'x i32 where Self: 'x;
    async fn read(&self) -> Self::Item<'_> { &self.0 }
}
fn main() {
    let n = N(17);
    println!("{}", *pollster::block_on(n.read()));
}
""", "17\n"),
    "parameter_patterns": ("""
#![deny(unused_mut)]
type A = Vec<u32>;
async fn b() {}
async fn sizes((ref a, mut b): (A, A)) -> usize {
    b.push(9);
    a.len() + b.len()
}
async fn sum(((ref a, ref mut b), c): ((i32, i32), i32)) -> i32 {
    *b += *a;
    *b + c
}
async fn append(ref mut xs: A) -> usize {
    xs.push(7);
    xs.len()
}
fn main() {
    let f = sizes((vec![1u32], vec![2u32]));
    println!("{}", pollster::block_on(f));
    println!("{}", pollster::block_on(sum(((2, 3), 4))));
    println!("{}", pollster::block_on(append(vec![1u32])));
}
""", "3\n9\n2\n"),
    "temporary_method_chain": ("""
struct Count { n: i32 }
impl Count {
    fn inc(&mut self) -> &mut Self { self.n += 1; self }
    async fn read(&self) -> i32 { self.n }
}
fn make() -> Count { println!("made"); Count { n: 2 } }
async fn drive() { println!("{}", make().inc().read().await); }
fn main() { pollster::block_on(drive()); }
""", "made\n3\n"),
    "inferred_object_cast": ("""
async fn make() -> Box<dyn Send> {
    println!("poll");
    Box::new(7u32) as _
}
async fn drive() {
    let _ = make().await;
    println!("done");
}
fn main() {
    let unused = make();
    drop(unused);
    pollster::block_on(drive());
}
""", "poll\ndone\n"),
    "literal_slice_result": ("""
async fn words() -> &'static [&'static str] {
    println!("poll");
    &["abc", "de"]
}
fn main() {
    let unused = words();
    drop(unused);
    let data = pollster::block_on(words());
    println!("{} {}", data.len(), data[1]);
}
""", "poll\n2 de\n"),
    "nested_await_in_update": ("""
use std::collections::HashMap;
struct Config{ n:i32, text:String }
fn field()->i32 {println!("field");7}
fn base()->Config {println!("base"); Config{n:2,text:String::from("ok")}}
async fn run()->i32 {
    async fn next(x:i32)->i32{x+1}
    let c=Config{n:field(),..base()};
    let mut map:HashMap<(),i32>=HashMap::new();
    map.insert((),next(c.n).await);
    println!("{}", c.text);
    map[&()]
}
fn main(){
    let _ = run();
    println!("before");
    println!("{}",pollster::block_on(run()));
}
""", "before\nfield\nbase\nok\n8\n"),
    "async_record_default": ("""
#[derive(Default)]
struct Options { retries:u32, data:Option<Box<u8>> }
async fn request() -> Result<u32, String> {
    let opts=Options{data:None,..Default::default()};
    Ok(opts.retries)
}
async fn test() {
    println!("{}", request().await.unwrap());
    assert!(request().await.map(drop).is_ok());
}
fn main(){pollster::block_on(test());}
""", "0\n"),
    "nested_impl": ("""
struct Job;
fn declare() {
    impl Job {
        async fn value() -> u32 { 41 }
    }
}
fn main() { println!("{}", pollster::block_on(Job::value())); }
""", "41\n"),
    "future_reexport": ("""
pub use std::future::{Future, ready};
fn make() -> impl Future<Output = i32> { async { ready(7).await } }
fn main() { println!("{}", pollster::block_on(make())); }
""", "7\n"),
    "boxed_future": ("""
use std::future::Future;
use std::pin::Pin;
async fn step(x: i32) -> i32 { print!("step "); x + 1 }
fn run(x: i32) -> Pin<Box<dyn Future<Output = i32> + Send>> {
    Box::pin(async move { print!("run "); step(x).await })
}
fn arg() -> i32 { print!("arg "); 12 }
fn main() {
    drop(run(arg()));
    let task = run(arg());
    print!("poll ");
    println!("{}", pollster::block_on(task));
}
""", "arg arg poll run step 13\n"),
    "boxed_method": ("""
use std::future::Future;
use std::pin::Pin;
trait Read { async fn fetch(&self) -> i32; }
struct A { n: i32 }
impl Read for A {
    fn fetch(&self) -> Pin<Box<dyn Future<Output = i32> + '_>> {
        Box::pin(async { self.n })
    }
}
fn main() {
    let a = A { n: 7 };
    let task = a.fetch();
    println!("{}", pollster::block_on(task));
}
""", "7\n"),
    "send_task": ("""
fn check<T: Send>(_: T) { print!("ok "); }
fn take(_: impl Send) { print!("drop "); }
async fn outer(x: &u32) { Box::pin(outer(x)).await; }
fn arg() -> i32 { print!("arg "); 5 }
async fn show(n: i32) { print!("bad {}", n); }
fn opaque() -> impl Send { async move { show(42).await; } }
fn main() {
    take(outer(&2));
    check(show(arg()));
    let x = 8;
    let task = async move { show(x).await; };
    check(task);
    take(opaque());
    println!("done");
}
""", "drop arg ok ok drop done\n"),
    "future_return": ("""
fn build(x:u32) -> impl std::future::Future<Output=Option<u32>> {
    async move { print!("poll "); Some(x+1) }
}
fn arg() -> u32 { print!("arg "); 6 }
fn main(){
    let job = build(arg());
    print!("start ");
    println!("{}",pollster::block_on(job).unwrap());
}
""", "arg start poll 7\n"),
    "trait_future": ("""
use std::future::Future;
trait Read { fn read(&self) -> impl Future<Output=i32> + '_; }
trait Ping { async fn ping(&self) -> i32; }
struct A { n:i32 }
impl Read for A { async fn read(&self)->i32 { self.n } }
impl Ping for A { fn ping(&self)->impl Future<Output=i32> { async { self.n+1 } } }
fn main(){
    let a=A{n:4};
    println!("{} {}",pollster::block_on(a.read()),pollster::block_on(a.ping()));
}
""", "4 5\n"),
    "future_argument": ("""
use std::future::Future;
async fn wait<T,F>(task:F)->T where F: Future<Output=T> { task.await }
async fn add<F:Future<Output=i32>>(a:&i32, task:F)->i32 { let b=task.await; *a+b }
async fn take(task:impl Future<Output=i32>)->i32 {task.await}
async fn work(x:i32)->i32 { print!("poll "); x+1 }
fn arg()->i32 { print!("arg ");3 }
fn main(){
    let n=2;
    let first=add(&n,work(arg()));
    let other=async { 4 };
    let second=take(other);
    let unused=wait(work(arg()));
    drop(unused);
    print!("start ");
    let x=pollster::block_on(first);
    let y=pollster::block_on(second);
    let z=pollster::block_on(wait(std::future::ready(8u32)));
    println!("{} {} {}",x,y,z);
}
""", "arg arg start poll 6 4 8\n"),
    "ignored_future": ("""
fn discard<F>(_: F) -> usize { print!("skip "); 2 }
async fn inc(x:i32)->i32 { print!("bad "); x+1 }
fn arg()->i32 { print!("arg "); 3 }
fn main(){
    let mut x=0;
    x+=discard(inc(arg()));
    x+={discard(async { print!("bad "); })};
    println!("{}", x);
}
""", "arg skip skip 4\n"),
    "constrained_lifetime": ("""
trait Handler<'a> { type Packet; async fn handle(self, _: Self::Packet); }
impl<'a> Handler<'a> for () { type Packet = &'a (); async fn handle(self, _: &'a ()) {} }
fn main() {}
""", ""),
    "async_closure": ("""
async fn double(x:i32) -> i32 { x * 2 }
fn arg()->i32 { print!("arg "); 4 }
fn main() {
    let step = async |x:i32| { double(x).await + 1 };
    let mut n = 3;
    let mut bump = async || { n += 1; n };
    let deferred = step(arg());
    let lazy = bump();
    print!("start ");
    let first = pollster::block_on(lazy);
    let _ = async || println!("never");
    println!("{} {} {}", first, pollster::block_on(bump()), pollster::block_on(deferred));
}
""", "arg start 4 5 9\n"),
    "pinned_recursion": ("""
use std::fmt::Debug;
fn main() {
    async fn sum(n:i32)->i32 {
        if n == 0 { 0 } else { n + Box::pin(sum(n-1)).await }
    }
    async fn value()->impl Debug { 4 }
    let future = Box::pin(sum(6));
    let _ = future;
    let moved = future;
    println!("{} {:?}", pollster::block_on(moved), pollster::block_on(value()));
}
""", "21 4\n"),
    "stored_receiver": ("""
struct Counter { n:i32 }
impl Counter { async fn add(&mut self, n:i32) { self.n += n; } }
fn inc(n:i32)->i32 { print!("arg{n} "); n }
fn main() {
    let mut c = Counter { n:7 };
    let unused = c.add(inc(9));
    drop(unused);
    let pending = c.add(inc(3));
    print!("drive ");
    pollster::block_on(pending);
    println!("{}",c.n);
}
""", "arg9 arg3 drive 10\n"),
    "trait_default": ("""
trait Code { async fn code(&self) -> i32 { 203 } }
struct A;
impl Code for A {}
fn main() { let a = A; println!("{}", pollster::block_on(a.code())); }
""", "203\n"),
    "generic": ("""
async fn identity<T>(x:T)->T { print!("poll "); x }
fn arg(x:u64)->u64 { print!("arg{x} "); x }
fn main() {
    let pending = identity(arg(7));
    let other = identity::<u64>(8);
    drop(identity(arg(9)));
    print!("drive ");
    let x = pollster::block_on(pending);
    let y = pollster::block_on(other);
    let z = pollster::block_on(identity::<u64>(2));
    println!("{}", x+y+z);
}
""", "arg7 arg9 drive poll poll poll 17\n"),
    "lifetimes": ("""
async fn total<'a, 'b>(x: &'a i32, y: &'b i32) -> i32 { *x + *y }
fn main() {
    let a = 4;
    let b = 8;
    let task = total(&a, &b);
    let _ = total(&1, &2);
    println!("{}", pollster::block_on(task));
}
""", "12\n"),
    "method": ("""
struct Counter { n:i32 }
impl Counter {
    async fn make(n:i32)->Self { Self { n } }
    async fn get(&self)->i32 { self.n }
    async fn step(&mut self, x:i32)->i32 {
        self.n += x;
        self.get().await
    }
}
fn main() {
    let mut c = pollster::block_on(Counter::make(10));
    let x = pollster::block_on(c.step(4));
    let f = c.get();
    println!("{} {}", x, pollster::block_on(f));
}
""", "14 14\n"),
    "owned_method": ("""
struct Item { n:i32 }
impl Item { async fn run(self, x:i32)->i32 { print!("run "); self.n + x } }
fn arg()->i32 { print!("arg "); 2 }
fn main() {
    let item = Item { n:7 };
    let f = item.run(arg());
    print!("start ");
    println!("{}", pollster::block_on(f));
}
""", "arg start run 9\n"),
    "trait": ("""
trait Reader { async fn read(&self) -> i32; }
struct Data { value: i32 }
impl Reader for Data { async fn read(&self) -> i32 { self.value } }
fn main() {
    let d = Data { value: 21 };
    println!("{}", pollster::block_on(d.read()));
}
""", "21\n"),
    "arguments": ("""
use futures::executor::block_on as launch;
async fn pair(x:i32,y:i32)->i32{print!("{x}{y} "); x + y}
fn arg(x:i32)->i32{print!("[{x}]"); x}
fn main(){
let f=pair(arg(1),arg(2));
let g = async move { let a = (f).await; let b = ((pair(a, a))).await; b };
std::mem::drop(pair(arg(0),arg(9)));
println!("{}",launch(g));
}
""", "[1][2][0][9]12 33 6\n"),
    "out_of_order": ("""
use futures::executor::block_on;
fn trace(x:i32) -> i32 { print!("arg{x} "); x }
async fn fetch(x:i32) -> i32 { print!("poll{x} "); x + 1 }
async fn outer() -> i32 {
    let a = fetch(trace(1));
    let b = fetch(trace(2));
    print!("begin ");
    let y = b.await;
    let x = a.await;
    x + y
}
fn main() {
    let never = fetch(trace(0));
    drop(never);
    let lazy = async { print!("lazy "); outer().await };
    print!("first ");
    println!("{}", block_on(lazy));
}
""", 'arg0 first lazy arg1 arg2 begin poll2 poll1 5\n'),
    "blocks": ("""
use pollster::block_on as drive;
fn main() {
    let mut count = 2;
    let x = async move { print!("m{count} "); count + 1 };
    count += 6;
    let y = async { count += 1; count };
    let z = async { print!("never "); 20 };
    drop(z);
    print!("start ");
    let a = drive(y);
    let b = drive(x);
    println!("{} {} {}", a,b,count);
}
""", 'start m2 9 3 9\n'),
    "nested": ("""
use std::future::ready;
async fn double(x:i32) -> i32 { x * 2 }
fn main() {
    let value = futures_lite::future::block_on(async {
        let x = ready(2).await;
        let y = async { double(x).await + 1 }.await;
        double(ready(y).await).await
    });
    println!("{value}");
}
""", '10\n'),
    "err": ("""
async fn maybe(x:i32) -> Result<i32,&'static str> {
    if x < 0 { Err("negative") } else { Ok(x + 1) }
}
async fn eval(x:i32) -> Result<i32,&'static str> {
    let v = maybe(x).await?;
    let y = std::future::ready(v * 2).await;
    Ok(y)
}
fn main() {
    println!("{:?} {:?}", pollster::block_on(eval(4)), pollster::block_on(eval(-2)));
}
""", 'Ok(10) Err("negative")\n'),
    "discard": ("""
async fn trace(x: i32) { print!("bad{x} "); }
fn arg(x: i32) -> i32 { print!("{x} "); x }
fn main() {
    let _ = trace(arg(1));
    trace(arg(2));
    drop(trace(arg(3)));
    let _unused = async { trace(arg(4)).await; };
    let x = std::future::ready(arg(5));
    print!("done ");
    println!("{}", pollster::block_on(x));
}
""", "1 2 3 5 done 5\n"),
    "branches": ("""
async fn tick(n: &mut i32) -> bool { *n += 1; true }
async fn count() -> i32 {
    let mut n = 0;
    for i in 0..5 {
        if i > 2 && tick(&mut n).await { print!("{i} "); }
    }
    n
}
fn main() { println!("{}", futures::executor::block_on(count())); }
""", "3 4 2\n"),
}

REJECT = {
    "unused_unknown_variant_import": ("""
mod data { pub enum Entry { Present } }
mod test { use super::data::Entry::Missing; }
fn main() {}
""", "unknown variant"),
    "unsafe_named_poller": ("""
mod tasks {
    use std::task::{Context, Poll};
    unsafe fn find(_: &mut Context<'_>) -> Poll<u32> { Poll::Ready(42) }
    pub async fn value() -> u32 { unsafe { std::future::poll_fn(find).await } }
}
fn main() { println!("{}", pollster::block_on(tasks::value())); }
""", "poll_fn requires a safe function item"),
    "private_module_async": ("""
mod private { async fn read() -> i32 { 42 } }
fn main() { println!("{}", pollster::block_on(private::read())); }
""", "private item"),
    "named_poller_shadow": ("""
mod step {
    fn different(_: &mut std::task::Context<'_>) -> std::task::Poll<i32> {
        std::task::Poll::Ready(10)
    }
    pub async fn drive() -> i32 {
        let different = || 42;
        std::future::poll_fn(different).await
    }
}
fn main() { println!("{}", pollster::block_on(step::drive())); }
""", "poll_fn needs a function item"),
    "shadowed_inline_capture_mutability": ("""
use std::future::Future;
fn wrap<F: Future>(task: F) -> F { task }
async fn run(mut n: i32) -> i32 {
    let (n, _) = (4, ());
    wrap(async move { n += 1; n }).await
}
fn main() {}
""", "inline future capture is immutable"),
    "recursive_inline_future": ("""
use std::future::Future;
fn wrap<F: Future>(task: F) -> F { task }
async fn run(n: i32) -> i32 { wrap(async move { run(n).await }).await }
fn main() {}
""", "recursive async calls"),
    "module_inline_capture": ("""
use std::future::Future;
fn wrap<F: Future>(task: F) -> F { task }
mod site {
    fn number() -> i32 { 0 }
    pub fn run() -> i32 {
        let number = || 42;
        pollster::block_on(super::wrap(async { number() }))
    }
}
fn main() { println!("{}", site::run()); }
""", "inline future needs an owned capture"),
    "forwarded_direct_future_loan": ("""
use std::future::Future;
fn forward<F: Future>(task: F) -> F { task }
async fn increment(n: &mut i32) { *n += 1; }
fn main() {
    let make = increment;
    let mut n = 40;
    let pending = forward(increment(&mut n));
    n += 1;
    pollster::block_on(pending);
    println!("{n}");
}
""", "borrowed future requires loan tracking"),
    "recursive_generic_future": ("""
use std::future::Future;
fn forward<F: Future>(task: F) -> F { task }
async fn recur() { forward(recur()).await; }
fn main() {}
""", "recursive"),
    "mixed_trait_ambiguity": ("""
trait Now { fn read(&self) -> i32; }
trait Later { async fn read(&self) -> i32; }
struct Data;
impl Now for Data { fn read(&self) -> i32 { 1 } }
impl Later for Data { async fn read(&self) -> i32 { 2 } }
async fn run() -> i32 { Data.read().await }
fn main() { pollster::block_on(run()); }
""", "ambiguous method"),
    "eager_factory_send_capture": ("""
use std::future::Future;
use std::rc::Rc;
struct Client(Rc<i32>);
impl Client { fn value(&self) -> i32 { *self.0 } }
fn make() -> impl Future<Output = i32> + Send {
    let client = Client(Rc::new(7));
    async move { client.value() }
}
fn main() {}
""", "future is not Send"),
    "eager_factory_opaque_output_hidden": ("""
use std::future::Future;
fn make() -> impl Future + Send {
    let n: i32 = 4;
    async move { println!("{n}"); }
}
fn main() { let _: () = pollster::block_on(make()); }
""", "expected ()"),
    "function_item_opaque_output": ("""
async fn work() -> impl Send { 42i32 }
fn main() {
    let constructor = work;
    let _: i32 = pollster::block_on(constructor());
}
""", "expected i32"),
    "borrowed_function_item_owner_conflict": (BORROWED_ITEM + """
fn main() {
    let mut input = 41;
    let future = build(step, &mut input);
    input += 2;
    drop(future);
}
""", "while exclusively borrowed"),
    "borrowed_function_item_requires_static": (BORROWED_ITEM + """
fn need_static<T: 'static>(_: T) {}
fn main() {
    let mut input = 41;
    let future = build(step, &mut input);
    need_static(future);
}
""", "does not live long enough"),
    "borrowed_function_item_independent_output": (BORROWED_ITEM.replace("FnOnce(&'a mut", "FnOnce(&mut") + """
fn main() {
    let mut input = 41;
    drop(build(step, &mut input));
}
""", "callback output borrows a higher-ranked input"),
    "function_item_frame_clone": ("""
async fn work() {}
fn main() {
    let constructor = work;
    let future = constructor();
    let _ = future.clone();
}
""", "do not implement Clone"),
    "function_item_nested_frame_clone": ("""
async fn work() {}
fn main() {
    let constructor = work;
    let future = Some(constructor());
    let _ = future.clone();
}
""", "do not implement Clone"),
    "function_item_frame_field": ("""
async fn work(x: i32) -> i32 { x }
fn main() {
    let constructor = work;
    let future = constructor(42);
    println!("{}", future.arg0);
}
""", "arg0"),
    "function_item_unpin": ("""
use std::future::Future;
async fn work() -> i32 { 42 }
fn needs_unpin<F, R>(_: F) where F: FnOnce() -> R, R: Future<Output=i32> + Unpin {}
fn main() { needs_unpin(work); }
""", "unsatisfied bound"),
    "function_item_output": ("""
use std::future::Future;
async fn work() -> i32 { 42 }
fn needs_unsigned<F, R>(_: F) where F: FnOnce() -> R, R: Future<Output=u32> {}
fn main() { needs_unsigned(work); }
""", "unsatisfied bound"),
    "sync_consumer_rejects_closure": (
        "use std::future::Future; fn consume<F:Future<Output=i32>>(_:F){} "
        "fn main(){let _ = async {}; consume(||3);}", "future argument"),
    "sync_consumer_checks_callback_output": (
        "use std::future::Future; fn consume<R,T:Future<Output=R>,F:FnOnce(R)>(_:T,_:F){} "
        "fn main(){consume(async{2u32},|_:bool|{});}", "expected u32"),
    "generic_send_without_sync": ("""
use std::future::Future;
fn fetch<T: Send + Copy>(x: &'static T) -> impl Future<Output=T> + Send {
    async move { *x }
}
fn main() {}
""", "future is not Send"),
    "async_callback_result": ("""
async fn apply(f: impl AsyncFn(i32) -> i32) -> i32 { f(5).await }
fn main() { apply(async |n| true); }
""", "expected i32, found bool"),
    "async_callback_sync": ("""
async fn apply(f: impl AsyncFn(i32) -> i32) -> i32 { f(5).await }
fn main() { apply(|n| n); }
""", "expected an async closure argument"),
    "async_callback_once": ("""
async fn apply(f: impl AsyncFnOnce() -> i32) -> i32 { f().await + f().await }
fn main() { apply(async || 3); }
""", "closure has already been consumed"),
    "unsend_capture": ("fn check(_:impl Send){} fn main(){let p=std::ptr::null::<i32>();"
                       "check(async move { let q=p; });}", "future is not Send"),
    "unsend_parameter": ("fn check(_:impl Send){} async fn use_it(_: *const u8){}"
                         "fn main(){check(use_it(std::ptr::null()));}", "Send"),
    "unsend_suspended": ("fn check<T:Send>(_: T){} async fn step() {} async fn work(){"
                         "let p=std::ptr::null::<i32>();step().await;let q=p;}"
                         "fn main(){check(work());}", "future is not Send"),
    "unsend_child": ("fn check(_:impl Send){} async fn step(){let p=std::ptr::null::<i32>();"
                     "pause().await;let _=p;} async fn pause(){}"
                     "fn main(){check(async {step().await;});}", "future is not Send"),
    "opaque_await": ("fn job()->impl Send {async {}} async fn work(){job().await;}fn main(){}",
                     "opaque Send"),
    "boxed_missing_send": ("use std::future::Future;use std::pin::Pin;"
                           "fn f()->Pin<Box<dyn Future<Output=()>>>{Box::pin(async{})}"
                           "fn check(_:impl Send){} fn main(){check(f());}", "establish Send"),
    "boxed_output": ("use std::future::Future; use std::pin::Pin; fn job()->"
                     "Pin<Box<dyn Future<Output=i32>>> { Box::pin(async { false }) } fn main(){}", "expected i32"),
    "future_result": ("use std::future::Future; fn f()->impl Future<Output=u32>{async{false}}"
                      "fn main(){}", "expected u32"),
    "future_capture": ("fn f<'a>(x:&'a str)->impl std::future::Future<Output=()>{async move {let _a=x;}}"
                       "fn main(){}", "captured lifetime"),
    "future_value": ("use std::future::Future; async fn poll<F:Future<Output=u32>>(f:F)->u32{f.await}"
                     "fn main(){let task=poll(async {false});}", "expected u32"),
    "callable_not_future": ("use std::future::Future; async fn poll<F:Future<Output=u32>>(f:F)->u32{f.await}"
                            "fn main(){let task=poll(|| 4u32);}", "known future argument"),
    "future_reuse": ("use std::future::Future; async fn f<F:Future<Output=i32>>(t:F){t.await; t.await;}"
                     "fn main(){}", "already consumed"),
    "future_loan": ("use std::future::Future; async fn poll<F:Future<Output=i32>>(f:F)->i32{f.await}"
                    "fn main(){let mut x=1;let f=poll(async{x});x=2;drop(f);}", "mutable"),
    "unconstrained_lifetime": ("trait Handler {type Packet; async fn handle(self, _: Self::Packet);}"
                               "impl<'a> Handler for () {type Packet=&'a (); async fn handle(self, _: &'a ()) {}}"
                               "fn main(){}", "unconstrained impl lifetime"),
    "receiver_loan": ("struct A{n:i32} impl A {async fn step(&mut self){self.n+=1;}} "
                      "fn main(){let mut a=A{n:0};let f=a.step();a.n=2;drop(f);}", "exclusively borrowed"),
    "moved_frame": ("async fn a(){} fn main(){let f=a();let g=f;drop(f);drop(g);}", "already consumed"),
    "unused_async_body": ("fn main(){let _ = async || { missing(); };}", "missing"),
    "overlapping_calls": ("fn main(){let mut x=0;let mut c=async || {x+=1;};"
                          "let a=c();let b=c();drop(a);drop(b);}", "outstanding future"),
    "invalid_pin": ("async fn f(){Box::pin(4).await;} fn main(){}", "known future"),
    "default_result": ("trait T { async fn f(&self)->String {42} } fn main(){}", "expected String"),
    "dropped_type": ('async fn f<T>(x:T){} fn main(){let _=f::<u32>("bad");}', "expected u32"),
    "generic_count": ("async fn f<T>(x:T){} fn main(){let _=f::<i32,bool>(2);}", "type arguments"),
    "recursive_method": ("struct A; impl A {async fn f(&self){self.f().await;}} fn main(){}", "recursive"),
    "mutable_method": ("struct A; impl A {async fn f(&mut self){}} "
                       "fn main(){let a=A; pollster::block_on(a.f());}", "mutable self"),
    "missing_arg": ("struct A; impl A {async fn f(&self,n:i32){}} "
                    "fn main(){let a=A; let _=a.f();}", "async arguments"),
    "sync_impl": ("trait T{async fn f(&self);} struct A; impl T for A{fn f(&self){}} fn main(){}",
                  "synchronous and async"),
    "loan": ("async fn read(n:&i32)->i32{*n} "
             "fn main(){let mut n=2; let f=read(&n); n=3; let _=pollster::block_on(f);}", "mutable"),
    "loop": ("async fn f() {} fn main() { let p = f(); loop { pollster::block_on(p); } }", "repeating"),
    "capture": ("fn main() { let a = async { 2 }; let b = async move { a.await }; }", "moving"),
    "shadow": ("use pollster::block_on; fn main() { let block_on = |x| 0; block_on(async {}); }", "ambiguous"),
    "drop_owned_input": ("struct S<T>(T); impl<T> Drop for S<T> { fn drop(&mut self) {} } "
                         "async fn f(_: S<i32>) {} fn main() { drop(f(S(1))); }", "requires cancellation"),
    "drop_at_suspension": ("struct S; impl Drop for S { fn drop(&mut self) {} } "
                           "async fn f() { let value = S; let mut seen = false; "
                           "std::future::poll_fn(|cx| if seen { std::task::Poll::Ready(()) } "
                           "else { seen = true; cx.waker().wake_by_ref(); std::task::Poll::Pending }).await; "
                           "drop(value); } "
                           "fn main() { drop(f()); }", "requires cancellation"),
    "drop_owned_block": ("struct S; impl Drop for S { fn drop(&mut self) {} } "
                         "fn main() { let value = S; drop(async move { drop(value); }); }",
                         "requires cancellation"),
    "drop_ready": ("struct S; impl Drop for S { fn drop(&mut self) {} } "
                   "fn main() { let f = std::future::ready(Some(S)); drop(f); drop(async {}); }",
                   "requires cancellation"),
    "drop_implicit_capture": ("struct S; impl Drop for S { fn drop(&mut self) {} } "
                              "fn main() { let value = S; drop(async { drop(value); }); }",
                              "requires cancellation"),
    "drop_implicit_option": ("struct S; impl Drop for S { fn drop(&mut self) {} } "
                             "async fn f() { let _value = Some(S); } fn main() { drop(f()); }",
                             "unsupported in async code"),
    "outside": ("async fn f() {} fn main() { f().await; }", "outside"),
    "escaping": ("async fn f() {} fn main() { let x = f(); unknown(x); }", "future must"),
    "twice": ("async fn f() {} fn main() { let x = f(); pollster::block_on(x); pollster::block_on(x); }", "consumed"),
    "recursive": ("async fn f() { g().await; } async fn g() { f().await; } fn main() {}", "recursive"),
    "entry": ("async fn main() {}", "synchronous main"),
    "pending": ("async fn f() { std::future::pending().await; } fn main() {}", "non-suspending"),
    "dynamic": ("fn main() { pollster::block_on(make_future()); }", "non-suspending"),
    "async_closure": ("fn main() { let f = async || 2; }", "async block"),
    "nested_driver": ("async fn f() { pollster::block_on(async {}); } fn main() {}", "nested"),
    "bad_block": ("fn main() { let _unused = async { missing(); }; }", "missing"),
    "bad_args": ("async fn f(x: i32) {} fn main() { let _ = f(); }", "arguments"),
    "borrow": ("async fn f(x: &mut i32) {} fn main() { let mut x = 0; let _ = f(&mut x); }", "immediate await"),
    "unrecognized": ("async fn f() {} fn main() { other::block_on(f()); }", "unsupported associated item"),
}


def run(*cmd, reject=None):
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if reject is not None:
        if result.returncode <= 0 or reject not in result.stderr:
            raise AssertionError(f"Expected diagnostic containing {reject!r} for {cmd}\n{result.stderr}")
    elif result.returncode:
        raise AssertionError(f"{cmd} failed\n{result.stderr}")
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    tetanus = args.driver.resolve()
    blood = ROOT / ".toolchain/bin/blood"
    if blood.is_file():
        os.environ.setdefault("BLOOD", str(blood))
    with tempfile.TemporaryDirectory(prefix="tetanus-async-") as tmp:
        directory = Path(tmp)
        shim = directory / "driver.rs"
        shim.write_text(DRIVER)
        lib = directory / "libdriver.rlib"
        rustc = [os.environ.get("RUSTC", "rustc"), "--edition=2021", "-Awarnings"]
        run(*rustc, "--crate-type=rlib", shim, "-o", lib)
        for name in ("futures", "futures_lite", "pollster"):
            rustc.extend(["--extern", f"{name}={lib}"])
        for name, (source, expected) in PASS.items():
            path = directory / f"{name}.rs"
            path.write_text(source)
            exe = directory / name
            run(*rustc, path, "-o", exe)
            reference = run(exe)
            actual = run(tetanus, "run", path)
            if reference != expected or actual != reference:
                raise AssertionError(f"{name} expected {expected!r}, Rust {reference!r}, Tetanus {actual!r}")
        for name, (source, reason) in REJECT.items():
            path = directory / f"{name}.rs"
            path.write_text(source)
            run(tetanus, "check", path, reject=reason)
        for precise in (False, True):
            path = directory / "capture_2024.rs"
            path.write_text(OPAQUE_CAPTURE.replace("impl Send", "impl Send + use<>") if precise else OPAQUE_CAPTURE)
            run(rustc[0], "--edition=2024", "--emit=metadata", path, "-o", directory / "capture.rmeta",
                reject=None if precise else "more general")
            run(tetanus, "--edition=2024", "check", path,
                reject=None if precise else "future constructors require a direct call")
    print(f"async passed {len(PASS)} Rust comparisons and {len(REJECT)} diagnostics")


if __name__ == "__main__":
    main()
