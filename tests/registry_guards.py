"""Check which Cargo packages and which Rust names can use registry API lowering."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FLAGS = ("--trusted", "--reachable")
MARKER = b"// Blood API lowering: memchr::memchr"
PINNED = 'reader = { package = "memchr", version = "=2.8.4" }'
LOCAL = 'reader = { package = "memchr", path = "local" }'
CALLER = """
use reader::memchr as lookup;
fn main() { println!("{}", lookup(b'b', b"abc").unwrap()); }
"""
ALTERNATE = """
pub fn memchr(_needle: u8, _haystack: &[u8]) -> Option<usize> { Some(77) }
"""


def write(path, contents):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(contents, encoding="utf-8")


def replace_file(path, contents):
    # Replace only the private copy, even if a vendor tool used hard links.
    tmp = path.with_suffix(".tmp")
    write(tmp, contents)
    tmp.replace(path)


def exercise(root, driver):
    env = dict(os.environ, CARGO_NET_OFFLINE="true")
    env.setdefault("BLOOD", str(ROOT / ".toolchain/bin/blood") if (ROOT / ".toolchain/bin/blood").exists()
                   else "blood")

    def run(work, *args, allow_error=False):
        # Do not reuse registry build artifacts for a different source tree
        # with the same Cargo package ID (e.g. the vendor fixture).
        local = dict(env, CARGO_TARGET_DIR=str(work / "target"))
        result = subprocess.run(args, cwd=work, env=local, capture_output=True, timeout=90)
        if result.returncode < 0 or (result.returncode and not allow_error):
            raise RuntimeError(f"{work.name}: {args} failed\n{result.stderr.decode(errors='replace')[:800]}")
        return result

    def project(name, deps=PINNED, source=CALLER):
        work = root / name
        write(work / "src/main.rs", source)
        write(work / "Cargo.toml", f"""
[package]
name = "case_{name}"
version = "0.1.0"
edition = "2021"
[workspace]
[dependencies]
{deps}
""")
        if 'path = "local"' in deps:
            write(work / "local/Cargo.toml", """
[package]
name = "memchr"
version = "2.8.4"
edition = "2021"
""")
            write(work / "local/src/lib.rs", ALTERNATE)
        run(work, "cargo", "generate-lockfile", "--offline")
        return work

    def compare(work, expected, api, flags=FLAGS):
        reference = run(work, "cargo", "run", "--frozen", "--quiet").stdout
        assert reference == expected, (work.name, reference, expected)
        code = run(work, driver, "cargo", "emit", "--frozen", *flags).stdout
        if api:
            assert MARKER in code, (work.name, "expected registry API", code[:220])
        else:
            assert b"// Blood API lowering:" not in code, (work.name, "unexpected API", code[:220])
        actual = run(work, driver, "cargo", "run", "--frozen", *flags).stdout
        assert actual == reference, (work.name, reference, actual)
        print("ok", work.name, *flags, flush=True)

    def source_only(work, expected, *flags):
        # memchr still has unsupported items. As source coverage grows, an
        # ordinary translation is valid provided it agrees with Cargo.
        result = run(work, driver, "cargo", "emit", "--frozen", *flags, allow_error=True)
        if result.returncode:
            expected = (b"expected a concrete record for an associated constant" if "--reachable" in flags
                        else b"unsupported module item 'extern'")
            assert b"main.rs" in result.stderr and expected in result.stderr, result.stderr
            assert not result.stdout, result.stdout[:220]
            print("ok", work.name, *flags, "source diagnostic", flush=True)
        else:
            compare(work, expected, False, flags)

    registry = project("renamed")
    compare(registry, b"1\n", True)
    for flags in ((), ("--trusted",), (*FLAGS, "--source-only")):
        source_only(registry, b"1\n", *flags)
    for extra in ((), ("--source-only",)):
        denied = run(registry, driver, "cargo", "emit", "--frozen", "--reachable", *extra,
                     allow_error=True)
        assert denied.returncode and b"--reachable requires --trusted" in denied.stderr, denied
    print("ok reachable requires trust with either backend", flush=True)

    invalid = project("invalid", source=CALLER.replace("b'b'", "128u16"))
    checked = run(invalid, driver, "cargo", "emit", "--frozen", *FLAGS, allow_error=True)
    assert checked.returncode and b"E0308" in checked.stderr and not checked.stdout, checked
    print("ok Cargo checks API argument types before emission", flush=True)

    variable = project("variable", source="""
use reader::memchr as lookup;
fn main() {
    let index = lookup(b'b', b"abc").unwrap();
    let lookup = 85u32;
    println!("{} {}", index, lookup);
}
""")
    compare(variable, b"1 85\n", True)

    local = project("path", LOCAL)
    compare(local, b"77\n", False)
    compare(local, b"77\n", False, (*FLAGS, "--source-only"))
    patched = project("patched", PINNED + '\n[patch.crates-io]\nmemchr = { path = "local" }')
    compare(patched, b"77\n", False)
    dual = project("dual", PINNED + "\n" + LOCAL.replace("reader", "other"), """
use reader::memchr as lookup;
fn main() {
    use other::memchr as local;
    println!("{} {}", lookup(b'b', b"abc").unwrap(), local(b'b', b"abc").unwrap());
}
""")
    compare(dual, b"1 77\n", True)

    # Cargo keeps the crates.io source ID for directory replacement. A
    # different implementation outside lib.rs must not get the pinned API.
    vendor = project("vendor")
    config = run(vendor, "cargo", "vendor", "--frozen", "vendor").stdout
    write(vendor / ".cargo/config.toml", config.decode())
    package = vendor / "vendor/memchr"
    implementation = package / "src/memchr.rs"
    original = implementation.read_text(encoding="utf-8")
    signature = "pub fn memchr(needle: u8, haystack: &[u8]) -> Option<usize> {"
    assert original.count(signature) == 1
    replace_file(implementation, original.replace(signature, signature + "\n    if needle == 98 { return Some(0); }"))
    checksum = package / ".cargo-checksum.json"
    manifest = json.loads(checksum.read_text(encoding="utf-8"))
    manifest["files"]["src/memchr.rs"] = hashlib.sha256(implementation.read_bytes()).hexdigest()
    replace_file(checksum, json.dumps(manifest))
    reference = run(vendor, "cargo", "run", "--frozen", "--quiet")
    assert reference.stdout == b"0\n", reference
    source_only(vendor, reference.stdout, *FLAGS)

    top = project("top", source="mod reader {" + ALTERNATE + "}\n" + CALLER)
    compare(top, b"77\n", False)
    nested = project("nested", source="""
mod inner {
    mod reader { LOCAL_IMPLEMENTATION }
    pub fn check() -> usize { reader::memchr(b'b', b"abc").unwrap() }
}
fn main() {
    println!("{} {}", inner::check(), reader::memchr(b'b', b"abc").unwrap());
}
""".replace("LOCAL_IMPLEMENTATION", ALTERNATE))
    compare(nested, b"77 1\n", True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tetanus registry guards ") as tmp:
        exercise(Path(tmp), args.driver.resolve())
