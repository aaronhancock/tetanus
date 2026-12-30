"""Evaluate the published checked-release thresholds using unrounded medians."""

import argparse
import json
import math
from pathlib import Path
from statistics import geometric_mean, median, quantiles

from seed_control import baseline_store
from measure import DEFAULT_RESULTS, EXPECTED, HERE, RUST_FLAGS, BLOOD_FLAGS


def middle(rows, metric="wall_ms"):
    numbers = [row[metric] for row in rows]
    if not numbers or any(not math.isfinite(v) or v <= 0 for v in numbers):
        raise ValueError(f"Missing or invalid {metric}")
    return median(numbers)


def spread(rows):
    low, _, high = quantiles([row["wall_ms"] for row in rows], method="inclusive")
    return f"{middle(rows):.2f} ({low:.2f}–{high:.2f})"


def ratios(case, control):
    build, run, sizes = case["build"], case["run"], case["binaries"]

    def relative(rows, metric="wall_ms"):
        return middle(rows["tetanus"], metric) / middle(rows["rust"], metric)

    def previous(metric="wall_ms"):
        return middle(control["required"], metric) / middle(control["previous"], metric)

    return [previous(), relative(build), previous("rss_bytes"), relative(run),
            relative(run, "cpu_ms"), relative(run, "rss_bytes"),
            sizes["tetanus"]["bytes"] / sizes["rust"]["bytes"]]


# (column heading, geometric mean ceiling, worst individual ceiling)
TARGETS = [
    ("Fresh / 0.6", 0.90, None),
    ("Fresh / Rust", 2.50, 3.00),
    ("Build RSS / 0.6", None, 1.10),
    ("Run / Rust", 1.00, 1.10),
    ("Run CPU / Rust", 1.00, None),
    ("Run RSS / Rust", None, 1.10),
    ("Binary / Rust", None, 1.00),
]


def evaluate(rows):
    failures, summary = [], []
    for i, (label, mean_limit, max_limit) in enumerate(TARGETS):
        values = [v[i] for v in rows.values()]
        if any(not math.isfinite(v) or v <= 0 for v in values):
            raise ValueError(f"Invalid ratio for {label}")
        mean = geometric_mean(values)
        summary.append(mean)
        if mean_limit is not None and mean > mean_limit:
            failures.append(f"{label} mean {mean:.4f}× exceeds {mean_limit:.2f}×")
        if max_limit is not None:
            for name, row in rows.items():
                if row[i] > max_limit:
                    failures.append(f"{label} for {name} is {row[i]:.4f}× and exceeds {max_limit:.2f}×")
    return summary, failures


def report(path):
    data = json.loads((path / "samples.json").read_text())
    seed = json.loads((path / "seed-control.json").read_text())
    base = json.loads((HERE / "v0.6-results/seed-control.json").read_text())
    info = data["info"]
    if (set(EXPECTED) != set(data["cases"]) or set(EXPECTED) != set(seed["cases"])
            or info["rust_flags"] != RUST_FLAGS or info["blood_flags"] != BLOOD_FLAGS
            or "rustc 1.94.1 " not in info["rust"] or "host: aarch64-apple-darwin" not in info["rust"]
            or info["seed"] != "required" or info["project_cache"] is not False
            or seed["tetanus_sha256"] != info["tetanus_sha256"]
            or seed.get("previous_sha256") != base["tetanus_sha256"]
            or not baseline_store(seed, base)
            or seed.get("previous_seed_mode") != "required"
            or seed["blood_sha256"] != info["blood_sha256"] or seed["blood_sha256"] != base["blood_sha256"]):
        raise ValueError("Use the pinned host, workloads, compiler settings and measured 0.6 baseline")
    rows, scatter = {}, []
    for name, case in data["cases"].items():
        control = seed["cases"][name]
        if (case["rust_sha256"] != control["source_sha256"] or case["stdout"] != EXPECTED[name]
                or control["source_sha256"] != base["cases"][name]["source_sha256"]
                or control["stdout"] != EXPECTED[name] or len(control["previous"]) != 12
                or len(control["required"]) != 12
                or any(len(case[group][side]) != count for group, count in (("cold", 4), ("build", 8), ("run", 24))
                       for side in ("rust", "tetanus"))):
            raise ValueError(f"Unmatched input or incomplete sample for {name}")
        rows[name] = ratios(case, control)
        scatter.append([name, *(spread(case[group][side]) for group in ("cold", "build", "run")
                                for side in ("rust", "tetanus"))])
    summary, failures = evaluate(rows)

    def table(headers, items):
        return "\n".join("| " + " | ".join(line) + " |" for line in (
            [headers, ["---"] + ["---:"] * (len(headers) - 1)] + items))

    def row(label, values):
        return [label, *("—" if x is None else f"{x:.4f}×" for x in values)]

    table_rows = [row(k, v) for k, v in rows.items()] + [
        row("Geometric mean", summary), row("Mean limit", [x[1] for x in TARGETS]),
        row("Per-case limit", [x[2] for x in TARGETS])]
    status = "\n".join("- " + s for s in failures) if failures else "All performance thresholds passed."
    text = f"""# Performance targets

{status}

Ratios use Tetanus as the numerator. Smaller values are better. A dash means there is no threshold for that statistic. Use the unrounded measurements for pass or fail.

{table(["Workload", *(s[0] for s in TARGETS)], table_rows)}

{"The original 0.6 driver re-prepared its installation store. All query records matched the archived store. The installation identity, preparation process ID and scratch paths differ. " if "reprepared_from" in seed else ""}The 0.6 comparisons use twelve rounds of the [interleaved control](seed-control.json), with each release using its own verified installation store. The Rust comparisons use the [main experiment](samples.json). Each fresh project starts without any project data. Both experiments run and check each binary. Peak RSS is the median of the observed per-invocation peaks.

## Variation

Times are median milliseconds with inclusive 25th–75th percentiles in parentheses. Each cold build has an empty XDG cache (four samples per side). Fresh builds share a warmed toolchain cache (eight). Native runs include launch time (24). The OS page cache is uncontrolled. See [cache measurements](store.json) for repeated builds in the same project.

{table(["Workload", "Cold Rust", "Cold Tetanus", "Fresh Rust", "Fresh Tetanus", "Run Rust", "Run Tetanus"], scatter)}

These five workloads measure performance only. See [compatibility criteria](../../docs/COMPATIBILITY.md) for the correctness requirements.
"""
    return text, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", nargs="?", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args()
    text, failures = report(args.results)
    if args.write:
        (args.results / "targets.md").write_text(text)
    print(text)
    if failures and args.require_complete:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
