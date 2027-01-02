macro_rules! define_square {
    ($name:ident, $ty:ty) => {
        fn $name(x: $ty) -> $ty {
            x * x
        }
    };
}

macro_rules! add {
    () => {
        0
    };
    ($a:expr, $b:expr) => {
        $a + $b
    };
}

macro_rules! square_sum {
    ($($x:expr),+ $(,)?) => {
        0 $(+ square($x))+
    };
}

macro_rules! scale {
    ($n:expr, $($x:expr),*) => { vec![$($n * $x),*] };
}

define_square!(square, i32);

macro_rules! identity_underscore { ($_:tt) => { $_ }; }
macro_rules! discard_tokens { ($($_:tt)*) => {}; }

fn main() {
    assert_eq!(identity_underscore!(17u8), 17);
    discard_tokens!(r#let#tag);
    let a = 2 * add!(1, 2);
    let b = square_sum![1, 1 + 2, add!(3, 1),];
    let c = scale!(2, 1, 2 + 1, add!());
    println!("{a} {b} {c:?}");
}
