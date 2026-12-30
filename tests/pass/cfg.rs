#![allow(dead_code)]

#[cfg(test)]
mod tests {
    #[test]
    fn not_a_binary_test() { panic!("test only") }
}

#[cfg(target_os = "linux")]
fn platform() -> bool { cfg!(target_os = "linux") }

#[cfg(not(target_os = "linux"))]
fn platform() -> bool { !cfg!(target_os = "linux") }

#[cfg_attr(all(), derive(Debug), cfg_attr(any(), cfg(test)))]
struct Marker {
    #[cfg(any())]
    missing: NotInThisBuild,
    id: i32,
}

fn main() {
    #[cfg(any())] { unknown_function(); }
    #[cfg(all(not(test), target_pointer_width = "64"))]
    let x = Marker { id: 42 };
    println!("{x:?} {} {} {} {}", platform(), cfg!(any(unix, windows)),
             cfg!(any(target_arch = "x86_64", target_arch = "aarch64")),
             cfg!(all(target_endian = "little", not(feature = "inactive"))));
}
