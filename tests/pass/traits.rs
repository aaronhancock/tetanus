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

fn main() {
    let level = Level(21);
    report(&level);
}
