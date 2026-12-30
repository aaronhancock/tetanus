fn steps(mut n: u64) -> u64 {
    let mut count = 0u64;
    while n > 1 {
        if n % 2 == 0 {
            n /= 2;
        } else {
            n = n * 3 + 1;
        }
        count += 1;
    }
    count
}

fn main() {
    let mut total = 0u64;
    for start in 1u64..=500_000 {
        total += steps(start);
    }
    println!("{total}");
}
