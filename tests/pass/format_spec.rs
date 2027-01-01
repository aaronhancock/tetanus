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

struct PointDebug { x: i32 }

impl std::fmt::Debug for PointDebug {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("Point").field("x", &self.x).finish()
    }
}

struct Region { point: PointDebug }

impl std::fmt::Debug for Region {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("Region").field("point", &self.point).finish_non_exhaustive()
    }
}

struct Single(i32);

impl std::fmt::Debug for Single {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_tuple("").field(&self.0).finish()
    }
}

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
    let region = Region { point: PointDebug { x: -2 } };
    println!("{region:?}\n{region:#?}\n{:?}\n{:#?}", Single(7), Single(7));
}
