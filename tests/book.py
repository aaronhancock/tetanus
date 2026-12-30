"""Check local Rust By Example programs. No program from the book is executed."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
from html import unescape
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def programs(title="rust-by-example", prefix="rbe", default_edition="2021"):
    sysroot = Path(subprocess.check_output(["rustc", "--print", "sysroot"], text=True).strip())
    book = (sysroot / "share/doc/rust/html" / title / "print.html").read_text()
    pattern = r'<h1 id="([^"]+)"|<pre[^>]*><code class="(language-rust[^"]*)">(.*?)</code></pre>'
    chapter = "intro"
    index = 0
    for part, flags, source in re.findall(pattern, book, re.S):
        if part:
            chapter = part
            continue
        index += 1
        source = unescape(re.sub(r"</?span[^>]*>", "", source))
        if not re.search(r"\bfn\s+main\s*\(", source):
            continue
        marker = re.search(r"edition(2015|2018|2021|2024)", flags)
        edition = marker[1] if marker else default_edition
        yield f"{prefix}_{index:03}", chapter, edition, source


def check(job):
    key, chapter, edition, source, binary, path = job
    path.mkdir()
    src = path / (key + ".rs")
    src.write_text(source)
    rust = subprocess.run(["rustc", "-Awarnings", "--edition", edition, "--emit=metadata", src.name],
                          cwd=path, capture_output=True, timeout=30)
    if rust.returncode not in (0, 1):
        raise RuntimeError(rust.stderr.decode())
    result = subprocess.run([binary, "--edition", edition, "check", src.name], cwd=path, capture_output=True, timeout=30)
    msg = result.stderr.decode(errors="replace").splitlines()
    if result.returncode not in (0, 1) or any("blood trap:" in line for line in msg):
        raise RuntimeError(f"{key} crashed: {msg}")
    accepted = rust.returncode == 0
    converted = result.returncode == 0
    status = ("pass" if converted else "gap") if accepted else ("mismatch" if converted else "both reject")
    reason = ""
    if not converted:
        reason = next((line for line in msg if "rejected " in line and "tetanus:" not in line),
                      msg[0] if msg else "no diagnostic")
        if "cannot find Blood" in reason:
            raise RuntimeError(reason)
    return [key, chapter, edition, hashlib.sha256(source.encode()).hexdigest(), status, reason]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    parser.add_argument("--output", type=Path, default=ROOT / "tests/book.csv")
    parser.add_argument("--jobs", type=int, default=2)
    opts = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tetanus-book-") as tmp:
        jobs = [(*row, opts.driver.resolve(), Path(tmp) / row[0]) for row in programs()]
        if not jobs:
            raise SystemExit("No examples found. Check the rust-docs installation.")
        with ThreadPoolExecutor(max_workers=opts.jobs) as pool:
            results = list(pool.map(check, jobs))
    with opts.output.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "chapter", "edition", "source_sha256", "status", "diagnostic"])
        writer.writerows(results)
    print(subprocess.check_output(["rustc", "-V"], text=True).strip())
    print(len(results), dict(Counter(r[4] for r in results)))


if __name__ == "__main__":
    main()
