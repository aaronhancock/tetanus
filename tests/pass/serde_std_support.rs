use core::cmp::Reverse;
use std::collections::HashMap;
use std::ffi::CString;
use std::hash::{BuildHasher, RandomState};
use std::num::{NonZeroI32, Saturating, Wrapping};

fn map_len<S: BuildHasher>(map: &std::collections::HashMap<u32, i32, S>) -> usize {
    map.len()
}

fn main() {
    let mut map: HashMap<u32, i32, RandomState> = HashMap::new();
    map.insert(4, 9);
    println!("{}", map_len(&map));

    let low = Reverse(i8::MIN);
    let high = Reverse(i8::MAX);
    println!("{} {} {}", low > high, low.0, high.0);
    println!("{} {}", (Saturating(250u8) + Saturating(30u8)).0,
                      (Wrapping(253u8) + Wrapping(9u8)).0);
    println!("{} {}", NonZeroI32::new(0).is_none(), NonZeroI32::new(-7).unwrap().get());

    let bytes = CString::new(vec![255u8, 65]).unwrap();
    let view = bytes.as_c_str();
    let terminated = view.to_bytes_with_nul();
    println!("{:?}", terminated);
    let error = CString::new(vec![255u8, 0, 65]).unwrap_err();
    println!("{} {:?}", error.nul_position(), error.into_vec());
}
