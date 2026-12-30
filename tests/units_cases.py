"""Compare generic conversions, text indices and standard operations with rustc."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

WIDEN = "fn widen<T:Into<u64>>(n:T)->u64 { n.into() }"
CASES = {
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
    "nonconst": "fn f()->i32 {1} const fn g()->i32 {f()} fn main(){g();}",
    "const_io": 'const fn f(){println!("no");} fn main(){f();}',
    "float_precision": "fn main(){ let v=f32::from(1u32); }",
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
