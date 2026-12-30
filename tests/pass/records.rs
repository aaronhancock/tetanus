struct Counter {
    value: i32,
    step: i32,
}

fn advance(counter: &mut Counter) {
    counter.value += counter.step;
}

fn read(counter: &Counter) -> i32 {
    counter.value
}

fn main() {
    let step = 3;
    let mut counter = Counter { value: 2, step };
    advance(&mut counter);
    advance(&mut counter);
    println!("{} {}", read(&counter), counter.step);
}
