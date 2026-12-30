#[derive(Debug)]
struct Sample {
    id: u8,
    label: String,
    offset: (i32, i32),
}

#[derive(Debug)]
struct Point(i32, i32);

#[derive(Debug)]
enum Kind { Empty, Text(Box<String>) }

fn main() {
    let value = 42u8;
    println!("{value:08b} {value:#06x} {value:X} {value:#o} {:x}", -1i16);
    println!("{:+08} {:0>5} |{:🦀^7}| |{:.2}|", -12, 8, "abc", "é🐍!");
    println!("{:.2} {:+8.1} {:.3e} {:E} {:.0}", 12.3456, 1.25, 0.0000125, 120.0, 2.5);
    println!("{:.*} {:width$}", 3usize, 2.5, 8, width = 4usize);
    let sample = Sample { id: value, label: String::from("A"), offset: (-1, 3) };
    println!("{sample:?} {:?} {}", Point(2, 3), sample.id);
    println!("{:#?}", (false, ['α', '\n']));
    let a = Some((true, 1));
    let b: Result<i32, &str> = Err("oops");
    println!("{a:?} {b:?}");
    let text = Box::new(String::from("OK"));
    println!("{text} {text:?} {:?}", Kind::Empty);
    let message = Kind::Text(text);
    println!("{message:?} {message:#?}");
}
