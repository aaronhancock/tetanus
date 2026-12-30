"""Compare the reviewed hash collection examples and expected panic paths."""

import argparse
from collections import Counter
import csv
import hashlib
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from book import ROOT, programs


# None marks unwrap() failures. Their wording is runtime-specific. The
# duplicate insertion in the unmodified HashSet example fails before display.
PANICS = {
    "rbe_182": b"AAAaaaaa!!!!",
    "rbe_185": None,
    "rbe_194": None,
    "rbe_203": None,
    "rbe_223": None,
    "rbe_224": b"NegativeSquareRoot",
    "rbe_225": b"square root of negative number",
    "rbe_226": b"division by zero",
    "rbe_229": b"Value 4 is already in set B!",
}
REVIEWED = {"rbe_227", "rbe_228", *PANICS}


def reviewed_sources():
    with (ROOT / "tests/book-v0.1.csv").open() as f:
        expected = {r["id"]: (r["edition"], r["source_sha256"]) for r in csv.DictReader(f)}
    found = {}
    for key, _, edition, source in programs():
        if key not in REVIEWED:
            continue
        if expected.get(key) != (edition, hashlib.sha256(source.encode()).hexdigest()):
            raise SystemExit(f"Local book differs from reviewed source for {key}")
        found[key] = (edition, source)
    if missing := REVIEWED - found.keys():
        raise SystemExit(f"Missing reviewed programs: {sorted(missing)}")
    return found


def output(key, data):
    if key != "rbe_227":
        return data
    # The two initial lookups each print two lines. Only the subsequent
    # traversal varies in order. Preserve repeated records and line endings.
    lines = data.splitlines(keepends=True)
    if len(lines) != 7:
        raise ValueError(f"Unexpected contact list: {data!r}")
    return lines[:4], Counter(lines[4:])


def check(driver, key, path, edition, source):
    path.mkdir()
    src = path / (key + ".rs")
    src.write_text(source)

    def run(*args, build=False):
        return subprocess.run(args, cwd=path, capture_output=True, stdin=subprocess.DEVNULL,
                              check=build, timeout=30 if build else 5)

    run("rustc", "--edition", edition, "-Awarnings", "-C", "overflow-checks=yes",
        src.name, "-o", "rust", build=True)
    run(driver, "--edition", edition, "build", src.name, "-o", "converted", build=True)
    a, b = run("./rust"), run("./converted")
    want = 101 if key in PANICS else 0
    if a.returncode != want or b.returncode != want:
        raise AssertionError(f"{key} expected exit {want}, got {a.returncode} and {b.returncode}")
    if output(key, a.stdout) != output(key, b.stdout):
        raise AssertionError(f"{key} output differs: {a.stdout!r} vs {b.stdout!r}")
    if key in PANICS:
        if b"panicked at" not in a.stderr or b"assertion_failed" not in b.stderr:
            raise AssertionError(f"{key} failed without the expected panic")
        message = PANICS[key]
        if message and (message not in a.stderr or message not in b.stderr):
            raise AssertionError(f"{key} expected panic message {message!r}")
    elif a.stderr != b.stderr:
        raise AssertionError(f"{key} stderr differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    driver = parser.parse_args().driver.resolve()
    with TemporaryDirectory(prefix="tetanus-book-unordered-") as tmp:
        for key, (edition, source) in reviewed_sources().items():
            check(driver, key, Path(tmp) / key, edition, source)
            print(key, "expected panic" if key in PANICS else "match")


if __name__ == "__main__":
    main()
