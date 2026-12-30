"""Compile standalone listings from The Rust Programming Language without running them."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
from pathlib import Path
import subprocess
import tempfile

from book import ROOT, programs, check


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    parser.add_argument("--output", type=Path, default=ROOT / "tests/language.csv")
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    with (ROOT / "tests/language-v0.4.csv").open() as f:
        old = {r["id"]: r for r in csv.DictReader(f)}
    sources = list(programs("book", "trpl", "2024"))
    if len(sources) != len(old) or any(k not in old or old[k]["source_sha256"] != hashlib.sha256(s.encode()).hexdigest()
                                       or old[k]["edition"] != e for k, _, e, s in sources):
        raise SystemExit("Use the rust-docs component for rustc 1.94.1 to match the recorded listings.")
    with tempfile.TemporaryDirectory(prefix="tetanus-language-") as tmp:
        jobs = [(*row, args.driver.resolve(), Path(tmp) / row[0]) for row in sources]
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            rows = list(pool.map(check, jobs))
        strict_rejected = 0
        for row, job in zip(rows, jobs):
            if row[4] == "mismatch":
                src = job[-1] / (row[0] + ".rs")
                result = subprocess.run([args.driver.resolve(), "--edition", row[2], "--strict", "check", src],
                                        cwd=job[-1], capture_output=True, timeout=30)
                if result.returncode != 1 or b"error" not in result.stderr:
                    raise SystemExit(f"Strict validation failed to catch {row[0]}")
                strict_rejected += 1
        print(strict_rejected, "default false acceptances rejected in --strict mode (listing edition)")
    with args.output.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["id", "chapter", "edition", "source_sha256", "status", "diagnostic"])
        writer.writerows(rows)
    print(subprocess.check_output(["rustc", "-V"], text=True).strip())
    print(len(rows), dict(Counter(r[4] for r in rows)))
    regressed = [r[0] for r in rows if old[r[0]]["status"] == "pass" and r[4] != "pass"]
    changed = [r[0] for r in rows if old[r[0]]["status"] == "gap" and r[4] == "pass"]
    print(len(changed), "newly accepted,", len(regressed), "formerly passing listings rejected")
    gaps = [r[0] for r in rows if r[4] in ("gap", "mismatch")]
    if gaps:
        raise SystemExit(f"Compiler disagreement for {gaps}")
    if regressed:
        raise SystemExit(f"Investigate {regressed}")


if __name__ == "__main__":
    main()
