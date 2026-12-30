#[derive(Debug)]
enum Marker {
    Point(i32, i32),
    Color(u8, u8, u8),
}

fn classify(n: i32) -> i32 {
    match n {
        -3..0 => 1,
        2 | 3 | 5 => 2,
        x @ 10..=20 if x % 2 == 0 => x,
        odd @ (11 | 13 | 15) => -odd,
        _ => 0,
    }
}

fn main() {
    for n in [-1, 2, 5, 12, 13, 27] {
        print!("{} ", classify(n));
    }
    let rgb = Marker::Color(7, 8, 9);
    if let Marker::Color(r @ 7, .., b) = rgb {
        println!("{rgb:?} {r} {b}");
    }
    let m = Marker::Point(3, 4);
    let score = match m {
        Marker::Point(x, y) => x * x + y * y,
        Marker::Color(..) => 0,
    };
    let letter = match Some('x') {
        Some(c @ 'a'..='z') => c,
        _ => '?',
    };
    println!("{score} {letter}");
}
