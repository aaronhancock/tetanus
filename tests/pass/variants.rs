enum Reading {
    Idle,
    Count(i32),
}

fn weight(value: Reading) -> i32 {
    match value {
        Reading::Idle => 0,
        Reading::Count(n) => match n {
            0 => 7,
            _ => n * 2,
        },
    }
}

fn main() {
    let a = weight(Reading::Idle);
    let b = weight(Reading::Count(0));
    let c = weight(Reading::Count(3));
    println!("{a} {b} {c}");
}
