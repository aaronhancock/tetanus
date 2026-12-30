"""Compare Cargo target selection for --benches and explicit --bench."""

import argparse
from pathlib import Path
import os
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = """[package]
name = "probe"
version = "0.1.0"
edition = "2021"
[features]
extra = []
"""
TABLES = r'''
[package.metadata]
reason = """
[[bench]]
name="automatic"
bench=false
"""
flags = [ { bench = true }, # [[bin]]
          { nested = ["a#b", "[[bench]]"] } ]

["lib"]
bench = false
[[bin]]
name = 'probe'
bench = false
[[bench]]
"b\u0065nch" = false
name = "same" # order should not matter
[[example]]
bench = true
name = "sa\u006de"
[[test]]
name = "same"
bench = true
[[bench]]
name = "gated"
required-features = ["extra"]
'''
INLINE = """
lib.bench = false
bin = [{name='probe', bench=false}]
bench = [
    {name='same', bench=false},
    {name='gated', required-features=['extra']},
]
example = [{name="same", bench=true}]
test = [{name="same", bench=true}]
"""


def check(driver, work):
    def run(tool, *args, success=True):
        result = subprocess.run([tool, *args], cwd=work, text=True, capture_output=True, timeout=90)
        if (result.returncode == 0) != success or "blood trap:" in result.stderr:
            raise AssertionError((tool, args, result.stdout, result.stderr))
        return sorted(re.findall(r"^(probe_\w+): test$", result.stdout, re.MULTILINE))

    def listing(*flags):
        args = ("test", "--offline", *flags, "--", "--list")
        expected = run("cargo", *args)
        actual = run(driver, "cargo", *args)
        if not expected or actual != expected:
            raise AssertionError((args, expected, actual))

    for name in ("src/lib", "src/main", "benches/automatic", "benches/same", "benches/gated",
                 "examples/same", "tests/same", "tests/unselected"):
        path = work / f"{name}.rs"
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"fn main() {{}}\n#[test] fn probe_{name.replace('/', '_')}() {{}}\n")
    manifest = work / "Cargo.toml"
    manifest.write_text(PACKAGE)
    listing("--benches")
    manifest.write_text(PACKAGE + TABLES)
    listing("--benches")
    listing("--benches", "--locked", "--features", "extra")
    listing("--bench", "same")
    manifest.write_text(INLINE + PACKAGE)
    listing("--benches")
    listing("--benches", "--tests")

    # A disabled target with a type error must be skipped for the group
    # and checked when selected by name. Neither tool runs this program.
    (work / "benches/same.rs").write_text('#[test] fn bad() { let n: u8 = "wrong"; }\n')
    for cmd in (["cargo"], [driver, "cargo"]):
        run(*cmd, "check", "--offline", "--benches")
        run(*cmd, "check", "--offline", "--bench", "same", success=False)
    print("bench targets: 6 matching listings, 2 matching check outcomes")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    os.environ["PATH"] = str(ROOT / ".toolchain" / "bin") + os.pathsep + os.environ["PATH"]
    os.environ.setdefault("BLOOD_TOOLCHAIN", "local")
    os.environ.setdefault("BLOOD_CALLS", "off")
    with tempfile.TemporaryDirectory(prefix="tetanus-bench-") as tmp:
        os.environ["CARGO_HOME"] = str(Path(tmp) / "home")
        os.environ["CARGO_TARGET_DIR"] = str(Path(tmp) / "target")
        check(args.driver.resolve(), Path(tmp))


if __name__ == "__main__":
    main()
