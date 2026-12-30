use std::fmt;
use std::num::ParseIntError;

#[derive(Debug)]
struct Reading {
    value: i32,
}

impl fmt::Display for Reading {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "reading({})", self.value)
    }
}

fn parse(text: &str) -> Result<Reading, ParseIntError> {
    let value = text.trim().parse::<i32>()?;
    Ok(Reading { value })
}

fn main() {
    let data = vec![" 17", "bad", "21", "0", "4"];
    let mut valid = Vec::new();
    for field in data {
        match parse(field) {
            Ok(item) => {
                println!("{item}");
                valid.push(item.value);
            }
            Err(error) => println!("skipped {field:?} ({error})"),
        }
    }
    let sum: i32 = valid.iter().copied().sum();
    println!("{} readings, sum = {sum}", valid.len());
}
