fn r#match(width: u32, height: u32) -> u32 {
    width * height
}

fn total(&(x, y): &(i16, i16)) -> i16 { x + y }

fn describe(pair: (i16, i16)) {
    assert_eq!(total(&pair), 11);
    println!("{} {}", pair.0, pair.1);
}

fn main() {
    const SECONDS: u32 = 60 * 60;
    type Count = u32;
    let width = 30;
    let height = 50;
    let area: Count = r#match(width, height);
    let point = (7, 4);
    describe(point);
    let mut text = String::from("rust");
    text += " into ";
    let suffix = String::from("blood");
    let full = text + &suffix;
    println!("{full} {area} {SECONDS}");
    let mut n = 10;
    let read = &raw const n;
    let change = &raw mut n;
    unsafe {
        *change += 2;
        println!("{}", *read);
    }
    unsafe fn score(n: i32) -> i32 { n * 3 }
    let value = unsafe { score(n) };
    let mut tally = 0;
    match value {
        36 => tally += 2,
        _ => tally += 1,
    }
    let x = f64::powi(2.0, -3);
    let y = 3.0f32.powi(2);
    println!("{tally} {x} {y} {} {}", -9223372036854775808i64, 18446744073709551615u64);
}
