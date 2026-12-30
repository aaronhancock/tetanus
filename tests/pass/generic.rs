fn largest<T: Copy + PartialOrd>(a: T, b: T) -> T {
    if a > b {
        a
    } else {
        b
    }
}

fn swap<A, B>(a: A, b: B) -> (B, A) {
    (b, a)
}

fn first<T: Copy>(values: &[T]) -> T {
    values[0]
}

fn main() {
    let x = largest(3, 7);
    let y = largest::<u64>(50, 9);
    let (a, b) = swap(x, y);
    let z = first(&[true, false]);
    println!("{x} {y} {a} {b} {z}");
}
