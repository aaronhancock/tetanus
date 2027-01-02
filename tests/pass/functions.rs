use self::report as show_result;

fn main() {
    let n = 10;
    show_result(n, self::fibonacci(n));
}

fn fibonacci(n: i32) -> i32 {
    if n < 2 {
        return n;
    }
    fibonacci(n - 1) + fibonacci(n - 2)
}

fn report(index: i32, value: i32) {
    let even = is_even(value);
    println!("fib({index}) = {}, even = {even}", value);
}

fn is_even(n: i32) -> bool {
    n % 2 == 0
}
