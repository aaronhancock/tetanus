unsafe extern "C" {
    safe fn abs(input: i32) -> i32;
}

fn signed(counter: &mut i32) -> i32 {
    *counter += 1;
    -18
}

fn magnitude(value: i32) -> i32 {
    abs(value)
}

fn main() {
    let mut calls = 0;
    let n = abs(signed(&mut calls));
    println!("{} {n} {} {} calls={calls}", abs(0), abs(7), magnitude(-2147483647));
}
