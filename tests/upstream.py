"""Measure independent compile agreement and selected behavior on pinned Rust UI cases."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REV = "e408947bfd200af42db322daf0fadfe7e26d3bd1"
FRAME_HASH = "4cdc781086c3672e78da4ba6a5fa3aedc2c1e0418f7219f5160584d73884e792"
SAMPLE_HASH = "09f883b4dd7e19635a6816e30a7be0f0ba2ec5dbc89fa66177980327f87a4278"
ALL_HASH = "d83905c611c95014b1f6911e8b523b881299ddb6a4dbc983ee8a9a18c9b2bf6e"
TOPICS = """
array-slice-vec async-await borrowck closures for-loop-while generics impl-trait
lifetimes match moves numbers-arithmetic pattern regions traits unsafe
""".split()
# Only these manually reviewed, deterministic run-pass inputs may be executed.
# Both the topic frame and the selected files are checked before any compilation.
RUNTIME = frozenset("""
array-slice-vec/nested-vec-2.rs
array-slice-vec/show-boxed-slice.rs
borrowck/two-phase-baseline.rs
borrowck/borrowck-mut-vec-as-imm-slice.rs
closures/nested-closure-call.rs
closures/old-closure-arg.rs
for-loop-while/while.rs
generics/generic-fn-infer.rs
generics/generic-exterior-unique.rs
moves/move-arg-2.rs
numbers-arithmetic/float-literal-inference.rs
numbers-arithmetic/u8-incr-decr.rs
numbers-arithmetic/div-mod.rs
pattern/issue-11577.rs
traits/default_method_simple.rs
traits/default-method/macro.rs
""".split())


REVIEW_HASH = "94024d931d59d3c77f041a3228c2bd096414be731c08873a735f7f3f916f8f4f"


def reviewed_entries():
    # Keep a reviewed list independent of compiler results. A new pass
    # cannot authorize execution or silently change the denominator.
    table = Path(__file__).with_name("upstream-runtime.csv").read_bytes()
    if sha256(table).hexdigest() != REVIEW_HASH:
        raise SystemExit("The reviewed execution list changed")
    entries = list(csv.DictReader(table.decode().splitlines()))
    reviewed = {r["name"]: r for r in entries}
    if (len(reviewed) != len(entries) or not RUNTIME.issubset(reviewed)
            or any(r["entry"] not in {"empty", "body"} for r in entries)):
        raise SystemExit("Invalid upstream execution list")
    return reviewed


def run_pass(source):
    return bool(re.search(rb"//\s*@\s*run-pass\b", source))


def execution_set(chosen, expanded):
    if not expanded:
        return RUNTIME
    reviewed = reviewed_entries()
    for name, row in reviewed.items():
        if (name not in chosen or not run_pass(chosen[name])
                or sha256(chosen[name]).hexdigest() != row["sha256"]):
            raise SystemExit(f"Unverified run-pass input {name}")
    return frozenset(reviewed)


def digest(sources):
    checksum = sha256()
    for name, source in sorted(sources.items()):
        checksum.update(name.encode() + b"\0" + sha256(source).digest())
    return checksum.hexdigest()


def read_frame(archive):
    """Read regular files in memory. Archive paths are never extracted to disk."""
    sources = {}
    prefix = f"rust-{REV}/tests/ui/"
    total = 0
    with tarfile.open(archive, "r|gz") as tar:
        for entry in tar:
            if not entry.isfile() or not entry.name.startswith(prefix) or not entry.name.endswith(".rs"):
                continue
            total += 1
            name = entry.name[len(prefix):]
            if name.split("/")[0] not in TOPICS:
                continue
            if entry.size > 2**20 or name in sources or len(sources) >= 3990:
                raise SystemExit("Unexpected Rust source archive member")
            sources[name] = tar.extractfile(entry).read()
    if total != 19763 or len(sources) != 3990 or digest(sources) != FRAME_HASH:
        raise SystemExit(f"Expected the unmodified Rust source archive at {REV}")
    return total, sources


def category(name, source):
    if "auxiliary" in name.split("/") or not re.search(r"\bfn\s+main\s*\(", source):
        return "no_standalone_main"
    if re.search(r"#!?\s*\[\s*(feature|crate_type|no_std|no_main|rustc_|lang|link|path|proc_macro|"
                 r"export_name|no_mangle|asm|test|cfg)", source):
        return "special_attribute"
    directives = re.findall(r"//\s*@([^\n]*)", source)
    if any(not re.fullmatch(r"\s*(check-pass|build-pass|run-pass|check-fail|build-fail|"
                            r"edition:\s*(?:2015|2018|2021|2024))\s*", d) for d in directives):
        return "other_directive"
    if re.search(r"\b(?:[\w_]*(?:env|include|include_bytes|include_str|asm)|compile_error|cfg)\s*!|"
                 r"\b(?:extern\b|mod\s+\w+\s*;|[\w_]*_asm!|core_intrinsics|rustc_)", source):
        return "external_or_special_syntax"
    if len(source) > 4096:
        return "long_source"
    if any("pass" in d for d in directives):
        return "positive"
    if re.search(r"//\s*~[^\n]*\bERROR\b", source):
        return "negative"
    return "unlabelled"


def select(sources, all_standalone=False):
    classes = {name: category(name, text.decode()) for name, text in sources.items()}
    omitted = Counter(classes.values())
    chosen = {}
    for topic in TOPICS:
        for label in ("positive", "negative"):
            pool = [n for n, c in classes.items() if c == label and n.startswith(topic + "/")]
            for name in sorted(pool, key=lambda n: sha256(n.encode()).digest())[:10]:
                chosen[name] = sources[name]
                omitted[label] -= 1
    for label in ("positive", "negative"):
        omitted[label + "_outside_sample"] = omitted.pop(label)
    if (not RUNTIME.issubset(chosen) or len(chosen) != 292 or digest(chosen) != SAMPLE_HASH
            or any(b"run-pass" not in chosen[n] for n in RUNTIME)):
        raise SystemExit("Pinned sample changed. Review the corpus before running any tests.")
    if all_standalone:
        chosen = {n: sources[n] for n in sorted(classes) if classes[n] in ("positive", "negative")}
        if len(chosen) != 2298 or digest(chosen) != ALL_HASH:
            raise SystemExit("Standalone corpus changed")
        del omitted["positive_outside_sample"], omitted["negative_outside_sample"]
    return chosen, classes, omitted


def check(name, label, source, work, driver, env, execute=RUNTIME):
    edition = re.search(rb"//\s*@\s*edition:\s*(\d+)", source)
    edition = edition.group(1).decode() if edition else "2021"
    row = dict(name=name, label=label, edition=edition, sha256=sha256(source).hexdigest(),
               run_pass=run_pass(source), compile="tool_error", runtime="blocked" if name in execute else "not_selected")
    work.mkdir()
    (work / "case.rs").write_bytes(source)

    def run(*args, timeout=30):
        return subprocess.run(args, cwd=work, capture_output=True, env=env,
                              stdin=subprocess.DEVNULL, timeout=timeout)

    try:
        rust = ["rustc", "--edition", edition, "case.rs"]
        reference = run(*rust, "--emit=metadata", "--error-format=json")
        candidate = run(driver, f"--edition={edition}", "check", "case.rs")
        # Compiler crashes, missing tools and malformed diagnostics are not rejections.
        for compiler, result in (("rust", reference), ("tetanus", candidate)):
            if result.returncode not in (0, 1) or re.search(
                    rb"internal compiler error|panicked at|stack overflow", result.stderr, re.I):
                row["error"] = compiler + "_failure"
                return row
        if reference.returncode:
            errors = [json.loads(line) for line in reference.stderr.splitlines()]
            if not any(e.get("level") == "error" for e in errors):
                row["error"] = "rust_diagnostic"
                return row
        if candidate.returncode and not re.search(
                rb"(?m)^case\.rs:\d+:\d+: error: |^\[(?:check|access|contract)\] rejected |^\[load\] rejected unbound_name: ", candidate.stderr):
            row["error"] = "tetanus_diagnostic"
            return row
        row["compile"] = (("both_accept", "false_reject"), ("false_accept", "both_reject"))[
            reference.returncode][candidate.returncode]
        row["reference_differs_from_label"] = (reference.returncode == 0) != (label == "positive")
        if name not in execute or row["compile"] != "both_accept":
            return row
        if run(*rust, "-C", "overflow-checks=yes", "-O", "-o", "rust").returncode:
            row["error"] = "reference_build"
            return row
        if run(driver, f"--edition={edition}", "build", "case.rs", "-o", "translated").returncode:
            row["runtime"] = "build_failed"
            return row
        expected = run("./rust", timeout=5)
        actual = run("./translated", timeout=5)
        if expected.returncode:
            row["error"] = "reference_execution"
            return row
        same = (expected.returncode, expected.stdout, expected.stderr) == (
            actual.returncode, actual.stdout, actual.stderr)
        row["runtime"] = "match" if same else "mismatch"
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as error:
        row["error"] = type(error).__name__
    return row


def regressions(previous, rows):
    """Compare by case, so extra passes cannot hide the loss of earlier ones."""
    indexed = {row["name"]: row for row in previous}
    current = {row["name"]: row for row in rows}
    if len(indexed) != len(previous) or len(current) != len(rows) or indexed.keys() != current.keys():
        raise ValueError("The reference and current case lists must match exactly")
    failures = []
    for name, old in indexed.items():
        new = current[name]
        if old["edition"] != new["edition"] or old["label"] != new["label"]:
            raise ValueError(f"Reference metadata changed for {name}")
        accepted = new["compile"] in ("both_accept", "false_reject")
        if old["rustc"] != ("accept" if accepted else "reject"):
            raise ValueError(f"Reference compiler outcome changed for {name}")
        if old["compile"] in ("both_accept", "both_reject") and new["compile"] != old["compile"]:
            failures.append(f'{name} changed from {old["compile"]} to {new["compile"]}')
        if old["runtime"] == "match" and new["runtime"] != "match":
            failures.append(f'{name} lost its runtime match')
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ROOT / ".toolchain/upstream07/rust.tar.gz")
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--output", type=Path, help="write a JSON report outside the source tree")
    parser.add_argument("--all-standalone", action="store_true",
                        help="check all 2,298 eligible inputs from the 15 topics, with the expanded runtime list")
    parser.add_argument("--require-complete", action="store_true",
                        help="also fail on compiler disagreement or an unmatched runtime case")
    parser.add_argument("--no-regressions", action="store_true",
                        help="require every previous standalone compile agreement and runtime match")
    args = parser.parse_args()
    if args.no_regressions and not args.all_standalone:
        parser.error("--no-regressions requires --all-standalone")
    if args.jobs < 1 or args.jobs > 16:
        parser.error("choose between 1 and 16 workers")
    if not args.archive.is_file():
        parser.error("supply the pinned archive with --archive (see tests/UPSTREAM.md)")
    total, frame = read_frame(args.archive)
    chosen, classes, omitted = select(frame, args.all_standalone)
    execute = execution_set(chosen, args.all_standalone)
    env = dict(os.environ, BLOOD_TOOLCHAIN="local", BLOOD_CALLS="off")
    for key in ("RUSTC_BOOTSTRAP", "RUSTFLAGS", "TETANUS_STORE", "TETANUS_CACHE"):
        env.pop(key, None)
    local_blood = ROOT / ".toolchain/bin/blood"
    env.setdefault("BLOOD", str(local_blood) if local_blood.is_file() else "blood")
    driver = args.driver.resolve()

    def version(*cmd):
        return subprocess.check_output(cmd, env=env, text=True).strip()

    rust = version("rustc", "-vV")
    info = dict(line.split(": ", 1) for line in rust.splitlines() if ": " in line)
    if info.get("commit-hash") != REV or info.get("release") != "1.94.1":
        raise SystemExit("Pin rustc 1.94.1 at the same revision as the Rust tests")
    compiler = sha256(driver.read_bytes()).hexdigest()
    report = dict(rustc=info["release"], revision=REV, target=info["host"], blood=version(env["BLOOD"], "--version"),
                  tetanus=version(driver, "--version"), driver_sha256=compiler, ui_rs_files=total,
                  outside_topics=total - len(frame), topic_files=len(frame), omitted=omitted, selected=len(chosen),
                  frame_sha256=FRAME_HASH, sample_sha256=digest(chosen))
    print(f'{report["tetanus"]}, rustc {info["release"]}, {info["host"]}, {len(chosen)} cases', flush=True)
    with tempfile.TemporaryDirectory(prefix="tetanus-upstream-") as temp:
        work = Path(temp)
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            jobs = [pool.submit(check, name, classes[name], source, work / str(i), driver, env, execute)
                    for i, (name, source) in enumerate(chosen.items())]
            rows = [job.result() for job in jobs]
    if sha256(driver.read_bytes()).hexdigest() != compiler:
        raise SystemExit("Tetanus changed during measurement")
    counts = Counter(row["compile"] for row in rows)
    runtime = Counter(row["runtime"] for row in rows if row["name"] in execute)
    errors = Counter(row["error"] for row in rows if "error" in row)
    eligible = sum(r["run_pass"] and r["compile"] in ("both_accept", "false_reject") for r in rows)
    report.update(compile=counts, runtime=runtime, run_pass_valid=eligible, errors=errors, rows=rows)
    if args.output:
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2)
            output.write("\n")
    if args.all_standalone:
        different = sum(bool(r.get("reference_differs_from_label")) for r in rows)
        print(f"{different} reference outcomes differed from source labels")
    print("Compile", dict(counts))
    print("Runtime", dict(runtime), f"of {eligible} valid run-pass cases")
    if errors:
        raise SystemExit(f"Measurement errors {dict(errors)}")
    if args.no_regressions:
        with Path(__file__).with_name("upstream-standalone.csv").open(encoding="utf-8", newline="") as source:
            previous = list(csv.DictReader(source))
        failures = regressions(previous, rows)
        if failures:
            raise SystemExit("Upstream regressions\n" + "\n".join(failures))
        print("No previous compile agreements or runtime matches lost")
    if counts["false_accept"] or counts["false_reject"] or runtime["match"] != eligible:
        message = "Incomplete agreement with upstream Rust"
        if args.require_complete:
            raise SystemExit(message)
        print(message)


if __name__ == "__main__":
    main()
