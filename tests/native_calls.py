"""Exercise C declaration safety and the symbol allowlist without external crates."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
UNSAFE = 'unsafe extern "C" { fn abs(input: i32) -> i32; }'
SAFE = 'unsafe extern "C" { safe fn abs(input: i32) -> i32; }'
UNGUARDED = 'fn main() { let n = abs(-2); }'

ARRAY_CURSOR = """
struct ByteTable { data: [u8; 4] }
struct ArrayCursor { pointer: *const u8, length: u8 }
impl ByteTable {
    unsafe fn select(&self, index: usize) -> ArrayCursor {
        ArrayCursor { pointer: unsafe { self.data.as_ptr().add(index) }, length: 2 }
    }
}
"""

STATIC_WORD_LOOKUP = """
#[repr(C, align(2))]
struct AlignedLookup([u8; 6]);
static ALIGNED_LOOKUP: AlignedLookup = AlignedLookup(*b"ABCDEF");
unsafe fn lookup_static_word(index: usize) -> &'static u16 {
    unsafe { &*ALIGNED_LOOKUP.0.as_ptr().cast::<u16>().add(index) }
}
"""

REJECT = {
    "static_word_reference_escape": (
        STATIC_WORD_LOOKUP + "fn main() { let held = unsafe { lookup_static_word(0) }; "
        "println!(\"{}\", *held); }",
        "expected an immediate static word copy",
    ),
    "array_cursor_layout": (
        ARRAY_CURSOR + "fn main() { println!(\"{}\", std::mem::size_of::<ArrayCursor>()); }",
        "unsupported dispatch layout query",
    ),
    "borrowed_array_cursor_field": (
        ARRAY_CURSOR + "fn main() { let table = ByteTable { data: [1, 2, 3, 4] }; "
        "let cursor = unsafe { table.select(1) }; let length = &(cursor.length); "
        "println!(\"{}\", *length); }",
        "expected a direct array cursor read",
    ),
    "unguarded_inline_asm": (
        'use std::arch::asm; fn main() { let mut word = 42u64; '
        'asm!("/*{0}*/", inout(reg) word); println!("{}", word); }',
        "inline assembly requires unsafe",
    ),
    "inline_asm_instruction": (
        'use std::arch::asm; fn main() { let mut word = 42u64; '
        'unsafe { asm!("/*{0}*/ nop", inout(reg) word); } println!("{}", word); }',
        "unsupported inline assembly template",
    ),
    "unguarded_constant_array_read": (
        "const WORDS: [u64; 2] = [11, 42]; "
        "fn main() { let value = *WORDS.as_ptr(); println!(\"{}\", value); }",
        "dereferencing a raw pointer requires unsafe",
    ),
    "paired_union_observable_layout": (
        """
        #[derive(Clone, Copy)]
        struct Wide(u32, u32);
        #[derive(Clone, Copy)]
        union Storage { narrow: u8, wide: Wide }
        type Read = unsafe fn(&Entry) -> u32;
        struct Entry { read: Read, storage: Storage }
        impl Entry {
            fn get(&self) -> u32 { unsafe { (self.read)(self) } }
            fn narrow() -> Entry { Entry { read: read_narrow, storage: Storage { narrow: 15 } } }
            fn wide() -> Entry { Entry { read: read_wide, storage: Storage { wide: Wide(70, 7) } } }
        }
        unsafe fn read_narrow(arg: &Entry) -> u32 { arg.storage.narrow as u32 }
        unsafe fn read_wide(arg: &Entry) -> u32 {
            let backing = arg.storage.wide;
            backing.0 + backing.1
        }
        fn main() {
            let size = std::mem::size_of::<Entry>();
            println!("{} {} {}", Entry::wide().get(), Entry::narrow().get(), size);
        }
        """,
        "unsupported dispatch layout query",
    ),
    "unguarded_local_union_read": (
        "fn main() { union Bits { bits: u32, float: f32 } "
        "let value = Bits { bits: 1 }; let _ = value.float; }",
        "reading a union field requires unsafe",
    ),
    "unguarded_aggregate_union_read": (
        "#[repr(C)] #[derive(Copy, Clone)] struct Words { low: u32, high: u32 } "
        "#[repr(C)] union Bits { words: Words, packed: u64 } "
        "fn main() { let value = Bits { packed: 1 }; let words = value.words; println!(\"{}\", words.low); }",
        "reading a union field requires unsafe",
    ),
    "unguarded_byte_read": (
        "fn main() { let data = [0u8; 8]; let x = data.as_ptr().cast::<u32>().read_unaligned(); }",
        "raw pointer read requires unsafe",
    ),
    "const_spin_hint": ("const fn wait() { std::hint::spin_loop(); } fn main() {}", "not a const function"),
    "missing_unsafe": (UNSAFE + UNGUARDED, "requires an unsafe block"),
    "explicit_unsafe": (UNSAFE.replace("fn abs", "unsafe fn abs") + UNGUARDED, "requires an unsafe block"),
    "scoped_unsafe": (UNSAFE + "fn main() { unsafe { abs(1); } abs(2); }", "requires an unsafe block"),
    "unsafe_caller": (UNSAFE + "fn main() { let f = || abs(-2); unsafe { f(); } }", "requires an unsafe block"),
    "shadowed": (SAFE + "fn main() { let abs = 1; abs(-2); }", "shadows native function"),
    "unchecked_declaration": (SAFE.removeprefix("unsafe ") + UNGUARDED, "requires unsafe extern"),
    "wrong_abi": (SAFE.replace('"C"', '"Rust"') + UNGUARDED, "expected"),
    "wrong_input": (SAFE.replace("input: i32", "input: u32") + "fn main() {}", "C abs requires"),
    "wrong_output": (SAFE.replace("-> i32", "-> i64") + "fn main() {}", "C abs requires"),
    "wrong_arity": (SAFE.replace("input: i32", "") + "const N: i32 = abs(); fn main() {}", "C abs requires"),
    "duplicate": (SAFE + UNSAFE + "fn main() {}", "duplicate declaration"),
    "unknown": (SAFE.replace("fn abs", "fn unlisted") + "fn main() {}", "unsupported native function"),
    "unlinked_math": ('unsafe extern "C" { safe fn sin(x: f64) -> f64; } fn main() {}', "require #[link"),
    "mixed_safety": (
        SAFE + '#[link(name = "m")] unsafe extern "C" { fn sqrt(x: f64) -> f64; }'
        "fn main() { let n = abs(-2); sqrt(4.0); }",
        "requires an unsafe block",
    ),
}

NATIVE_PACKAGE = ARRAY_CURSOR + STATIC_WORD_LOOKUP + """
use std::arch::asm;
mod exported {
    pub use core::hint as hints;
    pub use core::marker::{PhantomData, Unpin};
    pub use core::ops::Drop as OnDrop;
    pub use std::hint::spin_loop as pause;
}
struct State;
impl exported::OnDrop for State {
    fn drop(&mut self) { exported::pause(); }
}
#[repr(C)]
#[derive(Copy, Clone)]
union Bits { words: Words, packed: u64 }
#[repr(C)]
#[derive(Copy, Clone)]
struct Words { low: u32, high: u32 }
#[derive(Copy, Clone)]
union ScalarBits { wide: u64, word: u32, bytes: [u8; 8] }

#[derive(Clone, Copy)]
struct LookupWord { hi: u64, lo: u64 }
const LOOKUP_WORDS: [LookupWord; 2] = [LookupWord { hi: 3, lo: 5 }, LookupWord { hi: 7, lo: 11 }];

fn lookup_word(index: usize) -> u64 {
    let mut cursor = LOOKUP_WORDS.as_ptr();
    cursor = unsafe { cursor.add(index) };
    unsafe { asm!("/*{0}*/", inout(reg) cursor); }
    let word = unsafe { *cursor };
    word.hi + word.lo
}

fn scalar_bits() -> (u8, u8, u8, u32, usize, usize) {
    let mut bits = ScalarBits { wide: 0x8877665544332211 };
    let before = bits;
    bits.word = 0x04030201;
    match bits { ScalarBits { bytes: _ | _ } => {} }
    let bytes = unsafe { bits.bytes };
    (bytes[0], bytes[3], bytes[4], unsafe { before.word },
        std::mem::size_of::<ScalarBits>(), std::mem::align_of::<ScalarBits>())
}

fn union_words() -> (u64, u32, u32) {
    let mut value = Bits { words: Words { low: 0x44332211, high: 0x88776655 } };
    let packed = unsafe { value.packed };
    value.packed = 0x04030201;
    let words = unsafe { value.words };
    (packed, words.low, words.high)
}
fn local_unions() -> (f32, i32) {
    let union = 0x40000000u32;
    let first = {
        #[repr(C)]
        union View { bits: u32, float: f32 }
        impl View {
            fn read(&self) -> f32 { unsafe { self.float } }
        }
        let value = View { bits: union };
        value.read()
    };
    let second = {
        union View { bits: u32, signed: i32 }
        let value = View { bits: u32::MAX };
        unsafe { value.signed }
    };
    (first, second)
}
fn wrapped_union() -> (u32, u32, usize, usize) {
    #[derive(Copy, Clone)]
    struct Inner(u32);
    #[derive(Copy, Clone)]
    struct Wrapped(Inner);
    union Value { empty: (), bits: u32, wrapped: Wrapped }
    fn read(value: &Value) -> u32 { unsafe { value.wrapped.0.0 } }
    fn make() -> Value {
        println!("construct");
        Value { bits: 0 }
    }
    let mut value = Value { empty: () };
    value.bits = 0x88776655;
    value.empty = { println!("write unit"); };
    let before = read(&value);
    unsafe {
        let Value { bits: bound } = value;
        assert_eq!(bound, before);
        let via_match = match value {
            Value { bits: 42 } => 0u32,
            Value { bits: copied } => copied,
        };
        assert_eq!(via_match, before);
    }
    value.wrapped = Wrapped(Inner(42));
    unsafe {
        assert!(match value { Value { bits: 42 } => true, _ => false });
    }
    let _ = unsafe { make().empty };
    (before, unsafe { value.bits }, std::mem::size_of::<Value>(), std::mem::align_of::<Value>())
}
fn enum_layouts() -> (u32, u8, usize, usize, usize, usize) {
    #[repr(u32)]
    #[derive(Clone, Copy)]
    enum Tag { First, Last }
    #[repr(C)]
    union Overlay { tag: Tag, bits: u32 }
    #[repr(C)]
    enum Wide { Entry(u8), Empty }
    #[repr(C, u8)]
    enum Compact { Entry(u8), Empty }
    #[repr(C, u16)]
    enum Medium { Entry(u8), Empty }
    #[repr(C)]
    struct Mixed { first: u8, second: u32, third: u16 }
    let overlay = Overlay { bits: 1 };
    let tag = unsafe { overlay.tag };
    let data = match Compact::Entry(42) { Compact::Entry(value) => value, Compact::Empty => 0 };
    (tag as u32, data, std::mem::size_of::<Wide>(), std::mem::size_of::<Compact>(),
     std::mem::size_of::<Option<Medium>>(), std::mem::size_of::<Mixed>())
}
fn spin<T: exported::Unpin>(_: exported::PhantomData<T>) {
    let _state = State;
    use exported::hints::spin_loop as wait;
    wait();
    exported::pause();
}
fn address_delta(bytes: &[u8]) -> (usize, u32) {
    let first = bytes.as_ptr();
    let second = unsafe { first.add(1) };
    let word = unsafe { second.cast::<u32>().read_unaligned() };
    (second.addr() - first as usize, word)
}
unsafe fn prefix_end(
    left: *const u8, left_end: *const u8, right: *const u8, right_end: *const u8,
) -> Option<*const u8> {
    let left_len = unsafe { left_end.offset_from(left) };
    let right_len = unsafe { right_end.offset_from(right) };
    if left_len >= right_len { Some(unsafe { left.add(right_len as usize) }) } else { None }
}
fn prefix_offset(haystack: &[u8], needle: &[u8]) -> isize {
    let left = haystack.as_ptr();
    let right = needle.as_ptr();
    unsafe {
        let end = prefix_end(left, left.add(haystack.len()), right, right.add(needle.len()));
        if let Some(found) = end { found.offset_from(left) } else { -1 }
    }
}
fn main() {
    let worker = std::thread::spawn(|| spin(exported::PhantomData::<u8>));
    std::hint::spin_loop();
    worker.join().unwrap();
    let bytes = [7u8; 8];
    let prefix = [7u8; 2];
    println!("{:?} {}", address_delta(&bytes[..]), prefix_offset(&bytes[..], &prefix[..]));
    println!("{:?}", scalar_bits());
    println!("{:?} {} {}", union_words(), std::mem::size_of::<Bits>(), std::mem::align_of::<Bits>());
    println!("{:?}", local_unions());
    println!("{:?}", wrapped_union());
    println!("{:?}", enum_layouts());
    assert_eq!(lookup_word(1), 18);
    let table = ByteTable { data: [1, 3, 7, 9] };
    let cursor = unsafe { table.select(2) };
    assert_eq!(unsafe { *cursor.pointer }, 7);
    assert_eq!(cursor.length, 2);
    unsafe {
        let first = *lookup_static_word(0);
        let last = *lookup_static_word(2);
        assert_eq!((first, last), (0x4241u16, 0x4645u16));
    }
    let mut destination = [0u8; 6];
    unsafe {
        destination.as_mut_ptr().add(1).cast::<u16>().write_unaligned(*lookup_static_word(1));
        destination.as_mut_ptr().add(3).cast::<u16>().write_unaligned(0x0403u16);
    }
    assert_eq!(destination, [0u8, 67, 68, 3, 4, 0]);
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    driver = parser.parse_args().driver.resolve()
    blood = ROOT / ".toolchain/bin/blood"
    if blood.is_file():
        os.environ.setdefault("BLOOD", str(blood))
    with tempfile.TemporaryDirectory(prefix="tetanus-native-") as tmp:
        for stem in ("native_abs", "native_unsafe"):
            path = HERE / "pass" / (stem + ".rs")
            exe = Path(tmp) / stem
            subprocess.run([os.environ.get("RUSTC", "rustc"), "--edition=2024", path, "-o", exe],
                           timeout=30, check=True)
            rust = subprocess.check_output([exe], timeout=10)
            actual = subprocess.check_output([driver, "run", path], timeout=30)
            if actual != rust or rust != path.with_suffix(".out").read_bytes():
                raise AssertionError(f"{stem} output mismatch, Rust {rust!r}, Tetanus {actual!r}")
        for stem, (source, diagnostic) in REJECT.items():
            path = Path(tmp) / f"{stem}.rs"
            path.write_text(source)
            result = subprocess.run([driver, "check", path], capture_output=True, text=True, timeout=30)
            if result.returncode != 1 or diagnostic not in result.stderr:
                raise AssertionError(f"{stem} expected {diagnostic!r}, got {result.stderr!r}")
        # Never call C abs(INT_MIN) in the reference. Its result is undefined.
        path = Path(tmp) / "minimum.rs"
        path.write_text(SAFE + "fn magnitude(n: i32) -> i32 { abs(n) }"
                        "fn main() { let n = magnitude(-2147483648); }")
        result = subprocess.run([driver, "run", path], capture_output=True, text=True, timeout=30)
        if result.returncode == 0 or "assertion_failed" not in result.stderr:
            raise AssertionError(f"missing native input guard, got {result.stderr!r}")
        if blood.is_file() or "BLOOD" in os.environ:
            path = Path(tmp) / "native_package.rs"
            path.write_text(NATIVE_PACKAGE)
            package = Path(tmp) / "emitted"
            args = [driver, "emit", path, "--emit-package", package]
            subprocess.run(args, timeout=30, check=True)
            manifest = (package / "package.blood").read_text()
            sidecars = {name: (package / name).read_bytes() for name in ("spin_hint.c", "byte_address.c")}
            if ('symbols: ["tt_spin_loop_hint", "tt_byte_address"]' not in manifest
                    or 'c_sources: ["spin_hint.c", "byte_address.c"]' not in manifest):
                raise AssertionError(f"unexpected native package grants {manifest}")
            result = subprocess.run(args, capture_output=True, text=True, timeout=30)
            if result.returncode != 1 or any((package / name).read_bytes() != data for name, data in sidecars.items()):
                raise AssertionError(f"existing package was not protected: {result}")
            translated = Path(tmp) / "native-blood"
            subprocess.run([os.environ["BLOOD"], "build", "--offline", "-o", translated],
                           cwd=package, timeout=60, check=True)
            reference = Path(tmp) / "native-rust"
            subprocess.run([os.environ.get("RUSTC", "rustc"), "--edition=2024", path, "-o", reference],
                           timeout=30, check=True)
            if subprocess.check_output([translated], timeout=10) != subprocess.check_output([reference], timeout=10):
                raise AssertionError("standalone native package differs from Rust")
    print(f"native calls passed Rust comparisons, {len(REJECT)} diagnostics and the minimum-input guard")


if __name__ == "__main__":
    main()
