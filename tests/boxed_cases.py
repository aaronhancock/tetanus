"""Compare callable trait objects and one-shot worker jobs against Rust."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

PROJECTED_CALLBACK = """
trait Source { type Value; }
trait Callback<T: Source>: Fn(&T, &T::Value) -> i32 {}
impl<T: Source, F: Fn(&T, &T::Value) -> i32> Callback<T> for F {}
struct Handler<T: Source> { callback: Box<dyn Callback<T>> }
impl<T: Source> Handler<T> {
    fn event(&self, x: &T, y: &T::Value) -> i32 { (self.callback)(x, y) }
}
struct Counter { n: i32 }
impl Source for Counter { type Value = i32; }
"""

BARE_CALLBACK = """
fn run(f: &Fn(i32) -> i32) -> i32 { f(4) }

fn main() {
    let mut boxed: Box<FnMut(i32) -> i32> = Box::new(|n| n + 1);
    let shared: &Fn(i32) -> i32 = &|n| n * 2;
    println!("{} {}", boxed(2), run(shared));
}
"""

CASES = {
    "union_with_paired_callbacks": """
        #[derive(Clone, Copy)]
        struct Wide(u32, u32);
        #[derive(Clone, Copy)]
        union Storage { narrow: u8, wide: Wide }
        type Read = unsafe fn(&Entry) -> u32;
        struct Entry { read: Read, storage: Storage }
        impl Entry {
            fn get(&self) -> u32 { unsafe { (self.read)(self) } }
            fn new(wide: bool) -> Entry {
                if wide {
                    let storage = Storage { wide: Wide(70, 7) };
                    Entry { read: read_wide, storage }
                } else {
                    Entry { read: read_narrow, storage: Storage { narrow: 15 } }
                }
            }
        }
        unsafe fn read_narrow(arg: &Entry) -> u32 { arg.storage.narrow as u32 }
        unsafe fn read_wide(arg: &Entry) -> u32 {
            let value = arg.storage.wide;
            println!("wide");
            value.0 + value.1
        }
        fn main() { println!("{} {}", Entry::new(true).get(), Entry::new(false).get()); }
    """,
    "module_local_function_field": """
        mod module {
            type Compute = unsafe fn(&Entry) -> u32;
            struct Entry { call: Compute, value: u32 }
            unsafe fn read(entry: &Entry) -> u32 { entry.value }
            pub fn both() -> (u32, u32) {
                let direct = Entry { call: read, value: 42 };
                let read = |entry: &Entry| entry.value + 1;
                let shadowed = Entry { call: read, value: 42 };
                unsafe { ((direct.call)(&direct), (shadowed.call)(&shadowed)) }
            }
        }
        fn main() { println!("{:?}", module::both()); }
    """,
    "generic_optional_box_with_ranked_argument": """
        fn run<F>(value: Option<Box<F>>) -> i32
        where F: FnMut(Box<dyn for<'a> FnMut(&'a i32) -> i32>) -> i32 {
            if let Some(mut call) = value {
                call(Box::new(|n: &i32| *n + 1))
            } else { 0 }
        }
        fn main() {
            println!("{}", run(Option::Some(Box::new(|mut f: Box<dyn FnMut(&i32) -> i32>| {
                let a = 20;
                let b = 21;
                f(&a) + f(&b)
            }))));
        }
    """,
    "owned_callback_factory": """
        fn wrap(f: impl Fn() -> usize) -> impl Fn() -> usize { move || f() + 1 }
        fn main() {
            let text = String::from("abc");
            let first = move || text.len();
            let second = wrap(first);
            let third = wrap(second);
            println!("{} {}", third(), third());
        }
    """,
    "copy_callback_factory": """
        fn wrap(f: impl Fn(i32) -> i32) -> impl Fn(i32) -> i32 { move |n| f(n + 1) }
        fn main() {
            let offset = 4;
            let first = move |n: i32| n + offset;
            let second = wrap(first);
            let third = wrap(second);
            println!("{} {} {}", first(1), third(1), wrap(|n| n * 2)(4));
        }
    """,
    "ranked_projection_cast": """
        trait Source<'a> { type Value; }
        impl<'a> Source<'a> for u32 { type Value = u16; }
        fn main() {
            let f = (&|n| println!("{}", n + 1u16)) as &dyn for<'a> Fn(<u32 as Source<'a>>::Value);
            f(41u16);
        }
    """,
    "borrowed_callback": """
struct Job<'a> { run: Box<dyn FnMut(i32) -> i32 + 'a> }
fn wrap<'a>(handler: Box<dyn FnMut(i32) -> i32 + 'a>) -> Job<'a> { Job { run: handler } }
fn main() {
    let mut total = 2;
    {
        let add = |n: i32| { total += n; total };
        let mut job = wrap(Box::new(add));
        println!("{}", (job.run)(3));
        println!("{}", (job.run)(4));
    }
    println!("{}", total);
}
""",
    "borrowed_box_literal": """
fn main() {
    let mut n = 1;
    {
        let mut f: Box<dyn FnMut()> = Box::new(|| n += 2);
        f();
        f();
    }
    println!("{}", n);
}
""",
    "move_assignment_body": """
fn main() {
    let mut n = 1;
    let mut f: Box<dyn FnMut()> = Box::new(move || n += 2);
    f();
    println!("{}", n);
}
""",
    "boxed_projected_input": PROJECTED_CALLBACK + """
fn main() {
    let c = Counter { n: 2 };
    let add = Handler::<Counter> { callback: Box::new(|x, y| x.n + *y) };
    let mul = Handler::<Counter> { callback: Box::new(|x, y| x.n * *y) };
    println!("{} {}", add.event(&c, &5), mul.event(&c, &5));
}
""",
    "boxed_supertrait_io": """
trait Op: Fn(i32) -> i32 {}
impl<F: Fn(i32) -> i32> Op for F {}
fn main() {
    let f: Box<dyn Op> = Box::new(|x| { println!("{}", x); x + 3 });
    println!("{}", f(2));
}
""",
    "shared_callback": """
fn apply(f:&dyn Fn(i32)->i32, x:i32)->i32 { f(x) }
fn main() {
    let f:&dyn Fn(i32)->i32 = &|x| x+2;
    let g:&dyn Fn(i32)->i32 = &|x| x*3;
    println!("{} {} {}", apply(f,2), apply(g,3), f(7));
}
""",
    "shared_supertrait": """
trait Op: Fn(i32)->i32 {}
impl<T:Fn(i32)->i32> Op for T {}
trait Child: Op {}
impl<T:Op> Child for T {}
fn main(){let f:&dyn Child = &|x| x+2; println!("{}", f(7));}
""",
    "shared_static_input": """
fn main(){
    let f:&dyn Fn(&'static i32) = &|x| assert_eq!(*x,3);
    f(&3);
}
""",
    "generic_callback_order": """
fn id<A>(x:A)->A{x}
fn apply<T,U,F:Fn(T)->U>(f:F,x:T)->U{f(x)}
fn last<T,U,F:Fn(T)->U>(x:T,f:F)->U{f(x)}
fn main(){
    let f=id;
    let g=f;
    println!("{}",apply(g,5));
    println!("{}",f(6));
    println!("{}",last(true,id));
}
""",
    "returned_function_item": """
fn inc(n:i32)->i32{n+1}
fn ret<F:FnOnce(i32)->i32>(f:F)->F{println!("ret");f}
fn main(){
    let a=ret(ret(inc));
    println!("{}",a(1));
    let b:fn(i32)->i32=ret(inc);
    println!("{}",b(3));
}
""",
    "grouped_callback": """
fn apply<T,F:FnOnce(T)->T>(x:T,f:F)->T{f(x)}
fn main(){
    fn inc(x:i32)->i32{x+1}
    let n=4;
    let f=({|x:i32|inc(x)+n});
    let r=apply(&n,({|x|x}));
    println!("{}",f(*r));
}
""",
    "disjoint_box_fields": """
struct Pair { a:i32, b:i32 }
fn bump(x:&mut i32){*x+=1;}
fn main(){
    let mut p=Box::new(Pair{a:2,b:6});
    let (a,b)=(&mut p.a,&mut p.b);
    bump(a);
    *b+=*a;
    println!("{} {}",p.a,p.b);
}
""",
    "forward_call": """
fn run(mut f:Box<dyn FnMut(i32)->i32>){ println!("{} {}", f(2), f(4)); let once:Box<dyn FnOnce(i32)->i32> = f; println!("{}",once(8)); }
fn main(){let n=10;let f:Box<dyn Fn(i32)->i32+Send> = Box::new(move |x| n+x);run(f);}
""",
    "shorthand_upcast": """
struct Task { action: Box<dyn FnMut()->usize> }
fn main() {
    let text = String::from("hi");
    let action:Box<dyn Fn()->usize> = Box::new(move || text.len());
    let mut task=Task{action};
    println!("{} {}", (task.action)(),(task.action)());
}
""",
    "mutable_box_fields": """
struct Counter { n:i32, callback: Box<dyn FnMut(i32)->i32> }
fn main() {
    let mut state=1;
    let mut counter=Box::new(Counter {n:0, callback:Box::new(move |v| {state+=v;state})});
    counter.n=(counter.callback)(3);
    counter.n+=(counter.callback)(2);
    println!("{}", counter.n);
}
""",
    "temporary_mutable_callable": """
fn factory(mut state:i32)->Box<dyn FnMut(i32)->i32> {
    println!("factory {}", state);
    Box::new(move |x| { state += x; state })
}
fn arg()->i32 { println!("arg"); 3 }
fn main() {
    let result = (factory(2))(arg());
    println!("{}", result);
}
""",
    "closure_transfer": """
fn main() {
    let mut n = 1;
    let inc = || n += 2;
    let mut next = inc;
    next();
    println!("{}", n);
    let read = || n;
    let first = read;
    let second = read;
    println!("{} {}", first(), second());
}
""",
    "copied_state": """
fn main() {
    let mut n = 0;
    let mut f = move || { n += 1; n };
    let mut g = f;
    println!("{} {} {}", f(), f(), g());
}
""",
    "generic_callbacks": """
fn apply<T, F: FnOnce() -> T>(f: F) -> T { return f(); }
fn visit<T, F: FnMut(&T)>(xs: Vec<T>, mut f: F) { for x in &xs { f(x); } }
fn main() {
    let mut sum = 0;
    visit(vec![2, 3], |n| sum += *n);
    println!("{} {}", apply(|| sum * 2), apply::<bool, _>(|| false));
}
""",
    "unused_callbacks": """
fn ignore<F: FnOnce(i32) -> bool>(_: F) {}
fn main() {
    let mut n = 3;
    let _never = || n += 7;
    ignore(|k| { println!("{}", k); k == 0 });
    println!("{}", n);
}
""",
    "mutable_state": """
fn counter(mut start:i32, step:i32) -> Box<dyn FnMut(i32) -> i32> {
    Box::new(move |n| { start += step*n; start })
}
fn main() {
    let mut left = counter(0, 2);
    let mut right = counter(8, -1);
    println!("{} {}", left(3), right(2));
    println!("{} {}", left(5), right(4));
}
""",
    "mutable_text": """
fn main() {
    let mut buffer = String::from("hi");
    let mut append: Box<dyn FnMut() -> usize> = Box::new(move || {
        buffer.push_str("!");
        buffer.len()
    });
    println!("{} {}", append(), append());
}
""",
    "shadowed_string": """
fn main() {
    let text = String::from("outer");
    {
        let text = String::from("near");
        let read: Box<dyn Fn()->usize> = Box::new(move || text.len());
        println!("{} {}", read(), read());
    }
    println!("{text}");
}
""",
    "boxed_local": """
fn value() -> usize { 9 }
fn main() {
    let text = String::from("local");
    let value = move || text.len();
    let text = String::from("later text");
    let read: Box<dyn Fn()->usize> = Box::new(value);
    println!("{} {} {text}", read(), read());
}
""",
    "shadowed_local": """
fn main() {
    let data = String::from("outer");
    {
        let data = String::from("nested");
        let read = move || data.len();
        println!("{}", read());
    }
    println!("{data}");
}
""",
    "callback_copy": """
fn call<F: FnOnce()->usize>(f: F) -> usize { f() }
fn repeat<F: Fn()->usize>(f: F) -> usize { f() + f() }
fn main() {
    let label = String::from("snail");
    let read = || label.len();
    let count = 4usize;
    let by_value = move || count;
    println!("{} {} {} {}", call(read), repeat(read), call(by_value), by_value());
    let owned = move || label.len();
    println!("{}", repeat(owned));
}
""",
    "handlers": """
type Op = Box<dyn Fn(i32) -> i32>;
fn plus(n: i32) -> Op { Box::new(move |x| n + x) }
fn scale(n: i32) -> Op { Box::new(move |x| x * n) }
fn main() {
    let list = vec![plus(9), scale(3), plus(-1)];
    for op in list { println!("{} {}", op(2), op(4)); }
}
""",
    "repeated": """
fn add(a:i32, b:i32) -> Box<dyn Fn(i32, i32) -> i32 + Send + Sync + 'static> {
    Box::new(move |x, y| a*x+b*y)
}
fn main() {
    let f = add(3,4);
    println!("{} {} {}", f(2,3), f(1,1), add(1,1)(10,12));
}
""",
    "consumer": """
type Work = Box<dyn FnOnce() + Send + 'static>;
fn call(f: Work) { f(); }
fn make(text: String) -> Work { Box::new(move || println!("got {text}")) }
fn main() {
    call(make(String::from("ok")));
    call(Box::new(|| println!("finished")));
}
""",
    "named": """
type Predicate = Box<dyn Fn(i32) -> bool>;
fn even(x: i32) -> bool { x%2 == 0 }
fn main() { let f: Predicate = Box::new(even); println!("{} {}", f(7), f(8)); }
""",
    "queue": """
use std::{thread, sync::{mpsc, Arc, Mutex}};
type Job = Box<dyn FnOnce() + Send + 'static>;
fn make(n: i32) -> Job { Box::new(move || println!("job {}", n*2)) }
fn main(){
    let (tx,rx): (mpsc::Sender<Job>,mpsc::Receiver<Job>) = mpsc::channel();
    let queue = Arc::new(Mutex::new(rx));
    let copy = Arc::clone(&queue);
    let worker = thread::spawn(move || {
        for _i in 0..3 {
            let job = copy.lock().unwrap().recv().unwrap();
            job();
        }
    });
    tx.send(make(5)).unwrap();
    tx.send(Box::new(|| println!("pause"))).unwrap();
    tx.send(make(8)).unwrap();
    worker.join().unwrap();
}
""",
}

INVALID = {
    "factory_callback_moved": CASES["owned_callback_factory"].replace(
        'println!("{} {}", third(), third());', 'let _ = first();'),
    "factory_callback_requires_fn": """
        fn wrap(f: impl Fn() -> i32) -> impl Fn() -> i32 { move || f() }
        fn main() {
            let mut n = 1;
            let cb = || { n += 1; n };
            let _ = wrap(cb);
        }
    """,
    "ranked_projection_requires_static": CASES["ranked_projection_cast"].replace(
        "impl<'a> Source<'a>", "impl Source<'static>"),
    "ranked_projection_outlives_bound": CASES["ranked_projection_cast"].replace(
        "impl<'a> Source<'a>", "impl<'a: 'static> Source<'a>"),
    "ranked_projection_literal_inference": CASES["ranked_projection_cast"].replace(
        "n + 1u16", "n + 1"),

    "borrowed_until_drop": CASES["borrowed_callback"].replace("(job.run)(4)", "(job.run)(4) + total"),
    "immutable_receiver": CASES["borrowed_callback"].replace("mut job", "job"),
    "moved_callback": CASES["borrowed_callback"].replace("let add", "let mut add").replace("(job.run)(4)", "add(4)"),
    "static_capture": CASES["borrowed_box_literal"].replace("dyn FnMut()", "dyn FnMut() + 'static"),
    "boxed_wrong_projection": PROJECTED_CALLBACK + """
fn main() {
    let h = Handler::<Counter> { callback: Box::new(|x: &Counter, _: &bool| x.n) };
}
""",
    "boxed_missing_supertrait_impl": """
trait Op: Fn(i32) -> i32 {}
fn main() { let f: Box<dyn Op> = Box::new(|x| x + 3); }
""",
    "record_type_argument_count": """
struct Wrap<T> { n: T }
fn main() { let w = Wrap::<i32, u8> { n: 12 }; }
""",
    "missing_shared_impl": "trait Op:Fn(i32) {} fn main(){let f:&dyn Op=&|_|{};}",
    "shared_result": "fn main(){let f:&dyn Fn(i32)->bool=&|x|x+1;}",
    "shared_static_escape": "fn main(){let f:&dyn Fn(&'static i32)=&|_|{};let x=4;f(&x);}",
    "shared_static_parameter": "fn main(){let f:&dyn Fn(&i32)=&|_:&'static i32|{};}",
    "shared_lifetime_widening": """
fn bad<'c,'b>(f:&'c &'b dyn Fn(&'static i32))->&'c &'b dyn Fn(&i32){f}
fn main(){}
""",
    "inconsistent_function_copy": "fn id<A>(x:A)->A{x} fn main(){let f=id;let g=f;g(1);f(true);}",
    "unknown_function_type": "fn id<A>(x:A)->A{x} fn main(){let f=id;}",
    "return_consumed_callback": "fn ret<F:FnOnce()>(f:F)->F{f();f} fn foo(){} fn main(){ret(foo);}",
    "grouped_argument_type": "fn main(){let f=({|x:i32|x});f(false);}",
    "immutable_grouped_callback": "fn main(){let mut n=0;let f=({||n+=1});f();}",
    "write_during_callback_borrow": """
fn apply<T,F:FnOnce(T)->T>(x:T,f:F)->T{f(x)}
fn main(){let mut n=1;let r=apply(&n,({|x|x}));n=3;println!("{}",r);}
""",
    "escaped_grouped_reference": """
fn apply<T,F:FnOnce(T)->T>(x:T,f:F)->T{f(x)}
fn bad()->&'static i32{let n=1;apply(&n,({|x|x}))}
fn main(){}
""",
    "overlapping_box_fields": """
struct Pair { a:i32, b:i32 }
fn main(){
    let mut p=Box::new(Pair{a:2,b:6});
    let (a,b)=(&mut p.a,&mut p.a);
    *b+=*a;
}
""",
    "extend_field": """
struct Task<'a>{callback:Box<dyn FnMut()+'a>}
fn escape<'a>(t:Task)->Task<'a>{t}
fn main(){}
""",
    "strengthen_call": "fn main(){let f:Box<dyn FnMut()> =Box::new(||());let g:Box<dyn Fn()> =f;}",
    "add_send": "fn main(){let f:Box<dyn Fn()> =Box::new(||());let g:Box<dyn FnMut()+Send> =f;}",
    "signature_mismatch": "fn main(){let f:Box<dyn Fn(u8)> =Box::new(|_|());let g:Box<dyn FnMut(u16)> =f;}",
    "extend_lifetime": "fn f<'a>(g:Box<dyn Fn()+'a>)->Box<dyn FnMut()+'static>{g} fn main(){}",
    "extend_local": "fn f<'a>(g:Box<dyn Fn()+'a>){let h:Box<dyn Fn()+'static> =g;} fn main(){}",
    "undeclared_lifetime": "struct Task{callback:Box<dyn Fn()+'a>} fn main(){}",
    "immutable_field": "struct S{n:i32} fn main(){let x=Box::new(S{n:1});x.n=2;}",
    "moved_copy": "fn main(){let mut n=0;let f=||n+=1;let a=f;let b=f;}",
    "moved_method": "fn main(){let mut v=vec![1];let f=||v.push(2);let a=f;let b=f;}",
    "moved_field": "fn main(){let mut t=(0,0);let f=||{t.0+=1;};let a=f;let b=f;}",
    "moved_call": "fn main(){let s=String::new();let f=move||s.len();let a=f;f();}",
    "moved_loan": "fn main(){let mut n=0;let f=||n+=1;let mut a=f;n=2;a();}",
    "unused_unbound": "fn main(){let _never = || missing;}",
    "unused_result": "fn ignore<F: FnOnce()->bool>(_:F){} fn main(){ignore(|| 1);}",
    "generic_result": "fn call<T,F:FnOnce()->T>(f:F)->T{f()}fn main(){call::<i32,_>(||false);}",
    "moved_loop": "fn main(){let v=vec![1];for _ in v{} let _never=||v;}",
    "reusable_moves": "fn use_fn<F:Fn()>(_:F){}fn main(){let s=String::new();use_fn(||{let s=s;});}",
    "borrowed_result": """
fn call<T,F:FnOnce(&i32)->T>(f:F)->T{f(&4)}
fn main(){let _=call(|v|v);}
""",
    "moved_borrow": """
fn run<F: FnMut()->i32>(mut f: F) -> i32 { f() }
fn main() {
    let mut n = 7;
    let mut next = || { n += 1; n };
    let _ = run(next);
    println!("{}", next());
}
""",
    "shadowed_function": """
fn value() -> i32 { 5 }
fn main() { let value = 31; let read: Box<dyn Fn()->i32> = Box::new(value); println!("{}", read()); }
""",
    "moved_fn": """
fn run<F: Fn()->usize>(f: F) -> usize { f() }
fn main() {
    let text = String::from("owned");
    let read = move || text.len();
    let _ = run(read);
    println!("{}", read());
}
""",
    "moved_fn_mut": """
fn run<F: FnMut()->usize>(mut f: F) -> usize { f() }
fn main() {
    let data = vec![1,2];
    let read = move || data.len();
    let _ = run(read);
    let _ = run(read);
}
""",
    "moved_into_box": """
fn main() {
    let name = String::from("job");
    let job = move || name.len();
    let worker: Box<dyn Fn()->usize> = Box::new(job);
    println!("{} {}", worker(), job());
}
""",
    "immutable_generic_optional_box": """
        fn run<F: FnMut()>(value: Option<Box<F>>) {
            if let Some(call) = value { call(); }
        }
        fn main() { run(Some(Box::new(|| ()))); }
    """,
    "generic_optional_box_requires_ranked_argument": """
        fn run<F>(_: Option<Box<F>>) where F: FnMut(Box<dyn for<'a> FnMut(&'a i32)>) {}
        fn main() {
            run(Some(Box::new(|_: Box<dyn FnMut(&'static i32)>| {})));
        }
    """,
    "immutable_box": "fn main(){ let f: Box<dyn FnMut()> = Box::new(|| ()); f(); }",
    "immutable_capture": "fn main(){ let x=0; let f: Box<dyn FnMut()> = Box::new(move || {x+=1;}); }",
    "not_send": """use std::thread;
        fn main() {
            let op: Box<dyn FnOnce() -> i32> = Box::new(|| 5);
            let h = thread::spawn(move || op());
            println!("{}", h.join().unwrap());
        }""",
    "once": "fn main(){ let f: Box<dyn FnOnce()> = Box::new(|| ()); f(); f(); }",
    "bad_result": "fn main(){let f:Box<dyn Fn()->i32> = Box::new(|| true);}",
    "bad_argument": "fn main(){let f:Box<dyn Fn(i32)> = Box::new(|x: bool| ());}",
    "missing_arg": "fn main(){let f:Box<dyn Fn(i32)> = Box::new(|_| ()); f();}",
    "too_many": "fn main(){let f:Box<dyn Fn()> = Box::new(|| ()); f(1);}",
    "unknown_capture": "fn main(){let f:Box<dyn Fn()->i32> = Box::new(|| missing);}",
    "escape": "fn bad(v:i32)->Box<dyn Fn()->i32> {Box::new(|| v)} fn main(){}",
    "invalid_bound": "fn main(){ let f:Box<dyn Fn() + Unknown> = Box::new(|| ());}",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    driver = parser.parse_args().driver.resolve()
    with tempfile.TemporaryDirectory(prefix="tetanus-boxed-") as tmp:
        work = Path(tmp)
        sources = {**CASES, **INVALID,
                   "bare_2015": BARE_CALLBACK, "bare_2018": BARE_CALLBACK,
                   "bare_2021": BARE_CALLBACK, "bare_2024": BARE_CALLBACK}
        for name, src in sources.items():
            edition = name.removeprefix("bare_") if name.startswith("bare_") else "2021"
            reject = name in INVALID or name in {"bare_2021", "bare_2024"}
            path = work / (name + ".rs")
            path.write_text(src)
            rust = work / "rust"
            actual = work / "actual"
            for cmd in (["rustc", f"--edition={edition}", path, "-o", rust],
                        [driver, f"--edition={edition}", "build", path, "-o", actual]):
                result = subprocess.run(cmd, cwd=work, capture_output=True, timeout=60)
                if result.returncode != int(reject) or b"blood trap:" in result.stderr:
                    raise AssertionError((name, cmd[0], result.returncode, result.stderr))
            if not reject:
                ref = subprocess.run([rust], capture_output=True, cwd=work, timeout=5, check=True)
                for _ in range(3 if name == "queue" else 1):
                    got = subprocess.run([actual], capture_output=True, cwd=work, timeout=5, check=True)
                    assert (ref.stdout, ref.stderr) == (got.stdout, got.stderr), (name, ref, got)
            print("ok", name, flush=True)
    print(f"Boxed callbacks: {len(CASES) + 2} runtime matches and {len(INVALID) + 2} matching rejections")


if __name__ == "__main__":
    main()
