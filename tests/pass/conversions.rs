use std::convert::{From, Into, TryFrom, TryInto};
use std::num::ParseIntError;
use std::str::FromStr;

#[derive(Debug)]
struct Meter(i32);

impl From<i32> for Meter {
    fn from(n: i32) -> Self { Meter(n) }
}

impl From<u8> for Meter {
    fn from(n: u8) -> Self { Meter(i32::from(n)) }
}

impl Into<i64> for Meter {
    fn into(self) -> i64 { self.0.into() }
}

impl FromStr for Meter {
    type Err = ParseIntError;
    fn from_str(s: &str) -> Result<Self, Self::Err> {
        Ok(Meter(s.trim().parse::<i32>()?))
    }
}

#[derive(Debug)]
struct Length(i32);

impl TryFrom<Meter> for Length {
    type Error = ();
    fn try_from(m: Meter) -> Result<Self, Self::Error> {
        if m.0 < 0 { Err(()) } else { Ok(Length(m.0)) }
    }
}

impl TryInto<u32> for Length {
    type Error = ();
    fn try_into(self) -> Result<u32, Self::Error> {
        if self.0 < 0 { Err(()) } else { Ok(self.0 as u32) }
    }
}

fn main() {
    let a: Meter = 3i32.into();
    let n: i64 = a.into();
    let b = Meter::from(4u8);
    let c: Result<Length, ()> = b.try_into();
    let d: Result<u32, ()> = c.unwrap().try_into();
    println!("{n} {:?}", d);
    println!("{:?}", Length::try_from(Meter(-1)));
    let raw: String = "  17 ".into();
    let m: Meter = raw.parse().unwrap();
    println!("{:?} {:?}", m, Meter::from_str("12"));
    println!("{} {}", "x".parse::<Meter>().is_err(), i32::from_str("5").unwrap());
}
