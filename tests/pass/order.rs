fn mark(x: i32) -> i32 {
    print!("{}", x);
    x
}

fn pair(a: i32, b: i32) -> i32 {
    a * 10 + b
}

fn main() {
    let a = false && mark(9) == 9;
    let b = true || mark(8) == 8;
    let c = pair(mark(1), mark(2));
    println!(" -> {} {} {}", a, b, c);
}
