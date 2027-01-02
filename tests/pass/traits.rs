trait Measure {
    fn score(&self) -> i32;
}
struct Level(i32);

impl Measure for Level {
    fn score(&self) -> i32 {
        self.0 * 2
    }
}

fn report<T: Measure>(item: &T) {
    println!("{}", item.score());
}

fn largest<T: Ord>(values: &[T]) -> &T {
    let mut largest = &values[0];
    for item in values {
        if item > largest {
            largest = item;
        }
    }
    largest
}

use std::ops::{Shl, Shr};

trait Word: Copy + From<u8> + From<bool> + PartialEq +
    Into<u64> + Shl<u8, Output = Self> + Shr<i32, Output = Self> {}
impl Word for u32 {}
impl Word for u64 {}

trait FloatLike {
    type Bits: Word;
    const OFFSET: i32;
    fn different(bits: Self::Bits) -> bool { bits != Self::Bits::from(1) }
    fn leading(bits: Self::Bits) -> i64 {
        (bits << 1u8 >> (Self::OFFSET + 1)).into() as i64
    }
}

impl FloatLike for f32 { type Bits = u32; const OFFSET: i32 = 22; }
impl FloatLike for f64 { type Bits = u64; const OFFSET: i32 = 51; }

fn default_result<T: Default>() -> Result<T, u8> { Ok(T::default()) }
fn default_option<T: Default>() -> Option<T> { Some(T::default()) }

fn projected_literal<T: FloatLike>() -> T::Bits { T::Bits::from(7) }

trait DecodeSource { type Error; }
struct DecodeToken;
impl DecodeSource for DecodeToken { type Error = u8; }

trait Decode: Sized {
    fn decode<T: DecodeSource>(input: T) -> Result<Self, T::Error>;
}
impl Decode for () {
    fn decode<T: DecodeSource>(_: T) -> Result<Self, T::Error> { Ok(()) }
}
impl Decode for u8 {
    fn decode<T: DecodeSource>(_: T) -> Result<Self, T::Error> { Ok(42) }
}

fn decode_unit(input: Option<DecodeToken>) -> Result<(), u8> {
    match input {
        Some(token) => Decode::decode(token),
        None => Ok(()),
    }
}

fn main() {
    let level = Level(21);
    report(&level);
    assert_eq!(*largest(&[1u16, 42, 8]), 42);
    assert!(!<f32 as FloatLike>::different(1u32));
    assert!(<f64 as FloatLike>::different(2u64));
    assert_eq!(<f32 as FloatLike>::leading(0x3f800000u32), 254);
    assert_eq!(<f64 as FloatLike>::leading(0x3ff0000000000000u64), 2046);
    let empty: Vec<i32> = default_result().unwrap();
    let zero: u8 = default_option().unwrap();
    assert!(empty.is_empty());
    assert_eq!(zero, 0);
    assert_eq!(projected_literal::<f32>(), 7u32);
    assert_eq!(projected_literal::<f64>(), 7u64);
    let decoded: Result<u8, u8> = Decode::decode(DecodeToken);
    assert_eq!(decoded.unwrap(), 42);
    assert!(decode_unit(Some(DecodeToken)).is_ok());
}
