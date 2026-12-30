fn main() {
    let mask = 0b1111_0000u8;
    let high = 0xAC_u16 as u8 & mask;
    let low = 0o17u8;
    let byte = high | low;
    let signed = byte as i8;
    println!("{} {} {}", byte, signed, (-128i8) as u16);
}
