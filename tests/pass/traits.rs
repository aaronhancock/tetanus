trait Measure {
    fn score(&self) -> i32;
}
struct Level(i32);

impl Measure for Level {
    fn score(&self) -> i32 {
        self.0 * 2
    }
}

fn report<T: Measure>(item: &T) {
    println!("{}", item.score());
}

fn largest<T: Ord>(values: &[T]) -> &T {
    let mut largest = &values[0];
    for item in values {
        if item > largest {
            largest = item;
        }
    }
    largest
}

trait Word: Copy + From<u8> + From<bool> + PartialEq {}
impl Word for u32 {}
impl Word for u64 {}

trait FloatLike {
    type Bits: Word;
    fn different(bits: Self::Bits) -> bool { bits != Self::Bits::from(1) }
}

impl FloatLike for f32 { type Bits = u32; }
impl FloatLike for f64 { type Bits = u64; }

fn main() {
    let level = Level(21);
    report(&level);
    assert_eq!(*largest(&[1u16, 42, 8]), 42);
    assert!(!<f32 as FloatLike>::different(1u32));
    assert!(<f64 as FloatLike>::different(2u64));
}
