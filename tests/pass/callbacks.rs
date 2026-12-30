fn apply_twice<F: Fn(i32) -> i32>(f: F, x: i32) -> i32 {
    f(f(x))
}

fn add(offset: i32) -> impl Fn(i32) -> i32 {
    let step = move |value| value + offset;
    step
}

fn run<F>(f: F)
where
    F: FnOnce(),
{
    f();
}

fn triple(n: i32) -> i32 {
    n * 3
}

fn main() {
    let a = add(2);
    let b = add(3);
    let x = apply_twice(a, 4);
    let y = apply_twice(triple, 2);
    let message = String::from("finished");
    let announce = || {
        println!("{}", message);
        drop(message);
    };
    println!("{x} {y} {}", b(4));
    run(announce);
    let increment = 3;
    println!("{}", apply_twice(move |n| n + increment, 1));
}
