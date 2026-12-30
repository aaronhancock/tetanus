"""Compare valid scalar pointer operations and exercise Blood-only guards."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

VALID = {
    "scalar": """
fn main() {
    let mut n = 5i32;
    let p: *mut i32 = &raw mut n;
    unsafe {
        let a = p.read();
        p.write(a + 2);
        let b = p.replace(11);
        println!("{} {} {}", a, b, p.read());
    }
    println!("{}", n);
}
""",
    "cursor": """
fn main() {
    let mut values = vec![2u32, 4, 5, 9];
    let p: *mut u32 = values.as_mut_ptr();
    unsafe {
        let end = p.add(4);
        end.sub(1).write(12);
        let middle = end.offset(-2);
        let old = middle.replace(7);
        println!("{} {} {}", old, middle.offset_from(p), p.offset_from(end));
        let shared = middle.cast_const();
        println!("{} {}", shared.read(), shared.is_null());
    }
    println!("{values:?}");
}
""",
    "between": """
use std::ptr;
fn main() {
    let source = [6u8, 7, 8, 9, 10];
    let mut dest = vec![0u8; 6];
    let r: *const u8 = source.as_ptr();
    let w = dest.as_mut_ptr();
    unsafe {
        ptr::copy_nonoverlapping(r.add(1), w.add(2), 3);
        w.copy_from_nonoverlapping(r.add(4), 1);
        ptr::write(w.add(5), ptr::read(r.add(1)));
    }
    println!("{source:?} {dest:?}");
}
""",
    "overlap": """
fn main() {
    let mut a = [1, 2, 3, 4, 5, 6];
    let q = a.as_mut_ptr();
    unsafe {
        std::ptr::copy(q, q.add(1), 5);
        q.add(2).copy_to(q, 3);
        q.add(4).copy_from(q.add(1), 2);
        q.copy_to_nonoverlapping(q.add(3), 3);
        q.add(6).copy_to_nonoverlapping(q.add(6), 0);
    }
    println!("{a:?}");
}
""",
    "views": """
use std::slice;
fn rewrite(xs: &mut [u16]) {
    let ptr = xs.as_mut_ptr();
    unsafe {
        ptr.add(2).write_unaligned(42);
        let part = slice::from_raw_parts(ptr.add(1), 2);
        println!("{} {:?}", ptr.add(2).read_unaligned(), part);
    }
}
fn main() {
    let mut a = [2u16, 4, 6, 8];
    rewrite(&mut a);
    println!("{a:?}");
}
""",
    "shared": """
fn main() {
    let data = vec![10i64, 12, 14];
    let start: *const i64 = data.as_ptr();
    let last = unsafe { start.add(2) };
    println!("{} {}", unsafe { last.read() }, unsafe { *last.sub(1) });
}
""",
    "state": """
static mut COUNTER: i32 = 0;
fn main() {
    let q = &raw mut COUNTER;
    unsafe {
        q.write(3);
        let old = std::ptr::replace(q, 7);
        println!("{} {}", old, q.read());
    }
}
""",
}
INVALID = {
    "no_unsafe": "let a = [1u8]; let p = a.as_ptr(); let n = p.read();",
    "write_shared": "let a = [1u8]; unsafe { a.as_ptr().write(3); }",
    "wrong_item": "let mut a = [1u8]; unsafe { a.as_mut_ptr().write(3u32); }",
    "incompatible_copy": "let a = [1u8]; let mut b = [0u32]; unsafe { a.as_ptr().copy_to(b.as_mut_ptr(), 1); }",
    "const_dst": "let a = [1u8]; let b = [0u8]; unsafe { a.as_ptr().copy_to(b.as_ptr(), 1); }",
    "no_copy_unsafe": "let a = [1u8]; let mut b = [0u8]; std::ptr::copy_nonoverlapping(a.as_ptr(), b.as_mut_ptr(), 1);",
    "const_write": "let mut n = 0; let p: *const i32 = &raw mut n; unsafe { p.write(2); }",
    "bad_offset": "let a = [1u8]; unsafe { let p = a.as_ptr().offset(1usize); }",
}

# The following would violate Rust pointer preconditions. Never run those
# Rust programs. Invoke only the bounded translations with no native pointers.
GUARDS = {
    "past_end": "let a = [2,3]; unsafe { println!(\"{}\", a.as_ptr().add(2).read()); }",
    "underflow": "let a = [2,3]; unsafe { println!(\"{}\", a.as_ptr().sub(1).read()); }",
    "copy_bounds": "let mut a = [2,3]; let p = a.as_mut_ptr(); unsafe { p.copy_to(p.add(1),2); }",
    "overlap": "let mut a = [2,3,4]; let p = a.as_mut_ptr(); unsafe { p.copy_to_nonoverlapping(p.add(1),2); }",
    "negative": "let a = [2,3]; unsafe { println!(\"{}\", a.as_ptr().offset(-1).read()); }",
}


def check(driver, work):
    def call(*args):
        return subprocess.run(args, cwd=work, capture_output=True, timeout=45)

    for name, body in {**VALID, **INVALID}.items():
        path = work / f"{name}.rs"
        path.write_text(body if name in VALID else "fn main() {" + body + "}")
        rust = work / "rust"
        ref = call("rustc", "--edition=2021", "-Awarnings", path, "-o", rust)
        if name in INVALID:
            result = call(driver, "check", path)
            if ref.returncode != 1 or result.returncode != 1 or b"error" not in result.stderr:
                raise AssertionError((name, ref, result))
        else:
            ref.check_returncode()
            ref = call(rust)
            ref.check_returncode()
            result = call(driver, "run", path)
            if result.returncode or (ref.stdout, ref.stderr) != (result.stdout, result.stderr):
                raise AssertionError((name, ref, result))
    for name, body in GUARDS.items():
        path = work / f"guard_{name}.rs"
        path.write_text("fn main() {" + body + "}")
        result = call(driver, "run", path)
        if not result.returncode or b"assertion_failed" not in result.stderr:
            raise AssertionError((name, result))
    print(f"Pointers: {len(VALID)} runtime matches, {len(INVALID)} matching rejections, {len(GUARDS)} bounds guards")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tetanus-pointers-") as tmp:
        check(args.driver.resolve(), Path(tmp))


if __name__ == "__main__":
    main()
