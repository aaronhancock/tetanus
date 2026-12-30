"""Run the reviewed POSIX Rust By Example system programs in disposable directories."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import time

from book import ROOT, programs


# Reviewed against the frozen book-v0.1 hashes. The file operations below
# use only relative paths. The only child programs are rustc --version, wc
# (standard input only), and sleep 5. No example requires network access.
REVIEWED = {165, *range(231, 245), 246, 247}
ARGUMENTS = {
    246: [(), ("two words", "123", "café")],
    247: [(), ("42",), ("41",), ("increase", "8"), ("decrease", "-3"),
          ("bad", "12"), ("increase", "bad"), ("a", "b", "c")],
}
FIXTURES = {
    236: {"hello.txt": "Hello, 世界!\n".encode()},
    240: {"hosts.txt": b"127.0.0.1 localhost\r\n\n::1 localhost\nlast line"},
}


def sources():
    with (ROOT / "tests/book-v0.1.csv").open() as file:
        pinned = {row["id"]: (row["edition"], row["source_sha256"]) for row in csv.DictReader(file)}
    found = {}
    for key, _, edition, source in programs():
        number = int(key[4:])
        if number not in REVIEWED:
            continue
        if pinned.get(key) != (edition, hashlib.sha256(source.encode()).hexdigest()):
            raise SystemExit(f"{key} source changed, refusing to run it")
        found[number] = (edition, source)
    if missing := REVIEWED - found.keys():
        raise SystemExit(f"Missing reviewed examples {sorted(missing)}")
    return found


def output(number, data):
    lines = data.splitlines(keepends=True)
    if number == 232:
        return Counter(lines)
    if number == 233:
        # Main announces each segment before its worker starts. Only worker
        # completion order and interleaving with announcements are variable.
        workers = Counter()
        ordered = []
        for line in lines:
            if line.startswith(b"processed segment "):
                workers[line] += 1
            else:
                ordered.append(line)
        if len(workers) != 8 or not lines[-1].startswith(b"Final sum result: "):
            raise AssertionError(f"incomplete map-reduce output {data!r}")
        return ordered, workers
    if number == 234:
        # Sender completion and channel receive order may differ independently.
        if not lines or not re.fullmatch(rb"\[Ok\([0-2]\), Ok\([0-2]\), Ok\([0-2]\)\]\n", lines[-1]):
            raise AssertionError(f"invalid channel result {data!r}")
        return Counter(lines[:-1]), Counter(re.findall(rb"Ok\((\d+)\)", lines[-1]))
    if number == 244:
        start = lines.index(b"\x60ls a\x60\n") + 1
        end = lines.index(b"\x60rm a/c/e.txt\x60\n")
        return lines[:start], Counter(lines[start:end]), lines[end:]
    return data


def filesystem(number, directory, source):
    expected = dict(FIXTURES.get(number, {}))
    if number == 237:
        expected["lorem_ipsum.txt"] = source.split('"', 2)[1].encode()
    if number == 244:
        expected.update({"a": None, "a/b.txt": b"hello", "a/c": None, "a/c/b.txt": "../b.txt"})

    actual = {}
    for path in directory.rglob("*"):
        relative = str(path.relative_to(directory))
        if path.is_symlink():
            actual[relative] = os.readlink(path)
        elif path.is_dir():
            actual[relative] = None
        elif path.is_file():
            actual[relative] = path.read_bytes()
        else:
            raise AssertionError(f"unexpected special file {path}")
    if actual != expected:
        raise AssertionError(f"{number} unexpected filesystem {actual!r}, expected {expected!r}")


def compare(driver, directory, child_path, number, edition, source):
    key = f"rbe_{number:03}"
    path = directory / key
    path.mkdir()
    src = path / (key + ".rs")
    src.write_text(source)
    builds = [
        ["rustc", "--edition", edition, "-Awarnings", "-C", "overflow-checks=yes", src.name],
        [driver, "--edition", edition, "build", src.name],
    ]
    for tool, command in zip(("rust", "converted"), builds):
        (path / tool).mkdir()
        proc = subprocess.run([*command, "-o", f"{tool}/sample"], cwd=path,
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=90)
        if proc.returncode:
            raise AssertionError(f"{key} {tool} build failed\n{proc.stderr.decode(errors='replace')}")

    for index, args in enumerate(ARGUMENTS.get(number, [()])):
        observed = []
        for tool in ("rust", "converted"):
            work = path / tool / str(index)
            work.mkdir()
            for name, data in FIXTURES.get(number, {}).items():
                (work / name).write_bytes(data)
            # Identical argv[0] with separate binaries, working directories,
            # and inputs. No shell, inherited secrets, or caller's PATH.
            env = {"PATH": str(child_path), "HOME": str(work), "TMPDIR": str(work), "LC_ALL": "C"}
            start = time.monotonic()
            proc = subprocess.run(["../sample", *args], env=env, cwd=work, capture_output=True,
                                  stdin=subprocess.DEVNULL, timeout=15)
            elapsed = time.monotonic() - start
            if proc.returncode:
                raise AssertionError(f"{key} {tool} exited {proc.returncode}: {proc.stderr!r}")
            if number == 243 and elapsed < 4.9:
                raise AssertionError(f"{key} {tool} returned before its child completed")
            filesystem(number, work, source)
            observed.append((output(number, proc.stdout), proc.stderr))
        if observed[0] != observed[1]:
            raise AssertionError(f"{key} args={args!r} mismatched: {observed!r}")
    return f"{key} match"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    if os.name != "posix":
        raise SystemExit("The reviewed child commands and filesystem checks require POSIX")
    reviewed = sources()
    sysroot = Path(subprocess.check_output(["rustc", "--print", "sysroot"], text=True).strip())
    with TemporaryDirectory(prefix="tetanus-book-system-") as tmp:
        directory = Path(tmp)
        child_path = directory / "bin"
        child_path.mkdir()
        for executable in (sysroot / "bin/rustc", Path("/usr/bin/wc"), Path("/bin/sleep")):
            (child_path / executable.name).symlink_to(executable.resolve(strict=True))
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            jobs = [pool.submit(compare, args.driver.resolve(), directory, child_path, n, *details)
                    for n, details in reviewed.items()]
            for job in jobs:
                print(job.result(), flush=True)


if __name__ == "__main__":
    main()
