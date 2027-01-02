fn mark(x: i32) -> i32 {
    print!("{}", x);
    x
}

fn pair(a: i32, b: i32) -> i32 {
    a * 10 + b
}

fn main() {
    let (mut first, mut second): (u8, u8) = (4, 9);
    let mut evaluations = 0;
    (first, second) = { evaluations += 1; (second, first) };
    assert_eq!((first, second, evaluations), (9, 4, 1));
    [first, second] = [second, first];
    assert_eq!((first, second), (4, 9));

    let a = false && mark(9) == 9;
    let b = true || mark(8) == 8;
    let c = pair(mark(1), mark(2));
    println!(" -> {} {} {}", a, b, c);
}
