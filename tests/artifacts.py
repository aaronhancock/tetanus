"""Exercise invalidation and recovery of the opt-in native cache."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def exercise(tmp, driver):
    cache = tmp / "private cache"
    env = dict(os.environ, TETANUS_CACHE=str(cache))
    source = tmp / "entry.rs"
    module = tmp / "data.rs"
    output = tmp / "executable"
    source.write_text('mod data; fn main() { println!("{}", data::n()); }\n')
    module.write_text("pub fn n() -> i32 { 17 }\n")

    def call(*cmd, expected=b"", reject=False):
        r = subprocess.run(cmd, env=env, cwd=tmp, capture_output=True, timeout=60)
        if reject:
            assert r.returncode > 0 and r.stderr, r
        else:
            assert r.returncode == 0 and r.stdout == expected, r

    def entries():
        return {f.with_suffix(""): f.stat().st_mtime_ns for f in cache.rglob("*.digest")}

    def build(path=output):
        call(driver, "build", source, "-o", path)
        call(path, expected=b"17\n")

    build()
    first = entries()
    env["TETANUS_STORE"] = str(cache)
    call(driver, "check", source)
    build()
    assert entries() == first
    env.pop("TETANUS_STORE")
    assert len(first) == 1
    stored = next(iter(first))
    assert not stored.samefile(output)
    output.unlink()
    build()
    assert entries() == first
    call(driver, "build", source, "-o", module, reject=True)
    assert module.read_text().startswith("pub fn")
    # Corruption must trigger compilation, including if only permissions change.
    stored.write_bytes(b"damaged")
    build()
    assert stored.read_bytes() == output.read_bytes()
    stored.chmod(0o600)
    build()
    stored.with_suffix(".digest").unlink()
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(build, [tmp / f"parallel{i}" for i in range(3)]))
    build()
    assert len(entries()) == 1
    call(driver, "run", source, expected=b"17\n")
    assert len(entries()) == 2
    module.write_text("pub fn n() -> i32 { 29 }\n")
    call(driver, "build", source, "-o", output)
    call(output, expected=b"29\n")
    assert len(entries()) == 3
    module.write_text("pub fn n() -> i32 { unknown() }\n")
    call(driver, "build", source, "-o", output, reject=True)
    call(output, expected=b"29\n")
    assert len(entries()) == 3
    # Different compiler selections and CPU settings never reuse an older hit.
    module.write_text("pub fn n() -> i32 { 17 }\n")
    env["BLOOD"] = shutil.which("false") or "/usr/bin/false"
    call(driver, "build", source, "-o", output, reject=True)
    call(output, expected=b"29\n")
    env["BLOOD"] = os.environ.get("BLOOD", str(ROOT / ".toolchain/bin/blood"))
    env["BLOOD_CPU"] = "generic" if env.get("BLOOD_CPU") != "generic" else "native"
    build()
    assert len(entries()) == 4
    # A shell wrapper can change its selected compiler without a file edit.
    # Changing just its advertised version must still invalidate the cache.
    if os.name == "posix":
        wrapper = tmp / "blood"
        wrapper.write_text('#!/bin/sh\nif [ "$1" = "--version" ]; then echo "blood $WRAPPER_VERSION"; exit; fi\n'
                           'exec "$REAL_BLOOD" "$@"\n')
        wrapper.chmod(0o700)
        env["REAL_BLOOD"] = env["BLOOD"]
        env["BLOOD"] = str(wrapper)
        env["BLOOD_TOOLCHAIN"] = "local"
        env["WRAPPER_VERSION"] = "first"
        build()
        build()
        assert len(entries()) == 5
        env["WRAPPER_VERSION"] = "second"
        build()
        assert len(entries()) == 6
    print("ok unchanged build, output guard, corruption, parallel writes, profiles, module edits, tool and CPU changes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tetanus-artifacts-") as tmp:
        exercise(Path(tmp), args.driver.resolve())
