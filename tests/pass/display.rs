use std::fmt;
use std::str::FromStr;
use std::num::ParseIntError;

type Number<T> = Result<T, ParseIntError>;

struct Label(i32);

impl fmt::Display for Label {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "label-{:04}", self.0)
    }
}

fn number(text: &str) -> Number<i32> {
    i32::from_str(text)
}

fn main() {
    let mut fields = "72 red".split(' ');
    let (Some(first), Some(second)) = (fields.next(), fields.next()) else {
        return;
    };
    let Ok(n) = number(first) else { return; };
    let label = Label(n);
    println!("{label} {second} {:?}", number("bad"));
}
