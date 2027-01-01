fn main() {
    let mask = 0b1111_0000u8;
    let high = 0xAC_u16 as u8 & mask;
    let low = 0o17u8;
    let byte = high | low;
    let signed = byte as i8;
    assert_eq!(usize::wrapping_sub(0, 1), usize::MAX);
    assert_eq!(i8::MAX.wrapping_add(2), -127);
    assert_eq!(u128::MAX.wrapping_add(1), 0);
    assert_eq!(u128::MAX.wrapping_mul(3), u128::MAX - 2);
    assert_eq!(i128::MIN.wrapping_sub(1), i128::MAX);
    assert_eq!(i128::MIN.wrapping_neg(), i128::MIN);
    assert_eq!(u32::wrapping_shl(1, 33), 2);
    assert_eq!((-2i8).wrapping_shr(9), -1);
    assert_eq!(1u128.wrapping_shl(129), 2);
    println!("{} {} {}", byte, signed, (-128i8) as u16);
}
