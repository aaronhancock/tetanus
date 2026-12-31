#!/usr/bin/env python3
"""Measure checked translation, optimized builds and native programs on a POSIX host."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DEFAULT_RESULTS = HERE / "v0.22-results"
DRIVER = ROOT / "tetanus"
LOCAL = ROOT / ".toolchain/bin/blood"
SOURCES = [ROOT / "tests/pass/functions.rs", *sorted((HERE / "programs").glob("*.rs"))]
EXPECTED = {
    "functions": "fib(10) = 55, even = false\n",
    "recursion": "39088169\n",
    "sieve": "1077871\n",
    "collatz": "62134795\n",
    "strings": "14888890 29551\n",
}
RUST_FLAGS = ["--edition=2021", "-C", "opt-level=3", "-C", "lto=off",
              "-C", "overflow-checks=yes", "-C", "debuginfo=0"]
BLOOD_FLAGS = ["--release", "--opt=3", "--lto=off", "--offline", "--db", ".store"]
MAC = platform.system() == "Darwin"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def results_directory():
    parser = argparse.ArgumentParser()
    parser.add_argument("results", type=Path, nargs="?", default=DEFAULT_RESULTS)
    return parser.parse_args().results.resolve()


def output(*command):
    return subprocess.check_output(command, text=True, stderr=subprocess.DEVNULL).strip()


def tool(name, fallback):
    binary = shutil.which(os.environ.get(name, str(fallback)))
    if not binary:
        raise SystemExit(f"Set {name} to the compiler path")
    return Path(binary).absolute()


def measure(command, work, env, expected=None):
    """Time a direct spawn. Keep file setup and output comparison outside the clock."""
    argv = [str(x) for x in command]
    previous = Path.cwd()
    try:
        os.chdir(work)
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            actions = [(os.POSIX_SPAWN_DUP2, out.fileno(), 1),
                       (os.POSIX_SPAWN_DUP2, err.fileno(), 2)]
            start = time.perf_counter_ns()
            pid = os.posix_spawn(argv[0], argv, env, file_actions=actions)
            _, status, usage = os.wait4(pid, 0)
            wall = (time.perf_counter_ns() - start) / 1e6
            out.seek(0)
            err.seek(0)
            actual = out.read()
            errors = err.read()
            if status or (expected is not None and (actual != expected or errors)):
                raise RuntimeError(f"{argv} status={status} stdout={actual!r} stderr={errors!r}")
            cpu = (usage.ru_utime + usage.ru_stime) * 1000
            return dict(wall_ms=wall, cpu_ms=cpu, user_ms=usage.ru_utime * 1000,
                        sys_ms=usage.ru_stime * 1000, cpu_percent=100 * cpu / wall,
                        rss_bytes=usage.ru_maxrss * (1 if MAC else 1024),
                        reclaims=usage.ru_minflt, faults=usage.ru_majflt,
                        voluntary=usage.ru_nvcsw, involuntary=usage.ru_nivcsw,
                        swaps=usage.ru_nswap, in_blocks=usage.ru_inblock, out_blocks=usage.ru_oublock)
    finally:
        os.chdir(previous)


def counters(binary, expected):
    # macOS time -l exposes additional, immediate-process hardware counters.
    result = subprocess.run(["/usr/bin/time", "-l", binary], capture_output=True)
    if result.returncode or result.stdout != expected:
        raise RuntimeError(result.stderr.decode())
    counts = {label: int(n) for n, label in re.findall(
        r"^\s*(\d+)\s+(instructions retired|cycles elapsed|peak memory footprint)\s*$",
        result.stderr.decode(), re.M)}
    return counts


def artifact(path, temp):
    data = {"bytes": path.stat().st_size, "sha256": digest(path)}
    if MAC:
        layout = output("size", "-m", path)
        data["text_bytes"] = int(re.search(r"Section __text: (\d+)", layout)[1])
        data["dynamic_deps"] = [line.strip().split(" (")[0]
                                for line in output("otool", "-L", path).splitlines()[1:]]
    if shutil.which("strip"):
        stripped = temp / "stripped"
        shutil.copy2(path, stripped)
        subprocess.run(["strip", stripped], capture_output=True, check=True)
        data["stripped_bytes"] = stripped.stat().st_size
    return data


def trial(source, rust, blood, temp, env, options):
    key = source.stem
    expected = EXPECTED[key].encode()
    work = temp / key
    work.mkdir()
    generated = work / "main.blood"
    (work / "package.blood").write_text('Package { name: "converted", entry: "converted.main" }\n')
    bins = {side: work / side for side in ("rust", "tetanus")}
    commands = {
        "rust": [rust, *RUST_FLAGS, source, "-o", bins["rust"]],
        "tetanus": [DRIVER, "build", source, "-o", bins["tetanus"]],
        "emit": [DRIVER, source, "-o", generated],
        "blood": [blood, "build", *BLOOD_FLAGS, "-o", work / "blood-only"],
    }
    data = {"source": str(source.relative_to(ROOT)), "stdout": expected.decode(),
            "rust_bytes": source.stat().st_size, "rust_sha256": digest(source),
            "build": {k: [] for k in commands}, "run": {k: [] for k in bins},
            "counters": {k: [] for k in bins}}
    # Also measure fresh tool caches separately. Each trial has its own
    # empty XDG cache and no prior Tetanus store or native output. This
    # does not flush the host page cache or rebuild the compiler install.
    data["cold"] = {side: [] for side in bins}
    for i in range(4):
        for side in (list(bins) if i % 2 == 0 else reversed(list(bins))):
            cache = work / f"empty-{i}-{side}"
            cache.mkdir(mode=0o700)
            bins[side].unlink(missing_ok=True)
            row = measure(commands[side], work, dict(env, XDG_CACHE_HOME=str(cache)))
            measure([bins[side]], work, env, expected)
            data["cold"][side].append(row)
            shutil.rmtree(cache)
    # Warm shared toolchain and object caches. Every subsequent build gets
    # a new local store, fresh output, and no rustc incremental state.
    # Tetanus may start from its installed standard library queries. Direct
    # Blood starts from scratch. seed_control.py isolates the difference.
    measure(commands["emit"], work, env)
    initial = generated.read_bytes()
    for i in range(-options.warmups, options.builds):
        for group in (["rust", "tetanus"], ["emit", "blood"]):
            for side in (group if i % 2 == 0 else reversed(group)):
                if side == "blood" and (work / ".store").exists():
                    shutil.rmtree(work / ".store")
                destination = commands[side][-1]
                if side != "emit" and destination.exists():
                    destination.unlink()
                sample = measure(commands[side], work, env)
                if side == "emit":
                    if generated.read_bytes() != initial:
                        raise AssertionError("unstable translation")
                else:
                    # Validate every build without timing its first launch.
                    measure([destination], work, env, expected)
                if i >= 0:
                    data["build"][side].append(sample)
    print(f"{key}: builds verified", flush=True)
    data.update(blood_bytes=len(initial), blood_sha256=digest(generated))
    (options.results / "generated" / f"{key}.blood").write_bytes(initial)
    for i in range(-options.warmups, options.runs):
        for side in (list(bins) if i % 2 == 0 else reversed(list(bins))):
            sample = measure([bins[side]], work, env, expected)
            if i >= 0:
                data["run"][side].append(sample)
    if MAC and not options.no_counters:
        for i in range(4):
            for side in (list(bins) if i % 2 == 0 else reversed(list(bins))):
                data["counters"][side].append(counters(bins[side], expected))
    data["binaries"] = {side: artifact(path, work) for side, path in bins.items()}
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--builds", type=int, default=8)
    parser.add_argument("--runs", type=int, default=24)
    parser.add_argument("--warmups", type=int, default=2)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--no-counters", action="store_true", help="skip macOS time -l")
    options = parser.parse_args()
    if min(options.builds, options.runs) < 1 or options.warmups < 0:
        parser.error("use positive samples and nonnegative warmups")
    options.results = options.results.resolve()
    (options.results / "generated").mkdir(exist_ok=True, parents=True)
    blood = tool("BLOOD", LOCAL if LOCAL.exists() else "blood").resolve()
    rust = tool("RUSTC", "rustc")
    if "RUSTC" not in os.environ and shutil.which("rustup") and rust.resolve().name == "rustup":
        rust = Path(output("rustup", "which", "rustc"))
    stamp = lambda: datetime.now(timezone.utc).isoformat()
    info = dict(started=stamp(), machine=platform.machine(), os=platform.system(),
                os_version=platform.mac_ver()[0] if MAC else platform.release(),
                python=platform.python_version(), cpu_count=os.cpu_count(),
                rust=output(rust, "-vV"), blood=output(blood, "--version"),
                blood_sha256=digest(blood), seed="required", project_cache=False,
                tetanus=output(DRIVER, "--version"), tetanus_sha256=digest(DRIVER),
                tetanus_bytes=DRIVER.stat().st_size, rust_flags=RUST_FLAGS, blood_flags=BLOOD_FLAGS,
                source_hashes={p.name: digest(p) for p in sorted((ROOT / "src").glob("*.blood"))},
                driver_hash=digest(Path(__file__)), package_sha256=digest(ROOT / "package.blood"),
                warmups=options.warmups,
                builds=options.builds, runs=options.runs, load_start=os.getloadavg())
    if MAC and not options.no_counters:
        for key in ("machdep.cpu.brand_string", "hw.memsize", "hw.pagesize",
                    "hw.perflevel0.physicalcpu", "hw.perflevel1.physicalcpu"):
            try:
                info[key] = output("sysctl", "-n", key)
            except subprocess.CalledProcessError:
                pass
    report = {"info": info, "cases": {}}
    with tempfile.TemporaryDirectory(prefix="tetanus-bench-") as directory:
        temp = Path(directory)
        cache = temp / "cache"
        cache.mkdir(mode=0o700)
        env = dict(os.environ, BLOOD=str(blood), BLOOD_TOOLCHAIN="local", BLOOD_CALLS="off",
                   XDG_CACHE_HOME=str(cache))
        env.pop("TETANUS_STORE", None)
        env.pop("TETANUS_CACHE", None)
        env["TETANUS_SEED"] = "required"
        for source in SOURCES:
            print(f"{source.stem}: starting", flush=True)
            report["cases"][source.stem] = trial(source, rust, blood, temp, env, options)
            info.update(ended=stamp(), load_end=os.getloadavg())
            (options.results / "samples.json").write_text(json.dumps(report, indent=2) + "\n")
            print(f"{source.stem}: run outputs verified", flush=True)


if __name__ == "__main__":
    main()
