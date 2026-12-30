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

REJECT = {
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
    print(f"native calls passed 2 Rust comparisons, {len(REJECT)} diagnostics and the minimum-input guard")


if __name__ == "__main__":
    main()
