use std::fmt::{Display, Formatter};

struct Mark(i32);

impl Display for Mark {
    fn fmt(&self, f: &mut Formatter<'_>) -> std::fmt::Result {
        println!("display {}", self.0);
        f.write_str("ok")
    }
}

fn operand(n: i32) -> Mark {
    println!("operand {}", n);
    Mark(n)
}

fn render_twice<T: Display>(message: T) -> String {
    println!("begin");
    let first = message.to_string();
    println!("again");
    let second = message.to_string();
    first + second.as_str()
}

trait Expected {
    fn describe(&self, f: &mut Formatter<'_>) -> std::fmt::Result;
}

impl Expected for u8 {
    fn describe(&self, f: &mut Formatter<'_>) -> std::fmt::Result {
        write!(f, "expected {}", self)
    }
}

impl Display for dyn Expected + '_ {
    fn fmt(&self, f: &mut Formatter<'_>) -> std::fmt::Result {
        Expected::describe(self, f)
    }
}

fn show(value: &dyn Expected) {
    println!("{}", value);
}

fn consume<T>(_: T) -> u8 { 7 }

fn choose<T>(value: T, flag: bool) -> u8 {
    match flag {
        true => consume(value),
        false => consume(value),
    }
}

fn main() {
    let rendered = render_twice(format_args!("{1} {0} {1}", operand(1), operand(2)));
    println!("{}", rendered);
    show(&42u8);
    println!("{}", choose(String::from("first"), true));
    println!("{}", choose(String::from("second"), false));
}
