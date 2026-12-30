use std::num::ParseIntError;

fn read(s: &str) -> Result<i32, ParseIntError> {
    let n = s.parse::<i32>()?;
    Ok(n * 2)
}

#[derive(Debug, Clone, Copy)]
struct Point {
    x: i32,
    y: i32,
}

fn main() {
    let Point { x: a, y: b } = Point { x: 1, y: 2 };
    let mut n = 0;
    let sum = loop {
        n += 1;
        if n == 3 {
            break a + b + n;
        }
    };
    let mut boxed = Box::new(sum);
    *boxed = 10;
    let mut values = Vec::new();
    values.push(2u8);
    let v = values[0];
    if let Err(err) = read("bad") {
        println!("{err}");
    }
    println!("{} {} {} {}", *boxed, v, read("21").unwrap(), sum);
}
