fn formatter() -> impl Fn() {
    let text = String::from("captured");
    move || println!("{}", text)
}

fn main() {
    let outer = 3;
    let add = |x: i32, y| x + y + outer;
    let outer = 100;
    let mut sum = 0;
    let mut accumulate = |v| { sum += v; sum };
    let a = accumulate(add(4, 5));
    let b = accumulate(10);
    let values = vec![2, 5, 9];
    let contains = move |x| values.contains(x);
    let fallback = || Some(27);
    let n = None::<i32>.or_else(fallback).unwrap();
    println!("{a} {b} {outer} {} {} {n}", contains(&9), contains(&3));
    let format = formatter();
    format();
    format();
}
