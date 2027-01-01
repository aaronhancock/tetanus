struct BitSet(u64);

fn bit_set(indices: &[u8]) -> BitSet {
    let mut bits = 0;
    for &index in indices { bits |= 1 << (index % 64); }
    BitSet(bits)
}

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
    assert_eq!(u128::MAX.saturating_add(1), u128::MAX);
    assert_eq!(u128::MAX.saturating_mul(2), u128::MAX);
    assert_eq!(0u128.saturating_sub(1), 0);
    assert_eq!(i128::MIN.saturating_mul(-1), i128::MAX);
    assert_eq!(i128::saturating_sub(i128::MAX, -1), i128::MAX);
    assert_eq!(i128::MIN.saturating_add(-1), i128::MIN);
    assert_eq!((-3i128).saturating_mul(7), -21);
    let indices = [0u8, 63];
    assert_eq!(bit_set(&indices[..]).0, (1u64 << 63) | 1);
    println!("{} {} {}", byte, signed, (-128i8) as u16);
}
