"""Compare shared graphs, interior mutability and thread-local storage with rustc."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from textwrap import dedent

ROOT = Path(__file__).resolve().parents[1]

PROGRAMS = {
    "closure_owns_record_with_shared_field_and_destructor": """
        use std::rc::Rc;
        struct Guard(Rc<i32>);
        impl Drop for Guard {
            fn drop(&mut self) { println!("drop"); }
        }
        fn main() {
            let guard = Guard(Rc::new(42));
            let show = move || println!("{:?}", guard.0);
            show();
            show();
            println!("end");
        }
    """,
    "arc_last_owner_drops_payload_after_replacing_optional_field": """
        use std::sync::Arc;
        struct Guard<T> { value: T }
        impl<T> Drop for Guard<T> {
            fn drop(&mut self) { println!("last"); }
        }
        struct Envelope<T> { inner: Option<Arc<T>> }
        impl<T> Envelope<T> {
            fn clear(&mut self) { self.inner = None; }
        }
        fn main() {
            let payload = Arc::new(Guard { value: 42u32 });
            let mut envelope = Envelope { inner: Some(payload.clone()) };
            envelope.clear();
            println!("{}", payload.value);
            envelope.inner = Some(payload.clone());
            drop(payload);
            println!("held");
            envelope.clear();
            println!("end");
        }
    """,
    "generic_enum_takes_drop_obligation": """
        use std::cell::Cell;
        use std::marker::PhantomData;
        struct Guard(Cell<i32>, PhantomData<i32>);
        impl Drop for Guard {
            fn drop(&mut self) { println!("drop {}", self.0.get()); }
        }
        enum Reply<T> { Ready(T), Empty }
        fn send(ok: bool) -> Reply<Guard> {
            let item = Guard(Cell::new(33), PhantomData);
            item.0.set(42);
            if ok { Reply::Ready(item) } else { Reply::Empty }
        }
        fn main() {
            let first = send(true);
            println!("returned");
            let second = send(false);
            println!("end");
        }
    """,
    "arc_record_field_and_method_order": """
        use std::sync::Arc;
        use std::sync::atomic::{AtomicUsize, Ordering};

        struct Stats { count: AtomicUsize, label: u32 }
        impl Stats {
            fn bump(&self) -> usize { self.count.fetch_add(1, Ordering::Relaxed) }
        }
        fn main() {
            let first = Arc::new(Stats { count: AtomicUsize::new(40), label: 9 });
            let second = first.clone();
            println!("{} {} {} {}", first.label, first.bump(),
                second.count.fetch_add(1, Ordering::SeqCst), first.count.load(Ordering::Acquire));
            let worker = first.clone();
            let previous = std::thread::spawn(move || worker.count.fetch_add(2, Ordering::AcqRel)).join().unwrap();
            println!("{} {}", previous, first.count.load(Ordering::Acquire));
        }
    """,
    "arc_record_option_cell_with_multiple_owners": """
        use std::cell::UnsafeCell;
        use std::sync::Arc;

        struct Slot<T>(UnsafeCell<T>);
        impl<T> Slot<T> {
            fn new(value: T) -> Slot<T> { Slot(UnsafeCell::new(value)) }
            fn with_mut<R>(&self, f: impl FnOnce(*mut T) -> R) -> R { f(self.0.get()) }
        }
        struct State<T> { slot: Slot<Option<T>> }
        impl<T> State<T> {
            fn take(&self) -> Option<T> { self.slot.with_mut(|p| unsafe { (*p).take() }) }
        }
        fn main() {
            let first: Arc<State<i32>> = Arc::new(State { slot: Slot::new(None) });
            let second = first.clone();
            first.slot.with_mut(|p| unsafe { *p = Some(42); });
            let n = second.take().unwrap();
            println!("{} {}", n, first.take().is_some());
        }
    """,
    "arc_option_field_borrow_keeps_original_atomic": """
        use std::sync::Arc;
        use std::sync::atomic::{AtomicUsize, Ordering};

        struct Stats { count: AtomicUsize }
        fn bump(value: &AtomicUsize) -> usize { value.fetch_add(2, Ordering::Relaxed) }
        fn try_bump(owner: &Option<Arc<Stats>>) -> Result<usize, u8> {
            let result = if let Some(shared) = owner.as_ref() {
                Ok(bump(&shared.count))
            } else {
                Err(7)
            };
            let _ = 0;
            result
        }
        fn main() {
            let first = Arc::new(Stats { count: AtomicUsize::new(40) });
            let second = Some(first.clone());
            let before = try_bump(&second).unwrap();
            let empty_owner: Option<Arc<Stats>> = None;
            let empty = try_bump(&empty_owner).unwrap_err();
            println!("{} {} {} {}", before, first.count.load(Ordering::Relaxed), Arc::strong_count(&first), empty);
        }
    """,
    "unsafe_cell_option_through_generic_pointer_callbacks": """
        use std::cell::UnsafeCell;

        struct Slot<T>(UnsafeCell<T>);
        impl<T> Slot<T> {
            fn new(value: T) -> Slot<T> { Slot(UnsafeCell::new(value)) }
            fn with<R>(&self, f: impl FnOnce(*const T) -> R) -> R { f(self.0.get()) }
            fn with_mut<R>(&self, f: impl FnOnce(*mut T) -> R) -> R { f(self.0.get()) }
        }
        struct State<T> { value: Slot<Option<T>> }
        impl<T> State<T> {
            fn set(&self, value: T) { self.value.with_mut(|p| unsafe { *p = Some(value); }); }
            fn take(&self) -> Option<T> { self.value.with_mut(|p| unsafe { (*p).take() }) }
            fn has_value(&self) -> bool { self.value.with(|p| unsafe { (*p).is_some() }) }
        }
        fn main() {
            let a: State<String> = State { value: Slot::new(None) };
            let b: State<String> = State { value: Slot::new(None) };
            a.set(String::from("old"));
            a.set(String::from("ab"));
            b.set(String::from("cd"));
            a.value.with_mut(|p| unsafe { *p = a.take(); });
            let first = a.value.0.into_inner().unwrap();
            let second = b.take().unwrap();
            println!("{} {}", first + &second, b.has_value());
        }
    """,
    "unsafe_cell_option_copy_and_scope_exit": """
        use std::cell::UnsafeCell;
        fn main() {
            let initial = Some(3u32);
            let a = UnsafeCell::new(initial);
            let b = UnsafeCell::new(initial);
            let p = a.get();
            println!("{} {}", initial.unwrap(), unsafe { (*p).is_some() });
            unsafe { *p = Some(4); }
            println!("{}", b.into_inner().unwrap());
            println!("{}", a.into_inner().unwrap());
        }
    """,
    "thread_local_qualified_macro_and_late_initializer": """
        use std::cell::Cell;
        use std::thread::{self, AccessError};

        macro_rules! key {
            ($($item:tt)+) => { ::std::thread_local! { $($item)+ } }
        }

        struct Context { budget: Cell<Budget> }
        key! {
            static CONTEXT: Context = const {
                Context { budget: Cell::new(Budget::initial()) }
            };
        }

        fn budget<R>(f: impl FnOnce(&Cell<Budget>) -> R) -> Result<R, AccessError> {
            CONTEXT.try_with(|ctx| f(&ctx.budget))
        }

        #[derive(Clone, Copy)]
        struct Budget(Option<u8>);
        impl Budget { const fn initial() -> Budget { Budget(None) } }

        fn add(amount: u8) -> u8 {
            budget(|slot| {
                let before = budget(|nested| nested.get().0.unwrap_or(1)).unwrap();
                slot.set(Budget(Some(before + amount)));
                slot.get().0.unwrap()
            }).unwrap()
        }

        fn nested_error() -> Result<Result<(), u8>, AccessError> {
            CONTEXT.try_with(|ctx| Err(ctx.budget.get().0.unwrap()))
        }

        fn main() {
            let main = add(2);
            let first = thread::spawn(|| add(5)).join().unwrap();
            let second = thread::spawn(|| add(7)).join().unwrap();
            let last = add(1);
            println!("{} {} {} {}", main, first, second, last);
            println!("{}", nested_error().unwrap().unwrap_err());
        }
    """,
    "thread_local_isolation": """
        use std::cell::Cell;
        use std::thread;
        use std::thread::AccessError;
        ::std::thread_local! {
            static COUNT: Cell<u32> = const { Cell::new(7) };
            static BASE: u32 = const { 3 };
            static NEGATIVE: i8 = const { -1 };
        }
        fn read() -> Result<u32, AccessError> {
            COUNT.try_with(|slot| slot.get())
        }
        fn step(amount: u32) -> u32 {
            COUNT.with(|slot| {
                // Nested access to the same key must not hold a backend lock.
                let before = read().unwrap();
                slot.set(before + amount);
                slot.get()
            })
        }
        fn main() {
            let local = step(BASE.with(|n| *n));
            let first = thread::spawn(move || step(8)).join().unwrap();
            let second = thread::spawn(move || step(5)).join().unwrap();
            println!("{local} {first} {second} {} {}", read().unwrap(), NEGATIVE.with(|n| *n));
        }
    """,
    "cell_reexport": """
        mod facade {
            mod base { pub use core::*; }
            pub use self::base::cell::{Cell, RefCell};
        }
        use facade::Cell;
        fn main() {
            let n: Cell<u32> = core::cell::Cell::new(42);
            let v = facade::RefCell::new(2);
            println!("{}", n.get()+*v.borrow());
        }
    """,
    "cell_alias": """
        use std::cell::Cell;
        fn bump(n:&Cell<i32>) { n.set(n.get()+1); }
        fn main() {
            let a=Cell::new(4);
            let b=&a;
            bump(b);
            let c=a.clone();
            let old=a.replace(11);
            println!("{} {} {:?} {}", old, b.get(), a, c.get());
            c.swap(&a);
            a.swap(&a);
            println!("{} {} {}", c.take(), c.get(), a.get());
            let text=Cell::new(String::from("first"));
            println!("{} {}", text.replace(String::from("second")), text.take());
        }
    """,
    "move_cell": """
        use std::cell::Cell;
        fn consume(n:Cell<i32>) -> i32 { let moved=n; moved.get() }
        fn main() {
            let c=Cell::new(7);
            println!("{}",consume(c));
        }
    """,
    "nested_drop": """
        use std::cell::Cell;
        struct Mark<'a>(&'a Cell<i32>,i32);
        impl<'a> Drop for Mark<'a> {
            fn drop(&mut self) { self.0.set(self.0.get()*10+self.1); }
        }
        struct Pair<'a> { one: Mark<'a>, two: Mark<'a> }
        fn main() {
            let order=Cell::new(0);
            { let _pair=Pair{two:Mark(&order,2),one:Mark(&order,1)}; }
            for _ in std::iter::once(Mark(&order,3)) { println!("{}",order.get()); }
            println!("{}",order.get());
        }
    """,
    "overwrite": """
        use std::rc::Rc;
        fn main() {
            let mut current = Rc::new(100);
            let before = Rc::downgrade(&current);
            let another = Rc::new(101);
            current = another.clone();
            println!("{} {} {:?}", *current, Rc::strong_count(&another), before.upgrade());
        }
    """,
    "vector_mutation": """
        use std::cell::RefCell;
        use std::rc::Rc;
        fn main() {
            let n = Rc::new(51);
            let c: RefCell<Vec<Rc<i32>>> = RefCell::new(vec![]);
            c.borrow_mut().push(n.clone());
            c.borrow_mut().push(n.clone());
            println!("{c:?} {}", Rc::strong_count(&n));
            {
                let one = c.borrow_mut().pop();
                println!("{one:?} {}", Rc::strong_count(&n));
            }
            println!("{}", Rc::strong_count(&n));
            c.borrow_mut().clear();
            println!("{c:?} {}", Rc::strong_count(&n));
        }
    """,
    "named_guards": """
        use std::cell::RefCell;
        use std::rc::Rc;
        fn main() {
            let cell = Rc::new(RefCell::new(42));
            let second = cell.clone();
            let mut g = cell.borrow_mut();
            *g -= 3;
            println!("{} {:?} {}", *g, second, Rc::ptr_eq(&cell, &second));
            drop(g);
            println!("{} {:?}", second.replace(123), cell);
            let x = cell.borrow();
            let y = second.borrow();
            println!("{} {}", *x, *y);
        }
    """,
    "aliases": """
        use std::rc::Rc;
        use std::cell::RefCell;
        fn update(data: &Rc<RefCell<i64>>, delta: i64) { *data.borrow_mut() += delta; }
        fn main() {
            let data = Rc::new(RefCell::new(45i64));
            {
                let next = data.clone();
                update(&next, -11);
                println!("{} {:?} {}", *data.borrow(), next, Rc::strong_count(&data));
                *data.borrow_mut() *= -2;
            }
            println!("{data:?} {}", Rc::strong_count(&data));
        }
    """,
    "shared_enum": """
        use std::rc::Rc;
        use std::cell::RefCell;
        #[derive(Debug)]
        enum Chain { Pair(Rc<RefCell<i32>>, Rc<Chain>), End }
        fn main() {
            let x = Rc::new(RefCell::new(9));
            let head = Rc::new(Chain::Pair(x.clone(), Rc::new(Chain::End)));
            {
                let both = Chain::Pair(x.clone(), head.clone());
                *x.borrow_mut() = 70;
                println!("{both:?} {}", Rc::strong_count(&x));
            }
            println!("{head:?} {}", Rc::strong_count(&x));
        }
    """,
    "back_edge": """
        use std::cell::RefCell;
        use std::rc::Rc;
        #[derive(Debug)]
        enum Trail { Step(i32, RefCell<Rc<Trail>>), Stop }
        impl Trail {
            fn edge(&self) -> Option<&RefCell<Rc<Trail>>> {
                match self {
                    Trail::Step(_, e) => Some(e),
                    Trail::Stop => None,
                }
            }
        }
        fn main() {
            let end = Rc::new(Trail::Stop);
            let x = Rc::new(Trail::Step(1, RefCell::new(end.clone())));
            let y = Rc::new(Trail::Step(2, RefCell::new(x.clone())));
            println!("{:?}", y.edge());
            if let Some(e) = x.edge() { *e.borrow_mut() = y.clone(); }
            println!("{} {}", Rc::strong_count(&end), Rc::strong_count(&y));
            if let Some(e) = x.edge() { *e.borrow_mut() = end.clone(); }
            println!("{} {} {x:?}", Rc::strong_count(&end), Rc::strong_count(&y));
        }
    """,
    "recursive_record": """
        use std::cell::RefCell;
        use std::rc::{Rc, Weak};
        #[derive(Debug)]
        struct Folder {
            key: u32,
            up: RefCell<Weak<Folder>>,
            items: RefCell<Vec<Rc<Folder>>>,
        }
        fn main() {
            let child = Rc::new(Folder {
                key: 37, up: RefCell::new(Weak::new()), items: RefCell::new(vec![])
            });
            println!("{:?}", child.up.borrow().upgrade());
            {
                let root = Rc::new(Folder {
                    key: 19, up: RefCell::new(Weak::new()),
                    items: RefCell::new(vec![child.clone(), child.clone()])
                });
                *child.up.borrow_mut() = Rc::downgrade(&root);
                println!("{:?}", child.up.borrow().upgrade());
                println!("{} {} {}", Rc::strong_count(&child), Rc::strong_count(&root),
                         Rc::weak_count(&root));
            }
            println!("{:?} {}", child.up.borrow().upgrade(), Rc::strong_count(&child));
        }
    """,
    "weak_lifetime": """
        use std::rc::{Rc, Weak};
        fn main() {
            let target = Rc::new(318);
            let first = Rc::downgrade(&target);
            let second = Weak::clone(&first);
            println!("{} {}", first.strong_count(), Rc::weak_count(&target));
            println!("{}", first.upgrade().is_some());
            let _ = second.upgrade();
            let hold = second.upgrade().unwrap();
            println!("{} {}", *hold, *first.upgrade().unwrap());
            drop(target);
            println!("{:?} {}", first.upgrade(), first.strong_count());
            drop(hold);
            let next = Rc::new(512);
            println!("{} {} {:?} {}", first.strong_count(), second.weak_count(),
                     second.upgrade(), Rc::strong_count(&next));
        }
    """,
}

CONFLICT = """
    use std::cell::RefCell;
    use std::rc::Rc;
    fn main() {
        let data = Rc::new(RefCell::new(9));
        let other = data.clone();
        let hold = data.borrow_mut();
        let next = other.borrow();
        println!("{} {}", *next, *hold);
    }
"""


REJECTED = {
    "arc_cannot_send_a_payload_without_sync": """
        struct Entry { slot: std::cell::UnsafeCell<Option<u32>> }
        impl Entry {
            fn take(&self) -> Option<u32> { unsafe { (*self.slot.get()).take() } }
        }
        let entry = std::sync::Arc::new(Entry { slot: std::cell::UnsafeCell::new(Some(5u32)) });
        let handle = std::thread::spawn(move || entry.take().unwrap());
        println!("{}", handle.join().unwrap());
    """,
    "arc_record_field_cannot_be_moved_out": """
        struct Entry { name: String }
        let entry = std::sync::Arc::new(Entry { name: String::from("entry") });
        let name = entry.name;
        println!("{}", name);
    """,
    "arc_option_cannot_drop_an_active_owner": """
        struct Entry { id: u32 }
        let first = std::sync::Arc::new(Entry { id: 7 });
        let second = Some(first.clone());
        if let Some(shared) = second.as_ref() {
            drop(second);
            println!("{}", shared.id);
        }
    """,
    "unsafe_cell_option_write_through_const_pointer": """
        let cell = std::cell::UnsafeCell::new(Some(3u32));
        let ptr = cell.get().cast_const();
        unsafe { *ptr = None; }
    """,
    "unsafe_cell_option_dereference_without_unsafe": """
        let cell = std::cell::UnsafeCell::new(Some(3u32));
        let ptr = cell.get();
        let _ = (*ptr).take();
    """,
    "unsafe_cell_option_use_after_into_inner": """
        let cell = std::cell::UnsafeCell::new(Some(3u32));
        let _ = cell.into_inner();
        let _ = cell.get();
    """,
    "thread_local_reference_escape": "thread_local! { static KEY: Cell<u32> = const { Cell::new(1) }; } let _ = KEY.with(|value| value);",
    "thread_local_integer_overflow": "thread_local! { static KEY: u8 = const { 255u8 + 1 }; } KEY.with(|n| println!(\"{}\", n));",
    "non_copy_get": "let c=Cell::new(String::new()); let _x=c.get();",
    "moved_cell": "let c=Cell::new(1); let d=c; c.set(3);",
    "bad_cell_set": "let c=Cell::new(1); c.set(true);",
    "borrowed_cell_move": "let c=Cell::new(1); let b=&c; let d=c; b.get();",
    "write_shared": "let c = RefCell::new(4); *c.borrow() = 8;",
    "wrong_value": "let c = RefCell::new(4); *c.borrow_mut() = false;",
    "wrong_clone": "let c = RefCell::new(4); let d = Rc::clone(&c);",
    "wrong_weak": "let c = Rc::new(4i32); let d: Weak<u8> = Rc::downgrade(&c);",
    "expired_binding": "let c = Rc::new(4); drop(c); println!(\"{c}\");",
    "drop_while_borrowed": "let c = RefCell::new(4); let g = c.borrow(); drop(c); println!(\"{}\", *g);",
    "immutable_guard": "let c = RefCell::new(4); let g = c.borrow_mut(); *g += 1;",
    "missing_borrow": "let c = Rc::new(4); let weak = Rc::downgrade(c);",
}


def run(argv, root, env, reject=False):
    result = subprocess.run(argv, cwd=root, env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=60)
    if reject:
        if result.returncode <= 0 or b"error" not in result.stderr.lower():
            raise AssertionError(f"{argv!r} did not reject the program: {result.stderr!r}")
    elif result.returncode:
        raise AssertionError(f"{argv!r} exited {result.returncode}: {result.stderr!r}")
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", default=ROOT / "tetanus", type=Path)
    driver = parser.parse_args().driver.resolve()
    blood = os.environ.get("BLOOD") or str(ROOT / ".toolchain/bin/blood")
    env = dict(os.environ, BLOOD=str(Path(shutil.which(blood) or blood).resolve()))
    with tempfile.TemporaryDirectory(prefix="tetanus-cells-") as tmp:
        root = Path(tmp)
        for name, source in {**PROGRAMS, **REJECTED}.items():
            reject = name in REJECTED
            if reject:
                source = "use std::rc::{Rc, Weak}; use std::cell::{Cell, RefCell}; fn main() { " + source + " }"
            path = root / f"{name}.rs"
            path.write_text(dedent(source).strip() + "\n")
            binary = root / name
            run(["rustc", "--edition=2021", path, "-o", binary], root, env, reject)
            if reject:
                run([driver, "check", path], root, env, True)
            else:
                reference = run([binary], root, env)
                actual = run([driver, "run", path], root, env)
                if actual != reference:
                    raise AssertionError(f"{name}: expected {reference!r}, received {actual!r}")
            print(f"ok {name}", flush=True)
        path = root / "conflict.rs"
        path.write_text(dedent(CONFLICT).strip() + "\n")
        binary = root / "conflict"
        run(["rustc", "--edition=2021", path, "-o", binary], root, env)
        run([driver, "check", path], root, env)
        for argv, message in (([binary], b"already mutably borrowed"),
                              ([driver, "run", path], b"assertion_failed")):
            failed = subprocess.run(argv, cwd=root, env=env, stdin=subprocess.DEVNULL,
                                    capture_output=True, timeout=60)
            if not failed.returncode or message not in failed.stderr:
                raise AssertionError(f"{argv!r} failed to trap a conflicting borrow: {failed.stderr!r}")
        print("ok conflicting_borrow")
    print(f"{len(PROGRAMS)} cell and thread-local programs matched and {len(REJECTED)} invalid cases were rejected")


if __name__ == "__main__":
    main()
