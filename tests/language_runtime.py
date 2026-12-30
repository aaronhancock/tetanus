"""Compare reviewed Rust Book listings with rustc and Tetanus."""

import argparse
import csv
import hashlib
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from book import ROOT, programs


# 258 only parses an address. 644 defines a pool but never creates one.
# Exclude the invalid raw slice in 556 and all of the TCP server listings.
REVIEWED = {f"trpl_{n}" for n in (
    258, *range(431, 439), 550, 553, 555, 560, 582, 583, 602, 644,
)}


def reviewed_sources():
    """Check the entire allowlist before building or running any listing."""
    pins = {}
    with (ROOT / "tests/language-v0.4.csv").open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            key = row["id"]
            if key in REVIEWED:
                if key in pins:
                    raise SystemExit(f"Duplicate source pin for {key}")
                pins[key] = row["edition"], row["source_sha256"]

    found = {}
    for key, _, edition, source in programs("book", "trpl", "2024"):
        if key not in REVIEWED:
            continue
        digest = hashlib.sha256(source.encode("utf-8")).hexdigest()
        if key in found or pins.get(key) != (edition, digest):
            raise SystemExit(f"Local book differs from the reviewed source for {key}")
        found[key] = edition, source
    if missing := REVIEWED - found.keys():
        raise SystemExit(f"Missing reviewed listings: {sorted(missing)}")
    return found


def check(driver, path, key, edition, source):
    path.mkdir()
    src = path / (key + ".rs")
    src.write_bytes(source.encode("utf-8"))

    def run(*args, timeout=30):
        try:
            result = subprocess.run(args, cwd=path, stdin=subprocess.DEVNULL,
                                    capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise SystemExit(f"{key} timed out running {args[0]} after {timeout}s")
        if result.returncode:
            raise SystemExit(f"{key} {args[0]} exited {result.returncode}: {result.stderr[:1500]!r}")
        return result.stdout, result.stderr

    run("rustc", "--edition", edition, "-Awarnings", "-C", "overflow-checks=yes",
        src.name, "-o", "rust")
    run(driver, "--edition", edition, "build", src.name, "-o", "converted")
    rust = run("./rust", timeout=5)
    converted = run("./converted", timeout=5)
    for stream, expected, actual in zip(("stdout", "stderr"), rust, converted):
        if expected != actual:
            raise SystemExit(f"{key} {stream} differs: rustc {expected!r}, Tetanus {actual!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    driver = parser.parse_args().driver.resolve()
    blood = ROOT / ".toolchain/bin/blood"
    if blood.is_file():
        os.environ.setdefault("BLOOD", str(blood))
    sources = reviewed_sources()
    with TemporaryDirectory(prefix="tetanus-language-runtime-") as tmp:
        for key, (edition, source) in sources.items():
            check(driver, Path(tmp) / key, key, edition, source)
            print(key, "match", flush=True)
    print(len(sources), "reviewed Rust Book listings matched")


if __name__ == "__main__":
    main()
