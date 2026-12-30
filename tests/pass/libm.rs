use std::fmt;

#[repr(C)]
#[derive(Clone, Copy)]
struct Pair { real: f32, imag: f32 }

#[link(name = "m")]
extern "C" {
    fn csqrtf(x: Pair) -> Pair;
    fn ccosf(x: Pair) -> Pair;
    fn hypot(x: f64, y: f64) -> f64;
    fn sin(x: f64) -> f64;
}

impl fmt::Debug for Pair {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "({}, {})", self.real, self.imag)
    }
}

impl fmt::Display for Pair {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "real={}", self.real)
    }
}

fn root(x: Pair) -> Pair { unsafe { csqrtf(x) } }

fn main() {
    let x = Pair { real: 3.0, imag: 4.0 };
    let y = Pair { real: 0.0, imag: 0.0 };
    println!("{:?} {}", root(x), x);
    println!("{}", unsafe { ccosf(y) });
    println!("{} {}", unsafe { hypot(8.0, 15.0) }, unsafe { sin(0.0) });
}
