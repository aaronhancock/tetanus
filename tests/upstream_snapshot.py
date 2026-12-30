"""Refresh tests/upstream-results.json from a complete, path-free upstream report."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path

from upstream import ALL_HASH, FRAME_HASH, REV, RUNTIME, SAMPLE_HASH, reviewed_entries

SNAPSHOT = Path(__file__).with_name("upstream-results.json")
FRAME = ("rustc", "revision", "target", "frame_sha256", "sample_sha256", "ui_rs_files",
         "outside_topics", "topic_files", "omitted", "selected")
SUMMARY = ("tetanus", "driver_sha256", "blood", "compile", "runtime")
COLUMNS = ["name", "edition", "label", "baseline_compile", "baseline_runtime",
           "candidate_compile", "candidate_runtime"]


def read_report(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = sorted(data["rows"], key=lambda r: r["name"])
    digest = sha256()
    for row in rows:
        digest.update(row["name"].encode() + b"\0" + bytes.fromhex(row["sha256"]))
    runtime = {r["name"]: r["runtime"] for r in rows if r["runtime"] != "not_selected"}
    if (data["revision"] != REV or data["frame_sha256"] != FRAME_HASH
            or data["sample_sha256"] != SAMPLE_HASH or digest.hexdigest() != SAMPLE_HASH
            or data["errors"] or data["selected"] != len(rows) or runtime.keys() != RUNTIME
            or any("error" in r or r["reference_differs_from_label"] for r in rows)
            or data["compile"] != Counter(r["compile"] for r in rows)
            or data["runtime"] != Counter(runtime.values())):
        raise SystemExit("Expected a complete report with the pinned tests and reference outcomes")
    frame = {k: data[k] for k in FRAME}
    summary = {k: data[k] for k in SUMMARY}
    cases = [[r["name"], r["edition"], r["label"], r["compile"], r["runtime"]] for r in rows]
    return frame, summary, cases


def standalone(path):
    """Report the entire filtered corpus and verify overlap with the fixed sample."""
    data = json.loads(path.read_text(encoding="utf-8"))
    saved = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    rows = sorted(data["rows"], key=lambda r: r["name"])
    checksum = sha256()
    for row in rows:
        checksum.update(row["name"].encode() + b"\0" + bytes.fromhex(row["sha256"]))
    by_name = {r["name"]: r for r in rows}
    reviewed = reviewed_entries()
    runtime = {r["name"]: r["runtime"] for r in rows if r["runtime"] != "not_selected"}
    eligible = sum(r["run_pass"] and r["compile"] in ("both_accept", "false_reject") for r in rows)
    counts = Counter(r["compile"] for r in rows)
    if (data["revision"] != REV or data["frame_sha256"] != FRAME_HASH or data["sample_sha256"] != ALL_HASH
            or checksum.hexdigest() != ALL_HASH or len(by_name) != 2298 or data["selected"] != 2298
            or data["target"] != saved["corpus"]["target"] or counts != data["compile"]
            or data["driver_sha256"] != saved["candidate"]["driver_sha256"]
            or data["errors"] or "tool_error" in counts or any("error" in r for r in rows)
            or set(runtime) != reviewed.keys() or data["runtime"] != Counter(runtime.values())
            or data["run_pass_valid"] != eligible or eligible != 572
            or any(row["sha256"] != by_name[name]["sha256"] or not by_name[name]["run_pass"]
                   for name, row in reviewed.items())):
        raise SystemExit("Expected a complete standalone report with the pinned inputs and no tool errors")
    for name, edition, label, _, _, compile_result, runtime in saved["cases"]:
        r = by_name[name]
        if ((r["edition"], r["label"], r["compile"]) != (edition, label, compile_result)
                or (name in RUNTIME and r["runtime"] != runtime)):
            raise SystemExit(f"Results disagree for {name}")
    differences = 0
    details = SNAPSHOT.with_name("upstream-standalone.csv")
    with details.open("w", newline="", encoding="utf-8") as output:
        csvout = csv.writer(output, lineterminator="\n")
        csvout.writerow(("name", "edition", "label", "rustc", "compile", "runtime"))
        for r in rows:
            accepted = r["compile"] in ("both_accept", "false_reject")
            differences += accepted != (r["label"] == "positive")
            csvout.writerow((r["name"], r["edition"], r["label"], "accept" if accepted else "reject",
                             r["compile"], r["runtime"]))

    def summary(label, totals):
        valid = totals["both_accept"] + totals["false_reject"]
        invalid = totals["both_reject"] + totals["false_accept"]
        return (f'| {label} | {totals["both_accept"]}/{valid} | {totals["both_reject"]}/{invalid} | '
                f'{totals["false_reject"]} | {totals["false_accept"]} |')

    empty = sum(row["entry"] == "empty" for row in reviewed.values())
    body_hits = sum(by_name[n]["runtime"] == "match" for n in reviewed if reviewed[n]["entry"] == "body")
    empty_hits = sum(by_name[n]["runtime"] == "match" for n in reviewed if reviewed[n]["entry"] == "empty")
    unchecked = sum(r["run_pass"] and r["compile"] == "both_accept" and r["name"] not in reviewed for r in rows)
    blocked = sum(r["run_pass"] and r["compile"] == "false_reject" for r in rows)
    lines = ["# Standalone Rust UI cases", "",
             f'{data["tetanus"]} and rustc {data["rustc"]} on `{data["target"]}`. '
             "This expands the [292-case sample](UPSTREAM.md) to every eligible standalone case in the same "
             "15 topics. The original sample is a subset. All 292 compile outcomes and 16 shared runtime outcomes agree across the two runs.", "",
             "The measured rustc outcome determines the valid and invalid denominators. "
             f"{differences} outcomes differ from the source labels under the standalone settings. "
             "The original compiletest flags, source annotations and rustc metadata checks serve different purposes. "
             "A matching rejection can have a different diagnostic.", "",
             "| Topic | Valid accepted | Invalid rejected | False rejections | False acceptances |",
             "| --- | ---: | ---: | ---: | ---: |"]
    for topic in sorted({name.split("/")[0] for name in by_name}):
        lines.append(summary(topic, Counter(r["compile"] for r in rows if r["name"].startswith(topic + "/"))))
    lines.extend([summary("**All topics**", counts), "",
                  "## Native execution", "",
                  f"The 987 valid cases include {eligible} run-pass programs. "
                  f"The [reviewed execution list](upstream-runtime.csv) covers {len(reviewed)} of them. "
                  "Both compilers build separate executables. Each match requires the same exit code, stdout and stderr.", "",
                  f"- Nonempty entry points matched in {body_hits}/{len(reviewed)-empty} cases.",
                  f"- Empty entry points matched in {empty_hits}/{empty} cases. These check build, link and startup only.",
                  f"- {blocked} run-pass cases failed translation and {unchecked} accepted cases still need execution review.", "",
                  "See the [case list](upstream-standalone.csv) for all measured outcomes.", "",
                  f'Compiler SHA-256 `{data["driver_sha256"]}`', "", f"Input digest `{ALL_HASH}`", ""])
    SNAPSHOT.with_name("STANDALONE.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--baseline", type=Path, help="initialize from an earlier raw report")
    parser.add_argument("--all-standalone", action="store_true", help="write the expanded CSV and Markdown report")
    args = parser.parse_args()
    if args.all_standalone:
        return standalone(args.candidate)
    frame, current, rows = read_report(args.candidate)
    if args.baseline:
        earlier, baseline, old = read_report(args.baseline)
    else:
        saved = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        earlier, baseline = saved["corpus"], saved["baseline"]
        old = [r[:5] for r in saved["cases"]]
    if earlier != frame or [r[:3] for r in old] != [r[:3] for r in rows]:
        raise SystemExit("Baseline and candidate must share the same corpus, editions, labels and host")
    report = dict(corpus=frame, baseline=baseline, candidate=current, columns=COLUMNS)
    # Keep one line per case to make regressions easy to review in a diff.
    header = json.dumps(report, indent=2).removesuffix("\n}")
    cases = [json.dumps(a + b[3:]) for a, b in zip(old, rows)]
    text = header + ',\n  "cases": [\n    ' + ",\n    ".join(cases) + "\n  ]\n}\n"
    SNAPSHOT.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
