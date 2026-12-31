#!/usr/bin/env python3
"""Regenerate the CSV and Markdown tables from measure.py's raw samples."""

import csv
import json
from statistics import median, quantiles
from measure import results_directory

RESULTS = results_directory()
DATA = json.loads((RESULTS / "samples.json").read_text())
CASES = DATA["cases"]
ANALYSIS = {"results": "REPORT.md", "v0.2-results": "PROGRESS.md",
            "v0.3-results": "V03.md", "v0.4-results": "V04.md",
            "v0.5-results": "V05.md", "v0.6-results": "V06.md",
            "v0.7-results": "V07.md", "v0.8-results": "V08.md",
            "v0.9-results": "V09.md", "v0.10-results": "V10.md",
            "v0.11-results": "V11.md", "v0.12-results": "V12.md",
            "v0.13-results": "V13.md",
            "v0.14-results": "V14.md",
            "v0.15-results": "V15.md",
            "v0.16-results": "V16.md", "v0.17-results": "V17.md",
            "v0.18-results": "V18.md", "v0.19-results": "V19.md",
            "v0.20-results": "V20.md",
            "v0.21-results": "V21.md"}.get(RESULTS.name, "V22.md")
SIDES = {"rust": "Rust", "tetanus": "Tetanus", "emit": "Emit", "blood": "Blood only"}
LABELS = {"functions": "Startup", "collatz": "Collatz", "recursion": "Fibonacci",
          "sieve": "Sieve", "strings": "Strings"}


def stats(values):
    lo, _, hi = quantiles(values, n=4, method="inclusive") if len(values) > 1 else values * 3
    return min(values), lo, median(values), hi, max(values)


def med(rows, field):
    return median(row[field] for row in rows)


def number(value):
    return f"{value:.3f}" if isinstance(value, float) else str(value)


def table(columns, rows, nlabels=1):
    return "\n".join(["| " + " | ".join(columns) + " |",
                      "| " + " | ".join(["---"] * nlabels + ["---:"] * (len(columns) - nlabels)) + " |",
                      *["| " + " | ".join(row) + " |" for row in rows]])


def summary_csv():
    with (RESULTS / "summary.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["program", "phase", "side", "metric", "count", "minimum",
                         "q1", "median", "q3", "maximum"])
        for name, case in CASES.items():
            for phase in ("run", "build", "counters", "binaries"):
                for side, samples in case[phase].items():
                    if phase == "binaries":
                        samples = [samples]
                    for field in sorted(set().union(*(row.keys() for row in samples))):
                        values = [r[field] for r in samples if isinstance(r.get(field), (float, int))]
                        if values:
                            writer.writerow([name, phase, side, field, len(values), *map(number, stats(values))])


def timings(phase):
    rows = []
    for name, case in CASES.items():
        for side, samples in case[phase].items():
            low, q1, middle, q3, high = stats([s["wall_ms"] for s in samples])
            rows.append([LABELS[name], SIDES[side], f"{middle:.2f}", f"{q1:.2f}–{q3:.2f}",
                         f"{low:.2f}–{high:.2f}", f"{med(samples, 'cpu_ms'):.2f}",
                         f"{med(samples, 'user_ms'):.2f}", f"{med(samples, 'sys_ms'):.2f}",
                         f"{med(samples, 'cpu_percent'):.1f}%", f"{med(samples, 'rss_bytes') / 2**20:.2f}"])
    return table(["Workload", "Path", "Wall", "Middle 50%", "Range", "CPU", "User", "System",
                  "CPU use", "Peak RSS (MiB)"], rows, 2)


def pairs():
    rows = []
    for name, case in CASES.items():
        a, b = case["run"]["rust"], case["run"]["tetanus"]
        ratios = [y["wall_ms"] / x["wall_ms"] for x, y in zip(a, b)]
        _, q1, middle, q3, _ = stats(ratios)
        wins = sum(r < 1 for r in ratios)
        rows.append([LABELS[name], f"{middle:.3f}×", f"{q1:.3f}–{q3:.3f}×", f"{wins}/{len(ratios)}"])
    return table(["Workload", "Median ratio", "Middle 50%", "Tetanus finished first"], rows)


def sizes():
    rows = []
    for name, c in CASES.items():
        a, b = c["binaries"]["rust"], c["binaries"]["tetanus"]
        row = [LABELS[name], f"{c['rust_bytes']:,}", f"{c['blood_bytes']:,}"]
        for field in ("bytes", "stripped_bytes", "text_bytes"):
            for item in (a, b):
                row.append(f"{item[field]:,}" if field in item else "—")
        row.append(f"{(b['bytes'] / a['bytes'] - 1) * 100:+.1f}%")
        rows.append(row)
    return table(["Workload", ".rs", ".blood", "Rust", "Tetanus", "Rust stripped", "Tetanus stripped",
                  "Rust code", "Tetanus code", "File size change"], rows)


def counters():
    rows = []
    for name, c in CASES.items():
        for side, samples in c["run"].items():
            row = [LABELS[name], SIDES[side]]
            for field, scale in (("instructions retired", 1e6), ("cycles elapsed", 1e6),
                                 ("peak memory footprint", 2**20)):
                values = [s[field] for s in c["counters"][side] if field in s]
                row.append(f"{median(values) / scale:.2f}" if values else "—")
            for key in ("reclaims", "faults", "voluntary", "involuntary", "swaps"):
                row.append(f"{med(samples, key):g}")
            rows.append(row)
    return table(["Program", "Path", "M instructions", "M cycles", "Footprint (MiB)",
                  "Reclaims", "Page faults", "Voluntary switches", "Involuntary switches", "Swaps"], rows, 2)


def main():
    summary_csv()
    info = DATA["info"]
    parts = [
        "# Tetanus benchmark tables",
        f"Started {info['started'][:19]} UTC · {info['machine']} · {info['os']} {info['os_version']}",
        f"Each program has {info['runs']} measured launches per compiler and {info['builds']} samples per "
        f"build path. The first {info['warmups']} rounds of each phase were discarded. Times are in "
        "milliseconds. Each column reports its own median, so the user and system values may not add "
        "up to the displayed CPU time. CPU use is relative to one core.",
        "## Running the native executables", timings("run"),
        "## Paired elapsed times",
        "The ratio divides Tetanus time by Rust time within each adjacent pair. Values below 1 favor "
        "Tetanus. The middle 50% describes the observed spread of paired ratios.", pairs(),
        "## Building from source",
        "Rust and Tetanus start from the same Rust file and produce native executables. Emit starts from "
        "Rust and writes checked Blood source. Blood only builds an existing translation. Each path was "
        "timed separately. Tetanus builds skip the separate emit-and-check command.", timings("build"),
        "## File sizes in bytes",
        "File size change compares the original executables. Stripped sizes come from copies processed "
        "with the system strip tool. Code is the Mach-O __text section when available.", sizes(),
        "## Native process counters",
        "On macOS the first three columns after Path come from four additional time -l launches per side. "
        "An em dash marks an unavailable counter. The other columns use the main run samples.", counters(),
        "[Source measurements](samples.json) · [Metric summary](summary.csv) · "
        + f"[Analysis](../{ANALYSIS})",
    ]
    (RESULTS / "tables.md").write_text("\n\n".join(parts) + "\n")


if __name__ == "__main__":
    main()
