mod math {
    pub const OFFSET: i32 = 3;

    fn adjust(n: i32) -> i32 { n + self::OFFSET }

    pub mod inner {
        pub fn square(n: i32) -> i32 {
            let v = super::adjust(n);
            v * v
        }
    }

    pub fn compute(adjust: i32) -> i32 {
        pub(in crate::math) mod local {
            pub fn adjustment() -> i32 { crate::bias() }
        }
        inner::square(adjust) + local::adjustment()
    }
}

mod alternate {
    use crate::math::inner as formulas;

    pub fn compute(n: i32) -> i32 {
        formulas::square(n) - 1
    }
}

use math::compute;
use alternate::compute as other;

fn bias() -> i32 { 2 }

fn main() {
    print!("{} ", compute(1));
    let compute = 10;
    println!("math::compute {compute} {} {}", math::compute(2), other(3));
    println!("{}", crate::math::inner::square(math::OFFSET));
}
