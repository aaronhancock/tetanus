"""Execute only the reviewed, hash-pinned Rust By Example programs with both toolchains."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
from pathlib import Path
import subprocess
import tempfile

from book import ROOT, programs


REVIEWED = {
    1, 2, 4, 5, 6, 14, 15, 17, 18, 20, 26, 29, 33, 34, 35, 36, 42, 44, 45, 46, 47, 48, 50, 51,
    52, 53, 54, 56, 57, 58, 60, 63, 65, 66, 67, 68, 69, 73, 74, 75, 76, 77, 78, 79, 86, 88, 89,
    92, 107, 108, 110, 112, 115, 116, 118, 122, 123, 127, 128, 136, 138, 139, 143, 145, 149, 150,
    156, 159, 172, 175, 183, 184, 187, 188, 189, 190, 191, 192, 193, 195, 196, 197, 198, 200, 201,
    204, 205, 211, 212, 213, 214, 215, 216, 217, 220, 221, 284,
    7, 8, 12, 37, 38, 39, 40, 41, 43, 61, 62, 71, 72, 151, 152, 153, 154, 176, 177, 178, 180, 181,
    19, 22, 23, 199, 202, 219, 280,
    10, 24, 49, 59, 80, 81, 82, 83, 84, 90, 91, 94, 95, 96, 98, 99, 106, 117, 119, 124, 126, 129,
    130, 132, 133, 135, 137, 140, 144, 160, 161, 162, 163, 164, 166, 169, 170, 171, 173, 174,
    206, 207, 209, 210, 222, 230, 248, 260, 261,
}


def check(job):
    key, chapter, edition, source, path = job
    path.mkdir()
    src = path / (key + ".rs")
    src.write_text(source)
    def run(*args, timeout=30):
        return subprocess.run(args, cwd=path, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL)
    rust = run("rustc", "--edition", edition, "-Awarnings", "-C", "overflow-checks=yes", "-O",
               src.name, "-o", "rust")
    blood = run(ROOT / "tetanus", "--edition", edition, "build", src.name, "-o", "converted")
    if rust.returncode or blood.returncode:
        print(key, rust.stderr[:200], blood.stderr[:500], flush=True)
        return [key, chapter, "build failed", "", "", ""]
    a, b = run("./rust", timeout=5), run("./converted", timeout=5)
    same = a.returncode == b.returncode == 0 and a.stdout == b.stdout and a.stderr == b.stderr
    if not same:
        print(key, a.returncode, b.returncode, a.stdout[:350], b.stdout[:350], a.stderr[:100],
              b.stderr[:100], flush=True)
    return [key, chapter, "match" if same else "mismatch", len(a.stdout),
            hashlib.sha256(a.stdout).hexdigest(), hashlib.sha256(b.stdout).hexdigest()]


def main():
    with (ROOT / "tests/book-v0.1.csv").open() as file:
        expected = {row["id"]: (row["edition"], row["source_sha256"]) for row in csv.DictReader(file)}
    with tempfile.TemporaryDirectory(prefix="tetanus-reviewed-") as tmp:
        jobs = []
        for key, chapter, edition, src in programs():
            if int(key[4:]) not in REVIEWED:
                continue
            if (edition, hashlib.sha256(src.encode()).hexdigest()) != expected[key]:
                raise SystemExit(f"Local book differs from reviewed source for {key}")
            jobs.append((key, chapter, edition, src, Path(tmp) / key))
        if len(jobs) != len(REVIEWED):
            raise SystemExit("Some reviewed programs are missing in the installed book")
        with ThreadPoolExecutor(max_workers=2) as pool:
            rows = list(pool.map(check, jobs))
    with (ROOT / "tests/book-runtime.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "chapter", "status", "rust_stdout_bytes", "rust_sha256", "tetanus_sha256"])
        writer.writerows(rows)
    counts = Counter(row[2] for row in rows)
    print(len(rows), dict(counts))
    return int(counts["match"] != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
