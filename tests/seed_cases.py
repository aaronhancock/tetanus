"""Exercise preparation, isolation, invalidation and fallback of the installation store."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def exercise(tmp, executable):
    # Use a disposable installation. Nothing writes to the actual driver's seed.
    driver = tmp / "bin/tetanus"
    driver.parent.mkdir()
    shutil.copy2(executable, driver)
    seed = driver.parent / ".toolchain/tetanus-seed/v2"
    default = ROOT / ".toolchain/bin/blood"
    blood = shutil.which(os.getenv("BLOOD", str(default) if default.exists() else "blood"))
    assert blood, "Set BLOOD to a local Blood compiler"
    base = dict(os.environ, BLOOD=str(Path(blood).resolve()), BLOOD_TOOLCHAIN="local",
                BLOOD_CALLS="off", XDG_CACHE_HOME=str(tmp / "cache"))
    for key in ("TETANUS_STORE", "TETANUS_CACHE", "TETANUS_SEED"):
        base.pop(key, None)
    required = dict(base, TETANUS_SEED="required")

    def call(*cmd, env=base, expected=b"", reject=None):
        r = subprocess.run(cmd, cwd=tmp, env=env, timeout=60, capture_output=True)
        if reject is not None:
            assert r.returncode > 0 and reject in r.stderr, r
        else:
            assert r.returncode == 0 and r.stdout == expected, r

    def build(n, env=required, invalid=False):
        source = tmp / f"program{n}.rs"
        source.write_text(f'fn main() {{ println!("input_{n} {{}} {{}}", -17i64, 42u64); }}\n')
        expected = f"input_{n} -17 42\n".encode()
        program = tmp / f"output{n}"
        program.unlink(missing_ok=True)
        call(driver, "build", source, "-o", program, env=env,
             reject=b"missing or invalid Blood seed" if invalid else None)
        if invalid:
            assert not program.exists()
            return
        call(program, expected=expected)
        return program.read_bytes()

    build(0, invalid=True)
    build(0, base)
    assert not seed.exists()
    call(driver, "--prepare-seed")
    archive = seed.read_bytes()
    stamp = seed.stat().st_mtime_ns
    assert seed.parent.stat().st_mode & 0o077 == 0
    assert b"input_" not in archive
    # Validate each record boundary and verify exactly which Blood data
    # crosses from the fixed installation project into a fresh build.
    scan = "k2-objects/scan-table.v24.release"
    paths = set()
    pos = 128
    while pos < len(archive):
        size, = struct.unpack_from("<Q", archive, pos)
        path = archive[pos + 8:pos + 8 + size].decode()
        assert path == scan or path.startswith(("k2/", "k2-cache/"))
        assert "/close-cache/" not in path and not path.endswith(".lock")
        assert path not in paths
        paths.add(path)
        pos += 8 + size
        size, = struct.unpack_from("<Q", archive, pos)
        pos += 8 + size
    assert pos == len(archive) <= 2 * 1024 * 1024
    assert {"k2/HEAD", "k2-cache/selected-build/HEAD"}.issubset(paths)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(build, [1, 2, 3]))
    normal = required.copy()
    normal.pop("BLOOD_TOOLCHAIN")
    assert build(4, normal) == build(4, dict(base, TETANUS_SEED="off"))
    bad = tmp / "invalid.rs"
    bad.write_text("fn main() { no_such_function(); }\n")
    call(driver, "build", bad, "-o", tmp / "invalid", env=required, reject=b"no_such_function")
    assert not (tmp / "invalid").exists()
    assert seed.read_bytes() == archive and seed.stat().st_mtime_ns == stamp

    cpu = "generic" if base.get("BLOOD_CPU") != "generic" else "native"
    build(5, dict(required, BLOOD_CPU=cpu), invalid=True)
    build(5, dict(required, BLOOD_STD_STORE=str(tmp / "other-stdlib")), invalid=True)
    # Same filename and compiler contents, different on-disk identity.
    other_blood = tmp / "blood"
    shutil.copy2(base["BLOOD"], other_blood)
    build(5, dict(required, BLOOD=str(other_blood)), invalid=True)
    seed.parent.chmod(0o755)
    build(5, invalid=True)
    seed.parent.chmod(0o700)
    other = tmp / "copy"
    seed.rename(other)
    seed.symlink_to(other)
    build(5, invalid=True)
    seed.unlink()
    for damaged in (archive[:64], archive[:-1], archive[:-1] + bytes([archive[-1] ^ 1]),
                    bytes(2 * 1024 * 1024 + 1)):
        seed.write_bytes(damaged)
        build(5, invalid=True)
    build(5, base)
    persistent = tmp / "persistent"
    build(6, dict(required, TETANUS_STORE=str(persistent)))
    assert any(persistent.iterdir())
    call(driver, "run", tmp / "program6.rs", env=required, expected=b"input_6 -17 42\n")
    call(driver, "check", tmp / "program6.rs", env=required)
    call(driver, "--prepare-seed")
    build(7)
    print("ok isolated builds, identical binaries, rejected source, store integrity, fallback, explicit store and dev")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tetanus-seed-test-") as directory:
        exercise(Path(directory), args.driver.resolve())
