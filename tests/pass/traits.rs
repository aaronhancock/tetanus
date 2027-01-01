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

fn main() {
    let level = Level(21);
    report(&level);
    assert_eq!(*largest(&[1u16, 42, 8]), 42);
}
