use std::mem;
use std::ops::RangeInclusive;

const WINDOW: RangeInclusive<i32> = -4..=7;

fn total(a: &[i32]) -> i32 {
    a.iter().copied().sum()
}

fn main() {
    let xs = [5, 7, 3, 4, 10];
    let range = &xs[1..=2];
    let ys = vec![2, 5, 3, 7];
    let empty: [i32; 0] = [];
    assert_eq!(&empty, &[][..]);
    let mut n = total(&xs[..3]);
    let counter = &mut n;
    *counter += total(&ys[2..]);
    let s = String::from("αβγδε");
    println!("{} {} {} {}", n, total(range), mem::size_of_val(&xs), &s[2..6]);
    drop(ys);

    let mut values = [10, 20];
    let view: &mut [_] = &mut values;
    view[1] += 5;
    println!("{} {}", values[0], values[1]);
    println!("{} {}", WINDOW.start(), WINDOW.end());
}
