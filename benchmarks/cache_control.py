"""Compare warm native cache builds in fresh, alternately ordered Tetanus processes."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
from statistics import median
import tempfile

from measure import DRIVER, EXPECTED, HERE, LOCAL, digest, measure, output, tool

BASELINE = HERE / "v0.4-results" / "samples.json"
PROGRAMS = ("collatz", "strings")
METRICS = ("wall_ms", "cpu_ms", "rss_bytes")


def cache_entry(cache, version):
    """Check that no warm build replaced or rewrote either half of the entry."""
    markers = list(cache.rglob("*.digest"))
    if len(markers) != 1:
        raise RuntimeError("Expected one native cache entry per driver and program")
    marker = markers[0]
    native = marker.with_suffix("")
    memos = list(cache.rglob("*.version"))
    if len(memos) != int(bool(version)) or (version and memos[0].read_text().strip() != version):
        raise RuntimeError("Unexpected Blood version cache state. Use the local Blood executable.")
    return tuple((p.name, p.stat().st_ino, p.stat().st_mtime_ns, digest(p)) for p in (native, marker, *memos))


def compare(program, case):
    rows = case["pairs"]
    stats = case["medians"] = {}
    for metric in METRICS:
        before = [pair["before"][metric] for pair in rows]
        after = [pair["after"][metric] for pair in rows]
        stats[metric] = dict(before=median(before), after=median(after),
                             paired_delta=median(b - a for a, b in zip(before, after)))
    print(program, *(f"{key} {v['before']:.3f} -> {v['after']:.3f}" for key, v in stats.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path, help="Unchanged v0.4.0 benchmark executable")
    parser.add_argument("output", type=Path, help="Output JSON file")
    parser.add_argument("--pairs", type=int, default=24, help="Timed pairs per program")
    parser.add_argument("--warmups", type=int, default=2, help="Warm pairs after cache priming")
    args = parser.parse_args()
    if args.pairs <= 0 or args.pairs % 2 or args.warmups < 0:
        parser.error("use a positive even pair count and nonnegative warmups")
    previous = json.loads(BASELINE.read_text())
    drivers = {"before": args.previous.resolve(), "after": DRIVER}
    hashes = {side: digest(path) for side, path in drivers.items()}
    if hashes["before"] != previous["info"]["tetanus_sha256"]:
        raise SystemExit("Expected the exact compiler recorded in the v0.4 benchmark.")
    if hashes["before"] == hashes["after"]:
        raise SystemExit("Build a distinct current compiler first.")
    versions = {side: output(path, "--version") for side, path in drivers.items()}
    if versions != {"before": "tetanus 0.4.0", "after": "tetanus 0.5.0"}:
        raise SystemExit("Expected Tetanus 0.4.0 and 0.5.0.")
    blood = tool("BLOOD", LOCAL if LOCAL.exists() else "blood").resolve()
    inputs = {name: HERE / "programs" / f"{name}.rs" for name in PROGRAMS}
    tracked = dict(drivers, **inputs, blood=blood, script=Path(__file__),
                   measure=HERE / "measure.py", baseline=BASELINE)
    identities = {key: digest(p) for key, p in tracked.items()}
    data = dict(started=datetime.now(timezone.utc).isoformat(), os=platform.system(),
                machine=platform.machine(), python=platform.python_version(), sha256=identities,
                versions=versions, blood=output(blood, "--version"), pairs=args.pairs,
                warmups=args.warmups, priming_builds=1, cases={})
    with tempfile.TemporaryDirectory(prefix="tetanus-cache-") as tmp:
        base = Path(tmp)
        states = {}
        for name, source in inputs.items():
            old = previous["cases"][name]
            expected = EXPECTED[name].encode()
            if identities[name] != old["rust_sha256"] or old["stdout"].encode() != expected:
                raise SystemExit(f"{name} no longer matches its v0.4 source and expected output")
            case = data["cases"][name] = dict(blood_sha256=old["blood_sha256"],
                                                stdout_sha256=hashlib.sha256(expected).hexdigest(),
                                                native_sha256={}, pairs=[])
            work = base / name
            work.mkdir()
            for side, driver in drivers.items():
                state = work / side
                state.mkdir(mode=0o700)
                binary = state / "bin"
                cache = state / "native"
                env = dict(os.environ, BLOOD=str(blood), BLOOD_TOOLCHAIN="local", BLOOD_CALLS="off",
                           XDG_CACHE_HOME=str(state / "tools"), TETANUS_CACHE=str(cache))
                env.pop("TETANUS_STORE", None)
                generated = state / "main.blood"
                measure([driver, source, "-o", generated], work, env)
                if digest(generated) != case["blood_sha256"]:
                    raise SystemExit(f"Translation changed for {side} {name}")
                cmd = [driver, "build", source, "-o", binary]
                measure(cmd, work, env)
                version = data["blood"] if side == "after" else ""
                entry = cache_entry(cache, version)
                if digest(binary) != entry[0][-1]:
                    raise RuntimeError("Native cache and initial output differ")
                measure([binary], work, env, expected)
                case["native_sha256"][side] = digest(binary)
                states[name, side] = work, env, cmd, binary, cache, version, entry
            if case["native_sha256"]["before"] != case["native_sha256"]["after"]:
                raise RuntimeError(f"Native output changed for {name}")

        # Adjacent before/after pairs, alternating which compiler goes first.
        # Rotate the leading program independently every second round.
        for i in range(-args.warmups, args.pairs):
            for name in (PROGRAMS if i // 2 % 2 == 0 else reversed(PROGRAMS)):
                case = data["cases"][name]
                order = list(drivers)
                if (i + PROGRAMS.index(name)) % 2:
                    order.reverse()
                row = dict(first=order[0])
                for side in order:
                    work, env, cmd, binary, *_ = states[name, side]
                    binary.unlink()
                    row[side] = measure(cmd, work, env)
                # Validation and program execution stay outside each build pair.
                for side in order:
                    work, env, _, binary, cache, version, entry = states[name, side]
                    if cache_entry(cache, version) != entry or digest(binary) != case["native_sha256"][side]:
                        raise RuntimeError(f"Expected unchanged native cache and output for {side} {name}")
                    measure([binary], work, env, EXPECTED[name].encode())
                if i >= 0:
                    case["pairs"].append(row)

    if any(digest(p) != identities[key] for key, p in tracked.items()):
        raise RuntimeError("A compiler or input changed during sampling")
    data["ended"] = datetime.now(timezone.utc).isoformat()
    for name, case in data["cases"].items():
        compare(name, case)
    args.output.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
