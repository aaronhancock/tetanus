fn remainder(x: f64, y: f64) -> f64 {
    (x + 0.5) % y
}

fn main() {
    let mut x: f32 = 1_2.5e-1;
    x *= 4f32;
    x %= 3.0;
    let y = remainder(-7.75, 2.0);
    println!("{x} {x:?} {y} {} {} {}", x > 0.0, 0.25f32 + 0.25, 1.0e-8);
    println!("{} {} {} {} {}", 9.0f64.sqrt(), y as i8, 300.5f64 as u8, true as u32, 5u32 as f32);
    println!("{} {} {}", f64::NAN.is_nan(), f32::INFINITY.is_infinite(), (-0.0f64).is_sign_negative());
    assert_eq!(std::f32::NAN as i32, 0);
    assert_eq!(std::f32::NEG_INFINITY as i32, i32::MIN);
    assert_eq!(std::f32::INFINITY as f64, std::f64::INFINITY);
    assert!((std::f64::NAN as f32).is_nan());
    let base = 1u128 << 100;
    let halfway = 1u128 << 76;
    assert_eq!(((base + halfway) as f32).to_bits(), (base as f32).to_bits());
    assert_eq!(((base + halfway + 1) as f32).to_bits(), (base as f32).to_bits() + 1);
    assert_eq!(u128::MAX as f32, f32::INFINITY);
    assert_eq!(i128::MIN as f64, -170141183460469231731687303715884105728.0f64);
    assert_eq!(u16::swap_bytes(0x1234), 0x3412);
    assert_eq!(0x1234u16.to_be(), u16::from_be(0x1234u16));
    assert_eq!(0x1234u16.to_le(), u16::from_le(0x1234u16));
    assert_eq!((-128i16).swap_bytes(), 0x80ffu16 as i16);
    assert_eq!(0x00112233445566778899aabbccddeeffu128.swap_bytes(),
               0xffeeddccbbaa99887766554433221100u128);
    assert!(::std::cmp::PartialEq::eq(&1, &1));
    assert!(core::cmp::PartialEq::ne(&1.0f64, &f64::NAN));
    assert!(!std::cmp::PartialEq::eq(&true, &false));
    let crab = '\u{1F_980}';
    let letter = b'A' as char;
    println!("{crab} {crab:?} {} {} {} {}", crab as u32, crab.len_utf8(), letter.to_ascii_lowercase(), 'å'.is_alphabetic());
    println!("{} {:?} {:?} {:?} {:?}", b'\xff', '\n', '\'', b"\0\x80hi", br"\x41");
}
