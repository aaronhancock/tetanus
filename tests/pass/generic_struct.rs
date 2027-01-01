#[derive(Debug)]
struct Pair<X, Y> {
    first: X,
    second: Y,
}
struct Wrapped<T>(T);

struct Stamp<const VALUE: u64> {
    value: u64,
}

impl<const VALUE: u64> Stamp<VALUE> {
    const fn new() -> Self {
        Stamp { value: VALUE }
    }

    const fn value(&self) -> u64 {
        self.value
    }
}

impl<X: Copy, Y> Pair<X, Y> {
    fn key(&self) -> X {
        self.first
    }
}

fn duplicate<T>(x: T) -> Pair<T, T> where T: Copy {
    Pair { first: x, second: x }
}

fn main() {
    let a: Pair<i32, bool> = Pair { first: 3, second: false };
    let b = Pair { first: 7, ..a };
    let x = Wrapped(duplicate(13u8));
    println!("{a:?} {} {:?} {}", b.key(), x.0, x.0.second);

    let low = Stamp::<123>::new();
    let high: Stamp<{ (1 << 63) + 6 }> = Stamp::new();
    println!("{} {}", low.value(), high.value());
}
