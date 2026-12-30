"""Compare this build with the pinned source corpus and write a reviewable gap list."""
from collections import Counter
import csv
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

import book_unordered
import book_system

from book import ROOT
from book_runtime import REVIEWED

HERE = Path(__file__).parent


# Each example is assigned to one primary area for tracking. Chapters can
# exercise several features, so these totals are not independent bug counts.
AREAS = [
    ("Generics, traits and ownership", [119, 124, 126, 129, 130, 132, 133, 135, 137, 140, 144, 160,
                                        161, 162, 163, 164, 166, 169, 170, 171, 173, 174]),
    ("Files, processes, arguments and concurrency", [165, *range(231, 245), 246, 247]),
    ("Errors, strings and collections", [206, 207, 209, 210, 222, 227, 228, 229, 230]),
    ("Patterns, control flow and type inference", [10, 24, 49, 59, 90, 91, 94]),
    ("Closures and function parameters", list(range(80, 85))),
    ("Module visibility, imports and local items", [95, 96, 98, 99, 117]),
    ("Foreign calls, unsafe code and assembly", [248, 260, 261, 271]),
]


def read(name):
    with (HERE / name).open() as file:
        return {r["id"]: r for r in csv.DictReader(file)}


def main():
    baseline = read("book-v0.1.csv")
    old = read("book-v0.2.csv")
    current = read("book.csv")
    ran = read("book-runtime.csv")
    if any(key not in baseline or baseline[key]["source_sha256"] != row["source_sha256"]
           or row["edition"] != baseline[key]["edition"] for key, row in current.items()):
        raise SystemExit("Reference examples changed since the initial release")
    if (old.keys() != current.keys() or any(old[k]["source_sha256"] != current[k]["source_sha256"]
                                             for k in old)):
        raise SystemExit("Corpus changed. Compare only identical sources.")
    if set(ran) != {f"rbe_{n:03d}" for n in REVIEWED}:
        raise SystemExit("Runtime evidence is incomplete.")
    results = {}
    for module in (book_unordered, book_system):
        log = subprocess.check_output([sys.executable, module.__file__], text=True)
        print(log, end="")
        for line in log.splitlines():
            key, result = line.split(" ", 1)
            if key in results or key in ran or result not in {"match", "expected panic"}:
                raise SystemExit(f"Unexpected runtime result {line}")
            results[key] = result
    if results.keys() != book_unordered.REVIEWED | {f"rbe_{n:03d}" for n in book_system.REVIEWED}:
        raise SystemExit("Incomplete special-case coverage")
    if {k for k, v in results.items() if v == "expected panic"} != book_unordered.PANICS.keys():
        raise SystemExit("Panic outcomes differ")
    with (HERE / "book-scenarios.csv").open("w", newline="") as f:
        rows = csv.writer(f)
        rows.writerow(["id", "check", "status"])
        for key, status in sorted(results.items()):
            rows.writerow([key, "system" if int(key[4:]) in book_system.REVIEWED else "collections/panic", status])
    counts = Counter(r["status"] for r in current.values())
    valid = counts["pass"] + counts["gap"]
    accepted = counts["pass"]
    prior = sum(r["status"] == "pass" for r in old.values())
    regressions = [k for k in old if old[k]["status"] == "pass" and current[k]["status"] != "pass"]
    new = [k for k in old if old[k]["status"] == "gap" and current[k]["status"] == "pass"]
    matched = sum(row["status"] == "match" for row in ran.values())
    nonempty = sum(row["status"] == "match" and int(row["rust_stdout_bytes"]) > 0 for row in ran.values())
    compiler = ROOT / "tetanus"
    rust = subprocess.check_output(["rustc", "-V"], text=True).strip()
    version = subprocess.check_output([compiler, "--version"], text=True).strip()
    lines = [
        "# Tetanus compatibility report", "",
        f"Measured with {version} and {rust}. The reference is the English Rust By Example book installed "
        "with this local Rust toolchain. This probe measures standalone examples. It cannot establish "
        "language-wide compatibility.", "",
        "| Check | Result |", "| --- | ---: |",
        f"| Rust code blocks containing a main function | {len(current)} |",
        f"| Accepted by rustc during metadata generation | {valid} |",
        f"| Tetanus 0.1 passed Blood validation | {sum(r['status']=='pass' for r in baseline.values())}/{valid} |",
        f"| Tetanus 0.2 passed Blood validation | {prior}/{valid} ({prior / valid:.1%}) |",
        f"| Current Tetanus passed Blood validation | {accepted}/{valid} ({accepted / valid:.1%}) |",
        f"| Newly accepted / previously accepted now rejected | {len(new)} / {len(regressions)} |",
        f"| Valid examples still rejected by Tetanus | {counts['gap']} |",
        f"| Both rejected / only rustc rejected | {counts['both reject']} / {counts['mismatch']} |",
        f"| Reviewed optimized executables matching stdout, stderr and zero status | {matched}/{len(ran)} |",
        f"| Matching programs with nonempty stdout in that group | {nonempty} |",
        f"| Additional system and collection comparisons | {len(results)-len(book_unordered.PANICS)} |",
        f"| Expected panics with matching status | {len(book_unordered.PANICS)} |",
        f"| Distinct programs exercised at runtime | {len(ran)+len(results)}/{valid} |", "",
        "The [compile probe](book.py) compares standalone snippets as printed, including illustrative "
        "compile errors. It uses Rust 2021 except for snippets marked 2015. It does not fetch dependencies, "
        "recover omitted project files, or execute any extracted code. Two rejections can have different causes.", "",
        "The [runtime probe](book_runtime.py) only builds and runs an allowlist of reviewed examples whose "
        "source digests agree with the [original manifest](book-v0.1.csv). It compares optimized builds with "
        "Rust overflow checks enabled. Empty output can mean an assertion-only program or a declaration-only "
        "example. The runtime sample is selected for deterministic comparisons and cannot estimate the success "
        "rate for an arbitrary Rust program.", "",
        "The [additional comparisons](book-scenarios.csv) cover [system programs](book_system.py) in "
        "isolated directories and [hash collections and panics](book_unordered.py). They check observable "
        "results including filesystem changes, preserve duplicate records when normalizing unordered output "
        "and require exit 101 for expected panics. Panic diagnostics are runtime-specific. These comparison "
        "rules are different from byte-for-byte output matching.", "",
        "The 16 compile-only examples 262–277 have x86-64 assembly gated off on this ARM64 host. "
        "Passing validation provides no evidence of assembly support. Other successes include declarations "
        "or inactive test blocks with empty main functions, including examples 106, 238 and 239.", "",
        f"Compiler SHA-256 `{sha256(compiler.read_bytes()).hexdigest()}`", "",
        "[Every compile result](book.csv) · [Runtime results and stdout digests](book-runtime.csv)", "",
        "## Valid Rust rejected at translation or validation", "",
        "Grouped here by book order. The diagnostic is the first observed failure in each source. "
        "A program may need multiple features before it runs.", "",
        "| ID | Chapter | First diagnostic |", "| --- | --- |"
    ]
    split = lines.index("## Valid Rust rejected at translation or validation")
    overview = ["## Changes from version 0.2", "",
                "Each example previously rejected is counted once under its primary feature area. "
                "A program can exercise multiple features.", "",
                "| Area | Newly accepted | Still blocked |", "| --- | ---: | ---: |"]
    improved = {int(key[4:]) for key in new}
    remaining = {int(key[4:]) for key, row in current.items() if row["status"] == "gap"}
    for area, ids in AREAS:
        overview.append(f"| {area} | {len(improved.intersection(ids))} | {len(remaining.intersection(ids))} |")
    overview.extend(["", "## Scope", "",
                     "Cargo is evaluated separately by [offline workspace tests](cargo.py). The book does "
                     "not measure compatibility with the full standard library, third-party crates, the Rust "
                     "borrow checker, procedural macros, async execution or other CPU targets.", ""])
    if not remaining:
        lines = lines[:split]
    lines[split:split] = overview
    for key, row in current.items():
        if row["status"] != "gap":
            continue
        reason = row["diagnostic"].split("error: ")[-1].replace("|", "&#124;")
        lines.append(f"| {key[4:]} | {row['chapter']} | {reason} |")
    (HERE / "COVERAGE.md").write_text("\n".join(lines).rstrip() + "\n")
    print(f"{accepted}/{valid} validated, {len(new)} newly accepted, {matched}/{len(ran)} runtime matches")
    if regressions or counts["gap"] or counts["mismatch"] or matched != len(ran):
        raise SystemExit("Differential check failed")


if __name__ == "__main__":
    main()
