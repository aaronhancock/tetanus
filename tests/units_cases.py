"""Compare generic conversions, text indices and standard operations with rustc."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

WIDEN = "fn widen<T:Into<u64>>(n:T)->u64 { n.into() }"
CASES = {
    "const_array_from_collect": """
        struct Items { values: Vec<u32> }
        impl<T: Into<u32>, const N: usize> From<[T; N]> for Items {
            fn from(array: [T; N]) -> Self {
                Items { values: array.into_iter().map(Into::into).collect() }
            }
        }
        fn main() {
            let first: Items = [7u16, 11, 13].into();
            let next = Items::from([8u8; 4]);
            let empty = Items::from([0u16; 0]);
            println!("{} {} {} {} {}", first.values.len(), first.values[1],
                next.values.len(), next.values[2], empty.values.len());
        }
    """,
    "float_category": """
        use core::num::FpCategory::{Infinite, Nan, Normal, Subnormal, Zero};

        fn rank(category: std::num::FpCategory) -> i32 {
            match category {
                Nan => 0, Infinite => 1, Zero => 2, Subnormal => 3, Normal => 4,
            }
        }

        fn main() {
            println!("{} {} {} {} {}",
                rank(f32::NAN.classify()), rank(f32::NEG_INFINITY.classify()),
                rank((-0.0f32).classify()), rank(f32::from_bits(1).classify()),
                rank(1.0f32.classify()));
            println!("{} {} {} {} {}",
                rank(f64::NAN.classify()), rank(f64::INFINITY.classify()),
                rank(0.0f64.classify()), rank(f64::from_bits(1).classify()),
                rank((-1.0f64).classify()));
        }
    """,
    "float_to_wide": """
        fn cast(x: f64) { println!("{} {}", x as u128, x as i128); }
        fn main() {
            const MIN: i128 = f32::NEG_INFINITY as i128;
            const MAX: u128 = f64::INFINITY as u128;
            println!("{} {} {}", MIN, MAX, f32::NAN as i128);
            cast(0.99);
            cast(-2.75);
            cast(18446744073709555712.0);
            cast(-18446744073709555712.0);
            cast(170141183460469231731687303715884105728.0);
            cast(1e40);
            cast(-1e40);
            cast(f64::NAN);
            println!("{}", f32::MAX as u128);
        }
    """,
    "mixed_shifts": """
        fn count() -> u64 { println!("count"); 3 }
        fn main() {
            let n = 2i128;
            let mut x = -64i8;
            x >>= count();
            x <<= 1u16;
            let mut big = 1u128;
            big <<= 96u8;
            let k = 1usize;
            println!("{} {} {} {}", x, x >> n, big >> 64i64, 8u16 << &k);
        }
    """,
    "integer_operators": """
        use std::ops::{Add, Sub, Mul, Div, Rem, Shl, Shr, BitXor, BitAnd, BitOr};
        fn main() {
            let n = 13u16;
            println!("{} {} {}", n.add(1).sub(5).mul(2), n.div(3), n.rem(5));
            println!("{} {}", n.shl(2i8).shr(1u64), n.bitxor(3).bitand(7).bitor(1));
        }
    """,
    "block_integers": """
        enum Tag { A = -5 >> 1usize, B = 3 << 3u8 }
        fn main() {
            { static N: i8 = 10 << 4u32; println!("{}", N); }
            { const N: i32 = -32 >> 2u8; println!("{}", N); }
            println!("{} {}", Tag::A as isize, Tag::B as isize);
        }
    """,
    "generic_from": """
        struct Wrapper<T>(T);
        impl<T: Copy> From<T> for Wrapper<T> {
            #[inline]
            fn from(value: T) -> Self { Wrapper(value) }
        }
        fn main() {
            let a: Wrapper<u32> = 7u32.into();
            let b = Wrapper::<i16>::from(9i16);
            let c = Wrapper::from(11usize);
            println!("{} {} {}", a.0, b.0, c.0);
        }
    """,
    "checked_integers": """
        fn main() {
            let x: u16 = 10_000.try_into().expect("scale");
            let y: u128 = 999.try_into().unwrap();
            println!("{} {} {} {}", x, y, u8::try_from(x).is_err(), i8::try_from(128u8).is_err());
            println!("{} {} {}", u32::try_from(-1i32).is_err(), u64::try_from(y).unwrap(),
                     i128::try_from(u128::MAX).is_err());
        }
    """,
    "checked_integer_methods": """
        fn capacity(n: usize) -> Option<usize> {
            n.checked_add(1).and_then(usize::checked_next_power_of_two)
        }
        fn main() {
            println!("{:?} {:?} {:?} {:?}", capacity(0), capacity(4),
                     capacity(core::usize::MAX), capacity(1usize << 63));
            println!("{:?} {:?}", i8::checked_add(127, 1), std::i64::MIN.checked_sub(1));
            println!("{:?} {:?} {:?} {:?}", 65u8.checked_next_power_of_two(),
                     129u8.checked_next_power_of_two(), 200u8.checked_mul(2), (-3i16).checked_mul(5));
        }
    """,
    "wide_unsigned": """
        const SCALE: u128 = 10_000_000_000_000_000;
        const EDGE: u128 = (1u128 << 64) + 17;
        fn divide(n: u128, d: u128) {
            let q = n / d;
            let r = n % d;
            println!("{} {} {}", q, r, q * d + r == n);
        }
        fn main() {
            let top = 340282366920938463463374607431768211455u128;
            let half = u128::from(u64::MAX);
            divide(top, SCALE);
            divide(top, EDGE);
            let mut n = half;
            n += 1;
            n >>= 3u8;
            n *= 5;
            println!("{} {}", n, u128::from(i64::MIN.unsigned_abs()));
            println!("{} {} {:X} {}", top == u128::MAX, half * half, top - EDGE, EDGE as u8);
            println!("{} {} {} {}", top >> 64, EDGE << 64, (top & half) + 1, top.to_string());
        }
    """,
    "wide_signed": """
        const LOW: i128 = -170141183460469231731687303715884105728;
        fn divide(n: i128, d: i128) {
            let q = n / d;
            let r = n % d;
            println!("{} {} {} {}", q, r, q * d + r == n, n >> 68);
        }
        fn main() {
            divide(LOW, i128::MAX);
            divide(i128::MAX, -55);
            divide(-11, 4);
            let x = -2i8;
            println!("{} {} {} {:x}", LOW == i128::MIN, LOW.unsigned_abs(), x as u128, -2i128);
            println!("{} {} {} {}", u128::MAX as i128, !LOW, i128::BITS, std::mem::size_of::<i128>());
        }
    """,
    "math": """
        fn strength(n:u16)->f32 {
            let amount=f32::from(n)/f32::from(u16::MAX);
            amount.powf(2.0).cbrt()
        }
        fn main(){
            println!("{} {}", (strength(23156)*1000.) as i32, (strength(65535)*1000.) as i32);
        }
    """,
    "const_calls": """
        mod readings {
            pub const fn adjust(k:u16)->u16 { k+1 }
            pub struct Reading { pub raw:u16, pub limit:u16 }
            impl Reading {
                pub const fn new(raw:u16)->Self { Self { raw, limit:u16::MAX } }
                pub const fn next(&self)->u16 { adjust(self.raw) }
            }
        }
        use readings::Reading;
        fn main(){
            let n=Reading::new(16);
            println!("{} {}", n.next(), n.limit);
        }
    """,
    "into_bounds": WIDEN + """
        fn count<T>(n:T)->u64 where T:Into<u64> { let a:u64=n.into(); a+1 }
        fn main(){println!("{} {} {}",widen(23u16),widen(42u64),count(9u8));}
    """,
    "custom_into": WIDEN + """
        struct Value(u64);
        impl From<Value> for u64 { fn from(v:Value)->Self { v.0 } }
        fn main(){println!("{}",widen(Value(14)));}
    """,
    "from_bounds": """
        fn keep<T:From<u8>>(n:T)->T { n }
        fn main(){println!("{} {}",keep(8u8),keep(2u32));}
    """,
    "enumerated_chars": """
        use std::char;
        fn main(){
            let mut last=char::MAX;
            for (i,c) in "aα🦀".chars().enumerate(){
                println!("{} {} {}",i,c,usize::from(c!=last)); last=c;
            }
            println!("{}",char::MAX as u32);
        }
    """,
    "ordering": """
        use std::cmp::{min, max as upper};
        fn main(){ println!("{} {} {}",min(5,8),upper(19,6),std::cmp::min('x','z')); }
    """,
    "nested_group": """
        use std::{cmp::{min,max}, mem::swap as exchange};
        fn main(){
            let mut a=min(-5,3); let mut b=max(8,2);
            exchange(&mut a, &mut b);
            println!("{} {}",a,b);
        }
    """,
    "swap_vectors": """
        use std::mem;
        fn main(){
            let mut a=vec![4,8]; let mut b=vec![1,2,3];
            mem::swap(&mut a,&mut b);
            println!("{} {} {} {}",a.len(),a[0],b.len(),b[0]);
        }
    """,
}
INVALID = {
    "const_array_from_unknown_bound": """
        struct Items;
        impl<T: Unknown, const N: usize> From<[T; N]> for Items {
            fn from(_value: [T; N]) -> Self { Items }
        }
        fn main() {}
    """,
    "negative_shift": "fn main(){let _=1u8>> -1i32;}",
    "mutable_shift": "fn main(){let x=2u8; let r=&mut 1u8; let _=x<<r;}",
    "shift_noninteger": "fn main(){let mut x=3u8; x<<=true;}",
    "shift_overflow": "fn main(){let _=1u8<<256u32;}",
    "tag_overflow": "enum Tag{A=1<<64u8} fn main(){}",
    "op_scope": "fn main(){1u32.add(2);}",
    "op_type": "use std::ops::Add; fn main(){1u32.add(2i32);}",
    "static_capture": "fn main(){let x=1; static N:i32=x;}",
    "static_scope": "fn main(){{static N:i32=1;} let _=N;}",
    "wide_literal": "const X:u128=340282366920938463463374607431768211456; fn main(){}",
    "signed_literal": "const X:i128=170141183460469231731687303715884105728; fn main(){}",
    "wide_add": "const X:i128=i128::MAX+1; fn main(){}",
    "wide_sub": "const X:u128=0u128-1; fn main(){}",
    "wide_multiply": "const X:u128=(1u128<<64)*(1u128<<64); fn main(){}",
    "wide_negate": "const X:i128=-i128::MIN; fn main(){}",
    "wide_divide": "const X:i128=i128::MIN / -1; fn main(){}",
    "wide_shift": "const X:u128=1u128<<128; fn main(){}",
    "wide_extent": "fn main(){let a:[u8;1<<18446744073709551616u128]=[1];}",
    "nonconst": "fn f()->i32 {1} const fn g()->i32 {f()} fn main(){g();}",
    "const_io": 'const fn f(){println!("no");} fn main(){f();}',
    "float_precision": "fn main(){ let v=f32::from(1u32); }",
    "float_from_bits_wrong_width": "fn main(){ let _ = f64::from_bits(1u32); }",
    "signed": WIDEN + "fn main(){widen(-1i32);}",
    "from_narrow": "fn keep<T:From<u16>>(n:T)->T { n } fn main(){keep(8u8);}",
    "shared": "fn main(){let a=2; let b=3; std::mem::swap(&a,&b);}",
    "not_mut": "fn main(){let a=2; let mut b=3; std::mem::swap(&mut a,&mut b);}",
    "alias": "fn main(){let mut a=2; std::mem::swap(&mut a,&mut a);}",
    "mismatch": "fn main(){let mut a=2; let mut b=true; std::mem::swap(&mut a,&mut b);}",
    "bad_min": "use std::cmp::min; fn main(){min(1u8,2u16);}",
}


def run(driver, work):
    for name, source in {**CASES, **INVALID}.items():
        path = work / f"{name}.rs"
        path.write_text(source)
        outputs = []
        for tool in ("rust", "translated"):
            binary = work / tool
            check = name in INVALID
            cmd = (["rustc", "--edition=2021", "-Awarnings", path, "-o", binary] if tool == "rust"
                   else [driver, "check", path] if check else [driver, "build", path, "-o", binary])
            result = subprocess.run(cmd, cwd=work, capture_output=True, timeout=60)
            if result.returncode != int(check) or b"blood trap:" in result.stderr:
                raise AssertionError((name, tool, result.returncode, result.stderr))
            if not check:
                native = subprocess.run([binary], cwd=work, capture_output=True, timeout=5, check=True)
                outputs.append((native.stdout, native.stderr))
        if outputs and outputs[0] != outputs[1]:
            raise AssertionError((name, outputs))
    print(f"units: {len(CASES)} runtime matches and {len(INVALID)} matching rejections")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tetanus-units-") as tmp:
        run(args.driver.resolve(), Path(tmp))
