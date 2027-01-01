"""Compare local suspension and wakeups with a Rust single-task executor."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

# One task and one notification bit. Never repoll without a notification.
# The Rust reference uses the standard Wake implementation for Waker.
DRIVER = """
use std::sync::{Arc, atomic::{AtomicBool, Ordering}};
use std::task::{Context, Poll, Wake, Waker};
struct Notification(AtomicBool);
impl Wake for Notification {
    fn wake(self: Arc<Self>) { self.0.store(true, Ordering::Release); }
}
pub fn block_on<F: std::future::Future>(f: F) -> F::Output {
    let notified = Arc::new(Notification(AtomicBool::new(false)));
    let waker = Waker::from(notified.clone());
    let mut cx = Context::from_waker(&waker);
    let mut f = std::pin::pin!(f);
    for _ in 0..10_000 {
        match f.as_mut().poll(&mut cx) {
            Poll::Ready(output) => return output,
            Poll::Pending => assert!(notified.0.swap(false, Ordering::AcqRel)),
        }
    }
    panic!("unexpectedly many polls");
}
pub mod executor { pub use super::block_on; }
pub mod future { pub use super::block_on; }
"""

RECORD = """
use std::pin::Pin;
use std::future::Future;
use std::task::{Context, Poll};
struct Countdown { left: i32 }
impl Future for Countdown {
    type Output = i32;
    fn poll(mut self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Self::Output> {
        let n = self.left;
        print!("[{n}]");
        if n == 0 { Poll::Ready(42) } else {
            self.left -= 1;
            cx.waker().wake_by_ref();
            Poll::Pending
        }
    }
}
fn start() -> i32 { print!("init "); 2 }
async fn delay() -> i32 {
    let task = Countdown { left: start() };
    let cancelled = Countdown { left: 9 };
    drop(cancelled);
    print!("before ");
    task.await
}
fn main() { println!(" {}", pollster::block_on(delay())); }
"""

GENERIC_RECORD = """
use std::future::Future;
use std::pin::Pin;
use std::task::{Context, Poll};
struct Borrowed<'a>(&'a u32);
impl Future for Borrowed<'_> {
    type Output = u32;
    fn poll(self: Pin<&mut Self>, _: &mut Context<'_>) -> Poll<Self::Output> {
        Poll::Ready(*self.0)
    }
}
struct Task<T>(T, u32);
impl<T: Copy> Future for Task<T> where T: Unpin {
    type Output = T;
    fn poll(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Self::Output> {
        let state = self.get_mut();
        if state.1 == 0 { Poll::Ready(state.0) }
        else {
            print!("{} ", state.1);
            state.1 -= 1;
            cx.waker().wake_by_ref();
            Poll::Pending
        }
    }
}
fn together<T>(value: T) -> (Task<T>, u8) { (Task(value, 0), 5) }
fn main() {
    let input = 12u32;
    println!("{}", pollster::block_on(Borrowed(&input)));
    println!("{}", pollster::block_on(Task::<u32>(42, 2)));
    println!("{}", pollster::block_on(Task(true, 1)));
    let (task, flag) = together(11u32);
    println!("{} {flag}", task.0);
}
"""

MANUAL_VALUE = """
use std::future::Future;
use std::pin::Pin;
use std::task::{Context, Poll};
#[derive(Clone, Copy)]
struct Item(i32);
impl Future for Item {
    type Output = i32;
    fn poll(self: Pin<&mut Self>, _: &mut Context<'_>) -> Poll<i32> {
        Poll::Ready(self.0)
    }
}
fn pair(n: i32) -> (Item, i32) {
    let item = Item(n);
    (item, item.0)
}
async fn returned() -> i32 {
    let (item, n) = pair(8);
    item.await + n
}
fn main() {
    let (item, value) = pair(7);
    let mut a = Item(item.0 + value);
    let b = a;
    a.0 += 1;
    println!("{} {} {}", pollster::block_on(a), pollster::block_on(b), a.0);
    println!("{} {}", pollster::block_on(returned()), pollster::block_on(pair(9).0));
}
"""

IMPORTS = """
use std::future::poll_fn;
use std::task::Poll;
"""

HELPER_CONTEXT = """
use std::future::{Future, ready};
use std::pin::Pin;
use std::task::{Context, Poll, ready};
fn helper(cx: &mut Context<'_>, count: &mut u32) -> Poll<u32> {
    *count += 1;
    print!("helper{} ", *count);
    if *count == 1 {
        cx.waker().wake_by_ref();
        Poll::Pending
    } else {
        Poll::Ready(*count)
    }
}
struct Task(u32);
impl Future for Task {
    type Output = u32;
    fn poll(mut self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<u32> {
        let first = ready!(helper(cx, &mut self.0));
        let next = std::task::ready!(helper(cx, &mut self.0));
        print!("suffix ");
        Poll::Ready(37 + first + next)
    }
}
async fn immediate() -> u32 { ready(4u32).await }
fn main() {
    println!("{} {}", pollster::block_on(Task(0)), pollster::block_on(immediate()));
}
"""

DISPATCH = """
use std::future::Future;
use std::pin::pin;
use std::task::{Poll,Context,Waker};
trait Read {
    async fn answer(n:i32)->i32 { Self::get(n).await + 1 }
    async fn get(n:i32)->i32 { n * 2 }
}
struct One;
struct Two;
impl Read for One { async fn get(n:i32)->i32 { n + 10 } }
impl Read for Two {}
async fn run()->i32 { One::answer(3).await + Two::answer(4).await }
fn main(){
    let mut f = pin!(run());
    let mut cx = Context::from_waker(Waker::noop());
    let v = loop { match f.as_mut().poll(&mut cx) {
        Poll::Ready(n) => break n + 5,
        Poll::Pending => {}
    } };
    println!("{}",v);
}
"""

REFINED = """
use std::future::Future;
use std::pin::{Pin,pin};
use std::task::{Poll,Context,Waker};
trait Fetch { async fn fetch(&self)->i32; }
#[derive(Clone)]
struct Task(i32);
impl Future for Task {
    type Output=i32;
    fn poll(mut self: Pin<&mut Self>, cx:&mut Context<'_>)->Poll<<Self as Future>::Output> {
        if self.0>0 { print!("{} ", self.0); self.0 -= 1; cx.waker().wake_by_ref(); Poll::Pending }
        else { Poll::Ready(9) }
    }
}
impl Fetch for i32 {
    fn fetch(&self)->impl Future<Output=i32>+Clone { Task(*self) }
}
fn main(){
    let n=2i32;
    let mut f=pin!(n.fetch());
    let mut cx=Context::from_waker(Waker::noop());
    let a=loop { match f.as_mut().poll(&mut cx) {
        Poll::Pending=>{},
        Poll::Ready(n)=>break n
    }};
    println!("{}",a);
}
"""

CHILD_POLL = """
use std::cell::Cell;
use std::future::Future;
use std::pin::Pin;
use std::task::{Context, Poll};
struct Tick { polls: Cell<u32> }
impl Future for Tick {
    type Output = u32;
    fn poll(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<u32> {
        let polls = &self.polls;
        polls.set(polls.get() + 1);
        let n = polls.get();
        print!("child{n} ");
        if n == 1 { cx.waker().wake_by_ref(); Poll::Pending } else { Poll::Ready(42) }
    }
}
struct Wrapper<F> { child: F, polls: Cell<u32> }
impl<F: Future> Future for Wrapper<F> {
    type Output = F::Output;
    fn poll(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Self::Output> {
        let polls = &self.polls;
        polls.set(polls.get() + 1);
        let n = polls.get();
        print!("parent{n} ");
        if n == 1 {
            cx.waker().wake_by_ref();
            return Poll::Pending;
        }
        let child = unsafe { self.map_unchecked_mut(|state| &mut state.child) };
        child.poll(cx)
    }
}
fn main() {
    let wrapped = Wrapper { child: Tick { polls: Cell::new(0) }, polls: Cell::new(0) };
    println!("{}", pollster::block_on(wrapped));
}
"""

OPTION_PROJECTION = """
use std::future::Future;
use std::pin::Pin;
use std::task::{Context, Poll};
struct Task<T> { field: Option<T> }
impl<T: Unpin> Future for Task<T> {
    type Output = bool;
    fn poll(self: Pin<&mut Self>, _: &mut Context<'_>) -> Poll<bool> {
        let state = self.get_mut();
        Poll::Ready(state.field.as_ref().is_some())
    }
}
fn main() {
    let task = Task { field: Some(String::new()) };
    println!("{}", pollster::block_on(task));
}
"""

WAKER_SLOT = """
use std::cell::UnsafeCell;
use std::future::poll_fn;
use std::mem::MaybeUninit;
use std::task::{Context, Poll, Waker};

struct Slot<T>(UnsafeCell<T>);

impl<T> Slot<T> {
    fn with<R>(&self, callback: impl FnOnce(*const T) -> R) -> R {
        callback(self.0.get())
    }
}

struct Task(Slot<MaybeUninit<Waker>>);

impl Task {
    unsafe fn with_task<F, R>(&self, callback: F) -> R where F: FnOnce(&Waker) -> R {
        self.0.with(|slot| {
            let waker: *const Waker = unsafe { (*slot).as_ptr() };
            callback(unsafe { &*waker })
        })
    }
}

fn poll(cx: &mut Context<'_>) -> Poll<(bool, bool, bool)> {
    let task = Task(Slot(UnsafeCell::new(MaybeUninit::new(Waker::noop().clone()))));
    unsafe {
        let same = task.with_task(|w| w.will_wake(cx.waker()));
        let nested = task.with_task(|first| task.with_task(|second| first.will_wake(second)));
        let again = task.with_task(|w| w.will_wake(Waker::noop()));
        task.0.0.into_inner().assume_init().wake();
        Poll::Ready((same, nested, again))
    }
}

fn main() {
    let result = pollster::block_on(poll_fn(poll));
    println!("{} {} {}", result.0, result.1, result.2);
}
"""

MUTABLE_WAKER_SLOT = WAKER_SLOT.replace(
    "    fn with<R>", """    fn with_mut<R>(&self, callback: impl FnOnce(*mut T) -> R) -> R {
        callback(self.0.get())
    }

    fn with<R>""",
).replace(
    "    unsafe fn with_task", """    unsafe fn set_task(&self, incoming: Waker) {
        self.0.with_mut(|slot| unsafe {
            let waker: *mut Waker = (*slot).as_mut_ptr();
            std::ptr::write(waker, incoming);
        });
    }

    unsafe fn take_task(&self) -> Waker {
        self.0.with_mut(|slot| unsafe {
            let waker: *mut Waker = (*slot).as_mut_ptr();
            std::ptr::read(waker)
        })
    }

    unsafe fn drop_task(&self) {
        self.0.with_mut(|slot| {
            let waker: *mut Waker = unsafe { (*slot).as_mut_ptr() };
            unsafe { waker.drop_in_place() };
        });
    }

    unsafe fn with_task""",
).replace(
    "        task.0.0.into_inner().assume_init().wake();",
    """        task.drop_task();
        let next = Waker::noop().clone();
        task.set_task(next);
        let owned = task.take_task();
        println!("{}", owned.will_wake(Waker::noop()));
        owned.wake();
        let _ = task.0.0.into_inner();""",
)

OWNED_CONTEXT_WAKER = MUTABLE_WAKER_SLOT.split("fn poll(cx:", 1)[0].replace(
    "incoming: Waker", "cx: &mut Context<'_>",
).replace(
    "std::ptr::write(waker, incoming);", "std::ptr::write(waker, cx.waker().clone());",
).replace(
    "    unsafe fn with_task", """    unsafe fn same_task(&self, cx: &mut Context<'_>) -> bool {
        unsafe { self.with_task(|waker| waker.will_wake(cx.waker())) }
    }

    unsafe fn with_task""",
) + """
fn main() {
    let task = Task(Slot(UnsafeCell::new(MaybeUninit::<Waker>::uninit())));
    let same = pollster::block_on(poll_fn(|cx| {
        unsafe {
            task.set_task(cx);
            Poll::Ready(task.same_task(cx))
        }
    }));
    let second = pollster::block_on(poll_fn(|cx| {
        Poll::Ready(unsafe { task.same_task(cx) })
    }));
    unsafe {
        task.take_task().wake();
        let _ = task.0.0.into_inner();
    }
    println!("{} {}", same, second);
}
"""

PIN_PROJECTION = """
use std::cell::Cell;
use std::future::Future;
use std::pin::Pin;
use std::task::{Context, Poll};

struct Tick { polls: Cell<u32> }
impl Future for Tick {
    type Output = u32;
    fn poll(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<u32> {
        let polls = &self.polls;
        polls.set(polls.get() + 1);
        let n = polls.get();
        print!("child{n} ");
        if n == 1 { cx.waker().wake_by_ref(); Poll::Pending } else { Poll::Ready(42) }
    }
}

struct Wrap<F> { child: F }
struct Projection<'a, F> { child: Pin<&'a mut F> }
impl<F> Wrap<F> {
    fn project(self: Pin<&mut Self>) -> Projection<'_, F> {
        unsafe {
            let Self { child } = self.get_unchecked_mut();
            Projection { child: (core::pin::Pin::new_unchecked(child)) }
        }
    }
}
impl<F: Future> Future for Wrap<F> {
    type Output = F::Output;
    fn poll(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Self::Output> {
        let me = self.project();
        if let Poll::Ready(ret) = me.child.poll(cx) {
            Poll::Ready(ret)
        } else {
            Poll::Pending
        }
    }
}
fn main() {
    let w = Wrap { child: Tick { polls: Cell::new(0) } };
    println!("{}", pollster::block_on(w));
}
"""

PASS = {
    "pinned_projection": (PIN_PROJECTION, "child1 child2 42\n"),
    "pinned_projection_with_shared_companion": (
        PIN_PROJECTION.replace("impl<F> Wrap<F> {", """
struct ProjectionRef<'a, F> { child: Pin<&'a F> }
impl<F> Wrap<F> {
    fn project_ref(self: Pin<&Self>) -> ProjectionRef<'_, F> {
        unsafe {
            let Self { child } = self.get_ref();
            ProjectionRef { child: (core::pin::Pin::new_unchecked(child)) }
        }
    }
"""), "child1 child2 42\n"),
    "wake_by_ref_function_item_notifies_driver": (
        "use std::task::Waker;\nfn notify(f: impl FnOnce(&Waker), waker: &Waker) { f(waker) }\n"
        + RECORD.replace("cx.waker().wake_by_ref();", "notify(Waker::wake_by_ref, cx.waker());"),
        "init before [2][1][0] 42\n"),
    "owned_context_waker_outlives_driver": (OWNED_CONTEXT_WAKER, "true false\n"),
    "owned_waker_returned_from_poll": ("""
use std::future::poll_fn;
use std::task::{Context, Poll, Waker};
fn clone_waker(cx: &mut Context<'_>) -> Poll<Waker> { Poll::Ready(cx.waker().clone()) }
fn main() {
    let first = pollster::block_on(poll_fn(clone_waker));
    let second = pollster::block_on(poll_fn(clone_waker));
    let same = first.will_wake(&second);
    first.wake();
    drop(second);
    println!("{}", same);
}
""", "false\n"),
    "owned_context_waker_notifies_driver": (
        RECORD.replace("cx.waker().wake_by_ref();", "let waker = cx.waker().clone(); waker.wake();"),
        "init before [2][1][0] 42\n"),
    "mutable_waker_slot_callbacks": (MUTABLE_WAKER_SLOT, "true\nfalse true true\n"),
    "borrowed_waker_slot_callbacks": (WAKER_SLOT, "false true true\n"),
    "borrow_pinned_option": (OPTION_PROJECTION, "true\n"),
    "owned_waker_in_generic_cell": ("""
use std::cell::UnsafeCell;
use std::mem::MaybeUninit;
use std::task::Waker;
struct Slot<T>(UnsafeCell<T>);
struct Task(Slot<MaybeUninit<Waker>>);
fn main() {
    let first = Waker::noop().clone();
    let task = Task(Slot(UnsafeCell::new(MaybeUninit::new(first.clone()))));
    let storage = task.0.0.into_inner();
    let restored = unsafe { storage.assume_init() };
    println!("{}", restored.will_wake(&first));
    restored.wake();
}
""", "true\n"),
    "owned_noop_waker_storage": ("""
use core::mem::MaybeUninit;
use std::task::{Waker as TaskWaker};
fn main() {
    let noop = TaskWaker::noop();
    let _ = noop.clone();
    noop.clone();
    let first = noop.clone();
    let _ = first;
    let before = first.will_wake(noop);
    let storage = MaybeUninit::new(first.clone());
    let restored = unsafe { storage.assume_init() };
    let after = restored.will_wake(&first);
    restored.wake_by_ref();
    restored.wake();
    println!("{} {}", before, after);
}
""", "true true\n"),
    "future_import_with_local_std_module": ("""
mod local {
    mod std {
        pub mod future { pub trait Future { fn result(&self) -> u32; } }
    }
    use std::future::Future;
    struct Value;
    impl Future for Value { fn result(&self) -> u32 { 42 } }
    pub fn value() -> u32 { Value.result() }
}
mod channel {
    use std::future::Future;
    use std::pin::Pin;
    use std::task::{Context, Poll};
    struct Channel;
    impl Future for Channel {
        type Output = u32;
        fn poll(self: Pin<&mut Self>, _: &mut Context<'_>) -> Poll<u32> { Poll::Ready(12) }
    }
}
fn main() { println!("{}", local::value()); }
""", "42\n"),
    "manual_poll_through_standard_reexports": ("""
mod primitives {
    pub use core::future::{Future as AsyncValue, ready};
    pub use core::pin as pinned;
    pub use std::task::{Context as TaskContext, Poll as Status, ready};
}
mod worker {
    use super::primitives::{AsyncValue, pinned::Pin as Pinned, TaskContext, Status, ready};
    struct Value(u32);
    impl AsyncValue for Value {
        type Output = u32;
        fn poll(mut self: Pinned<&mut Self>, cx: &mut TaskContext<'_>) -> Status<u32> {
            self.0 += 1;
            print!("poll{} ", self.0);
            if self.0 == 1 { cx.waker().wake_by_ref(); return Status::Pending; }
            let value = ready!(Status::Ready(40u32));
            Status::Ready(value)
        }
    }
    pub async fn result() -> u32 { Value(0).await + ready(2u32).await }
}
fn main() { println!("{}", pollster::block_on(worker::result())); }
""", "poll1 poll2 42\n"),
    "named_poll_callback": ("""
mod step {
    use std::cell::Cell;
    use std::task::{Context, Poll};
    thread_local! { static COUNT: Cell<u32> = const { Cell::new(0) }; }
    fn advance(cx: &mut Context<'_>) -> Poll<u32> {
        let n = COUNT.with(|slot| { slot.set(slot.get() + 1); slot.get() });
        print!("poll{n} ");
        if n == 1 { cx.waker().wake_by_ref(); Poll::Pending } else { Poll::Ready(42) }
    }
    pub async fn drive() -> u32 { std::future::poll_fn(advance,).await }
}
fn main() { println!("{}", pollster::block_on(step::drive())); }
""", "poll1 poll2 42\n"),
    "delegated_child_poll": (CHILD_POLL, "parent1 parent2 child1 parent3 child2 42\n"),
    "delegated_child_ready_pattern": (
        CHILD_POLL.replace(
            "let child = unsafe { self.map_unchecked_mut(|state| &mut state.child) };\n        child.poll(cx)",
            """if let Poll::Ready(value) = unsafe { self.map_unchecked_mut(|state| &mut state.child) }.poll(cx) {
            print!("ready ");
            Poll::Ready(value)
        } else {
            Poll::Pending
        }""",
        ),
        "parent1 parent2 child1 parent3 child2 ready 42\n",
    ),
    "nested_delegated_child_poll": (
        CHILD_POLL.replace(
            "child: Tick { polls: Cell::new(0) }",
            "child: Wrapper { child: Tick { polls: Cell::new(0) }, polls: Cell::new(0) }",
        ).replace(
            "let child = unsafe { self.map_unchecked_mut(|state| &mut state.child) };\n        child.poll(cx)",
            "unsafe { self.map_unchecked_mut(|state| &mut state.child) }.poll(cx)",
        ),
        "parent1 parent2 parent1 parent3 parent2 child1 parent4 parent3 child2 42\n",
    ),
    "forward_poll_context": (HELPER_CONTEXT, "helper1 helper2 helper3 suffix 42 4\n"),
    "forward_poll_fn_context": (HELPER_CONTEXT.split("struct Task", 1)[0] + """
fn main() {
    let mut count = 0u32;
    let task = std::future::poll_fn(|cx| {
        let value = ready!(helper(cx, &mut count));
        print!("suffix ");
        if value == 2 { return Poll::Ready(40 + value); }
        Poll::Ready(0u32)
    });
    println!("{} {count}", pollster::block_on(task));
}
""", "helper1 helper2 suffix 42 2\n"),
    "trait_override": (DISPATCH, "28\n"),
    "refined_clone": (REFINED, "2 1 9\n"),
    "refined_concrete": (REFINED.replace("impl Future<Output=i32>+Clone", "Task"), "2 1 9\n"),
    "records": (RECORD, "init before [2][1][0] 42\n"),
    "generic_records": (GENERIC_RECORD, "12\n2 1 42\n1 true\n11 5\n"),
    "generic_future_wrapper": ("""
use std::cell::Cell;
use std::future::Future;
use std::pin::Pin;
use std::task::{Context, Poll};
struct Cancel<F: Future> { future: F, count: Cell<i32> }
fn notify(cx: &mut Context<'_>) { cx.waker().wake_by_ref(); }
impl<F> Future for Cancel<F> where F: Future {
    type Output = i32;
    fn poll(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<i32> {
        let count = &self.count;
        if count.get() == 0 { Poll::Ready(42) }
        else {
            print!("pending ");
            count.set(0);
            notify(cx);
            Poll::Pending
        }
    }
}
fn wrap<F: Future>(future: F) -> Cancel<F> { Cancel { future, count: Cell::new(1) } }
async fn child() -> i32 { print!("wrong "); 0 }
async fn run() -> i32 { wrap(child()).await }
fn main() { println!("{}", pollster::block_on(run())); }
""", "pending 42\n"),
    "manual_future_as_value": (MANUAL_VALUE, "15 14 15\n16 9\n"),
    "uncalled_generic_poll": (GENERIC_RECORD.split("fn main()", 1)[0] + "fn main() {}\n", ""),
    "projection": (RECORD.replace("mut self:", "self:")
                   .replace("let n = self.left;", "let this = self.get_mut(); let n = this.left;")
                   .replace("self.left -=", "this.left -="), "init before [2][1][0] 42\n"),
    "deferred": (IMPORTS + """
fn main() {
    let mut count = 0;
    let f = poll_fn(|cx| {
        count += 1;
        print!("p{count} ");
        if count < 4 {
            cx.waker().wake_by_ref();
            cx.waker().wake_by_ref();
            Poll::Pending
        } else { Poll::Ready(count * 3) }
    });
    let cancelled = poll_fn(|_| { print!("bad"); Poll::Ready(0) });
    drop(cancelled);
    print!("created ");
    let result = futures::executor::block_on(f);
    println!("{result} {count}");
}
""", "created p1 p2 p3 p4 12 4\n"),
    "captured": ("""
fn main() {
    let mut n = 4;
    let f = std::future::poll_fn(move |cx| {
        n += 1;
        print!("{n} ");
        if n < 7 { cx.waker().clone().wake(); return std::task::Poll::Pending; }
        std::task::Poll::Ready(n)
    });
    n += 42;
    println!("{} {n}", pollster::block_on(f));
}
""", "5 6 7 7 46\n"),
    "sequential": (IMPORTS + """
async fn add(mut n: i32) -> i32 {
    let x = poll_fn(|cx| {
        n += 1;
        print!("{n} ");
        if n >= 3 { return Poll::Ready(n); }
        cx.waker().wake_by_ref();
        Poll::Pending
    }).await;
    x + n
}
fn main() {
    let task = async { add(0).await + add(1).await };
    println!("{}", futures_lite::future::block_on(task));
}
""", "1 2 3 2 3 12\n"),
    "nested_imports": ("""
use std::{future::{poll_fn as suspend, ready}, task::Poll::{Ready as Return, Pending}};
async fn run() -> i32 {
    let mut x = ready(4).await;
    suspend(|cx| {
        x += 2;
        if x < 9 { cx.waker().wake_by_ref(); Pending } else { Return(x) }
    }).await
}
fn main() { println!("{}", pollster::block_on(run())); }
""", "10\n"),
    "matching": (IMPORTS + """
fn main() {
    let mut n = 0;
    let f = poll_fn(|cx| {
        n += 1;
        match n {
            1 => { cx.waker().wake_by_ref(); Poll::Pending },
            _ => Poll::Ready(n)
        }
    });
    println!("{}", pollster::block_on(f));
}
""", "2\n"),
    "nested_driver_waker_identity": ("""
use std::future::poll_fn;
use std::task::{Context, Poll, Waker};

fn with_waker<F, R>(waker: &Waker, f: F) -> R where F: FnOnce(&Waker) -> R {
    f(waker)
}

fn outer(cx: &mut Context<'_>) -> Poll<(bool, bool, bool)> {
    let noop = Waker::noop().clone();
    let same = with_waker(&noop, |waker| waker.will_wake(cx.waker()));
    let nested = pollster::block_on(poll_fn(|inner| {
        Poll::Ready(inner.waker().will_wake(cx.waker()))
    }));
    Poll::Ready((same, nested, cx.waker().will_wake(cx.waker())))
}

fn main() {
    let result = pollster::block_on(poll_fn(outer));
    println!("{} {} {}", result.0, result.1, result.2);
}
""", "false false true\n"),
    "forwarded_poll_waker_identity": ("""
use std::future::{poll_fn, Future};
use std::task::{Poll, Waker};
async fn run<F: Future<Output = bool>>(future: F) -> bool { future.await }
fn main() {
    let input = poll_fn(|cx| Poll::Ready(Waker::noop().will_wake(cx.waker())));
    println!("{}", pollster::block_on(run(input)));
}
""", "false\n"),
    "manual_waker_identity": ("""
use std::future::{poll_fn, Future};
use std::pin::Pin;
use std::task::{Context, Poll, Waker};

struct Watch(u32);
impl Future for Watch {
    type Output = bool;
    fn poll(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<bool> {
        Poll::Ready(Waker::noop().will_wake(cx.waker()))
    }
}

fn main() {
    let mut cx = Context::from_waker(Waker::noop());
    let callback = poll_fn(|cx| Poll::Ready(Waker::noop().will_wake(cx.waker())));
    let mut callback = Box::pin(callback);
    let found = loop {
        match callback.as_mut().poll(&mut cx) {
            Poll::Ready(same) => break same,
            Poll::Pending => {}
        }
    };
    let mut future = Box::pin(Watch(1));
    let explicit = loop {
        match future.as_mut().poll(&mut cx) {
            Poll::Ready(same) => break same,
            Poll::Pending => {}
        }
    };
    println!("{} {} {}", found, explicit, pollster::block_on(Watch(2)));
}
""", "true true false\n"),
    "ready": (IMPORTS + """
fn main() {
    let first = poll_fn(|_| Poll::Ready(21));
    let second = poll_fn(|_| Poll::Ready(10));
    println!("{} {}", pollster::block_on(second), pollster::block_on(first));
}
""", "10 21\n"),
}

# Some of these are valid Rust that requires an external wake or ownership
# rules outside the supported subset. They must never become a busy loop.
REJECT = {
    "pinned_projection_requires_a_valid_binding": (
        PIN_PROJECTION.replace("let me =", "let crate =").replace("me.child", "crate.child"),
        "expected a module or item name"),
    "pinned_projection_requires_method_bounds": (
        PIN_PROJECTION.replace("impl<F> Wrap<F>", "impl<F: Unpin> Wrap<F>"),
        "pinned projection requires Unpin"),
    "pinned_projection_cannot_extend_receiver_lifetime": (
        PIN_PROJECTION.replace("-> Projection<'_, F>", "-> Projection<'static, F>"),
        "projected field lifetime must follow the pinned receiver"),
    "callback_cannot_reuse_waker_written_into_slot": (
        MUTABLE_WAKER_SLOT.replace("        });\n    }\n\n    unsafe fn take_task",
                                   "        });\n        incoming.wake();\n    }\n\n    unsafe fn take_task"),
        "use after drop"),
    "waker_slot_mutation_requires_unsafe": (
        MUTABLE_WAKER_SLOT.replace("unsafe { waker.drop_in_place() };", "waker.drop_in_place();")
        .replace("unsafe fn drop_task", "fn drop_task"),
        "Waker pointer access requires unsafe"),
    "waker_slot_mutation_requires_mutable_pointer": (
        MUTABLE_WAKER_SLOT.replace("self.0.with_mut(|slot| {", "self.0.with(|slot| {")
        .replace("let waker: *mut Waker = unsafe { (*slot).as_mut_ptr() };",
                 "let waker: *const Waker = unsafe { (*slot).as_ptr() };"),
        "waker slot operation requires a mutable pointer"),
    "waker_slot_borrow_cannot_escape": (
        WAKER_SLOT.replace("let again = task.with_task(|w| w.will_wake(Waker::noop()));",
                           "let escaped: &'static Waker = task.with_task(|w| w);\n"
                           "        let again = escaped.will_wake(Waker::noop());"),
        "inferred callback result may borrow a temporary argument"),
    "waker_callback_dereference_requires_lexical_unsafe": (
        WAKER_SLOT.replace("unsafe fn with_task", "fn with_task").replace(
            "unsafe { (*slot).as_ptr() }", "(*slot).as_ptr()"),
        "dereferencing a raw pointer requires unsafe"),
    "poll_waker_cannot_escape": ("""
use std::future::poll_fn;
use std::task::{Context, Poll, Waker};
fn escape(cx: &mut Context<'_>) -> Poll<&'static Waker> {
    let owned = cx.waker().clone();
    drop(owned);
    Poll::Ready(cx.waker())
}
fn main() { let _ = pollster::block_on(poll_fn(escape)); }
""", "a poll context cannot escape its callback"),
    "move_pinned_option": (
        OPTION_PROJECTION.replace("state.field.as_ref().is_some()", "{ let moved = state.field; moved.is_some() }"),
        "moving a pinned field requires Copy"),
    "shared_waker_cannot_be_consumed": (
        "fn main() { std::task::Waker::noop().wake(); }", "wake requires an owned Waker"),
    "read_waker_storage_requires_unsafe": (
        "fn main() { let slot = std::mem::MaybeUninit::new(std::task::Waker::noop().clone()); "
        "let _ = slot.assume_init(); }", "reading storage requires unsafe"),
    "pin_projection_requires_unsafe": (
        CHILD_POLL.replace("unsafe { self.map_unchecked_mut(|state| &mut state.child) }",
                           "self.map_unchecked_mut(|state| &mut state.child)"),
        "expected an unsafe field projection",
    ),
    "projected_pin_consumed_by_poll": (
        CHILD_POLL.replace("child.poll(cx)", "child.poll(cx); child.poll(cx)"),
        "projected pinned child must be polled once",
    ),
    "context_fields_are_private": (
        HELPER_CONTEXT.replace("*count += 1;", "cx.woken = false; *count += 1;"), "no field 'woken'"),
    "poll_consumes_noncopy_record": (
        MANUAL_VALUE.split("fn pair(", 1)[0].replace("#[derive(Clone, Copy)]\n", "") +
        """fn main() {
    let item = Item(1);
    let value = pollster::block_on(item);
    println!("{} {}", value, item.0);
}
""", "use of moved value"),
    "generic_poll_requires_unpin": (GENERIC_RECORD.replace(" where T: Unpin", ""), "requires Unpin"),
    "generic_poll_cannot_move": (GENERIC_RECORD.replace("impl<T: Copy>", "impl<T>"), "requires Copy"),
    "wrong_default_argument": (DISPATCH.replace("get(n).await", "get(true).await"), "expected i32"),
    "overridden_wrong_result": (DISPATCH.replace("n * 2", "false").replace("impl Read for Two {}",
        "impl Read for Two { async fn get(n:i32)->i32 { n } }"), "expected i32"),
    "missing_clone": (REFINED.replace("#[derive(Clone)]", ""), "does not implement Clone"),
    "wrong_output": (REFINED.replace("Output=i32>", "Output=i64>"), "expected i64"),
    "bad_projection": (REFINED.replace("as Future", "as Send"), "expected Future projection"),
    "immutable_pin": (REFINED.replace("let mut f", "let f"), "mutable pinned future"),
    "missing_future_import": (DISPATCH.replace("use std::future::Future;", ""), "Future in scope"),
    "pending_effect": (DISPATCH.replace("Pending => {}", "Pending => { panic!() }"), "empty Pending"),
    "unwoken": (RECORD.replace("cx.waker().wake_by_ref();", ""), "local wake"),
    "bad_receiver": (RECORD.replace("Pin<&mut Self>", "Pin<&Self>"), "mut"),
    "wrong_output": (RECORD.replace("Poll<Self::Output>", "Poll<bool>"), "expected i32"),
    "bad_result": (RECORD.replace("Ready(42)", 'Ready(true)'), "i32"),
    "fallthrough": (IMPORTS + """
fn main() { let f = poll_fn(|_| { if false { return Poll::Ready(1); } }); }
""", "every poll path"),
    "bad_ready": (IMPORTS + """
fn main() { let f = poll_fn(|_| Poll::Ready(1, 2)); }
""", "one value"),
    "bad_parameter": (IMPORTS + """
fn main() { let f = poll_fn(|| Poll::Ready(2)); }
""", "context argument"),
    "double_poll": (IMPORTS + """
fn main() { let f = poll_fn(|_| Poll::Ready(1)); pollster::block_on(f); pollster::block_on(f); }
""", "consumed"),
    "hidden_error": (IMPORTS + """
fn main() { let f = poll_fn(|_| Poll::Ready(unknown())); drop(f); }
""", "unknown"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    tetanus = parser.parse_args().driver.resolve()
    if (ROOT / ".toolchain/bin/blood").is_file():
        os.environ.setdefault("BLOOD", str(ROOT / ".toolchain/bin/blood"))
    with tempfile.TemporaryDirectory(prefix="tetanus-polling-") as tmp:
        root = Path(tmp)

        def run(*cmd, reject=None, timeout=45):
            p = subprocess.run(cmd, cwd=root, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
            if reject:
                if p.returncode != 1 or reject.encode() not in p.stderr or b"blood trap:" in p.stderr:
                    raise AssertionError((cmd, reject, p))
            elif p.returncode:
                raise AssertionError((cmd, p))
            return p.stdout, p.stderr

        (root / "driver.rs").write_text(DRIVER)
        rustc = [os.environ.get("RUSTC", "rustc"), "--edition=2021", "-Awarnings"]
        run(*rustc, "--crate-type=rlib", "driver.rs", "-o", "libdriver.rlib")
        for name in ("futures", "pollster", "futures_lite"):
            rustc.extend(["--extern", f"{name}=libdriver.rlib"])
        for name, (source, expected) in PASS.items():
            src = root / (name + ".rs")
            src.write_text(source)
            run(*rustc, src, "-o", "reference")
            run(tetanus, "build", src, "-o", "translated")
            reference = run("./reference", timeout=5)
            result = run("./translated", timeout=5)
            if reference != (expected.encode(), b"") or result != reference:
                raise AssertionError((name, expected, reference, result))
        for name, (source, message) in REJECT.items():
            src = root / (name + ".rs")
            src.write_text(source)
            run(tetanus, "check", src, reject=message)
        # These operations would use uninitialized storage in Rust.
        for name, source, guard in (
            ("uninitialized_waker_slot", WAKER_SLOT.replace(
                "MaybeUninit::new(Waker::noop().clone())", "MaybeUninit::<Waker>::uninit()",
            ), b"tt_waker_snapshot"),
            ("double_drop_waker_slot", MUTABLE_WAKER_SLOT.replace(
                "task.drop_task();", "task.drop_task();\n        task.drop_task();",
            ), b"tt_waker_take"),
        ):
            src = root / (name + ".rs")
            src.write_text(source)
            result = subprocess.run([tetanus, "run", src], cwd=root, capture_output=True, timeout=45)
            if not result.returncode or b"assertion_failed" not in result.stderr or guard not in result.stderr:
                raise AssertionError(result)
    print(f"Polling futures: {len(PASS)} Rust runtime matches, {len(REJECT)} rejected cases, 2 guard checks")


if __name__ == "__main__":
    main()
