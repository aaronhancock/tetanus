"""Check constant array sizes, repeated values and dynamic vector counts."""

import argparse
import os
from pathlib import Path
import tempfile

from opaque_cases import ROOT, exercise

# Each expression is evaluated in both type and repeat positions.
VALID = [
    "2 + 3 * 4", "(8 - 1) / 2", "14 % 4", "0b101 ^ 0x2", "(1 << 4u32) | 1",
    "0o20 >> 2", "{ 3 + 2 }", "const { 4 + 1 }", "true as usize", r"'\n' as usize",
    "4u8 as usize", "usize::MAX - usize::MAX", "!usize::MAX", "usize::BITS as usize", "u16::BITS as usize",
    "(usize::MAX << 2) & 15", "0usize", "1_2usize",
]
INVALID = {
    "1u64": "expected usize",
    "true": "expected usize",
    "1 + 2i32": "expected usize",
    "1usize - 2": "overflow",
    "usize::MAX + 1": "overflow",
    "usize::MAX * 2": "overflow",
    "1 << 64": "shift overflow",
    "1 / 0": "division by zero",
    "1 % 0": "division by zero",
    "18446744073709551616": "exceeds 64 bits",
    "dynamic": "constant array length",
    "unknown": "constant array length",
}

RUNTIME = {
    "temporary_borrow": """
        fn main() {
            let data = &mut [0u8; {1 + 4}];
            data[0] = 9;
            println!("{} {}", data.len(), data[0]);
        }
    """,
    "associated": """
        struct Chunk;
        impl Chunk {
            const WIDTH: usize = 4;
            const BYTES: usize = Self::WIDTH * 2;
            fn bytes() -> usize { Self::BYTES }
        }
        fn main() {
            let a: [u8; Chunk::BYTES] = [3; Chunk::BYTES];
            println!("{} {} {}", Chunk::bytes(), Chunk::WIDTH, a.len());
        }
    """,
    "named_sizes": """
        static STEP: usize = 1;
        const BASE: usize = 1 + 2;
        const COUNT: usize = BASE * 2;
        const OFFSET: isize = 2;
        fn main() {
            let bare: [bool; 1 as usize];
            let a: [u8; COUNT + OFFSET as usize] = [7; STEP << 3];
            println!("{} {}", a.len(), a[7]);
        }
    """,
    "repeat_once": """
        fn value() -> i32 { println!("evaluated"); 9 }
        fn main() {
            let a = [value(); 3 + 1];
            let b = [value(); 0];
            println!("{} {} {}", a.len(), a[3], b.len());
        }
    """,
    "dynamic_vector": """
        fn main() {
            let n: usize = 4;
            let x = vec![1; n + 2];
            println!("{}", x.len());
        }
    """,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    driver = parser.parse_args().driver.resolve()
    if (ROOT / ".toolchain/bin/blood").is_file():
        os.environ.setdefault("BLOOD", str(ROOT / ".toolchain/bin/blood"))
    with tempfile.TemporaryDirectory(prefix="tetanus-array-") as tmp:
        work = Path(tmp)
        for i, size in enumerate(VALID):
            source = f"fn main() {{ let arr: [i32; {size}] = [3; {size}]; }}"
            exercise(driver, work, f"constant_{i}", source)
        for i, (size, reason) in enumerate(INVALID.items()):
            prefix = "fn main() {let dynamic: usize = 1;"
            for kind, body in (("type", "let a: [u8; SIZE] = [1];"),
                               ("repeat", "let a = [1; SIZE];")):
                source = prefix + body.replace("SIZE", size) + "}"
                exercise(driver, work, f"{kind}_{i}", source, reason)
        exercise(driver, work, "unequal", "fn main(){let a:[u8;1+2]=[1;4];}", "expected [u8; 3]")
        exercise(driver, work, "uninit", "fn main(){let a:[u8;3];let b=a;}", "expected '='")
        for name, source in RUNTIME.items():
            exercise(driver, work, name, source, execute=True)
    print(f"Array sizes matched Rust on {len(VALID)} valid, {2 * len(INVALID) + 2} invalid "
          f"and {len(RUNTIME)} executions")


if __name__ == "__main__":
    main()
