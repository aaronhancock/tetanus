unsafe extern "C" {
    fn abs(input: i32) -> i32;
}

#[link(name = "m")]
unsafe extern "C" {
    safe fn sqrt(x: f64) -> f64;
}

fn main() {
    let positive = unsafe { abs(-25) };
    println!("{positive} {}", sqrt(positive as f64));
}
