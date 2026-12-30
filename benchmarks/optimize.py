"""Rebuild v0.1 and the current Tetanus. Measure function lookup and shared borrows."""
from datetime import datetime, timezone
from itertools import permutations
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import tempfile
from zipfile import ZipFile

from measure import (HERE, ROOT, DRIVER, LOCAL, BLOOD_FLAGS, RUST_FLAGS, artifact, digest,
                     measure, output, results_directory, tool)

BASELINE = HERE / "results" / "samples.json"
ARCHIVE = HERE / "v0.1-source.zip"
CHAINS = {8: 1000, 32: 100, 64: 30, 128: 5, 256: 1}


def chain_source(n):
    return ("fn main() { f0(); }\n" +
            "".join(f"fn f{i}() {{ f{i+1}(); }}\n" for i in range(n-1)) +
            f'fn f{n-1}() {{ println!("done"); }}\n')


def build(path, output, blood, env):
    subprocess.run([blood, "build", *BLOOD_FLAGS, "-o", output], env=env, cwd=path, check=True)
    return output


def main():
    results = results_directory()
    results.mkdir(exist_ok=True, parents=True)
    rust = tool("RUSTC", "rustc")
    blood = tool("BLOOD", LOCAL if LOCAL.exists() else "blood").resolve()
    old_info = json.loads(BASELINE.read_text())["info"]
    data = {"started": datetime.now(timezone.utc).isoformat(), "blood": output(blood, "--version"),
            "rust": output(rust, "-vV"), "rust_flags": RUST_FLAGS, "blood_flags": BLOOD_FLAGS,
            "baseline_sha256": digest(BASELINE), "archive_sha256": digest(ARCHIVE),
            "frontend_sha256": digest(HERE / "frontend.blood"),
            "new_driver_sha256": digest(DRIVER), "sources": {}, "chains": {}, "borrow": {}}
    with tempfile.TemporaryDirectory(prefix="tetanus-opt-") as tmp:
        base = Path(tmp)
        cache = base / "cache"
        cache.mkdir(mode=0o700)
        env = dict(os.environ, BLOOD=str(blood), BLOOD_CALLS="off", BLOOD_TOOLCHAIN="local",
                   XDG_CACHE_HOME=str(cache))
        env.pop("TETANUS_STORE", None)
        env.pop("TETANUS_CACHE", None)
        old = base / "original"
        (old / "src").mkdir(parents=True)
        with ZipFile(ARCHIVE) as archive:
            (old / "package.blood").write_bytes(archive.read("package.blood"))
            for filename, sha in old_info["source_hashes"].items():
                if Path(filename).name != filename or not filename.endswith(".blood"):
                    raise ValueError("Invalid v0.1 compiler source name")
                dest = old / "src" / filename
                dest.write_bytes(archive.read("src/" + filename))
                if digest(dest) != sha:
                    raise ValueError("v0.1 baseline source does not match the original measurement")
        drivers = {"original": build(old, base / "old-driver", blood, env), "current": DRIVER}
        if output(drivers["original"], "--version") != old_info["tetanus"]:
            raise ValueError("Unexpected baseline compiler version")
        helpers = {}
        for side, root in (("original", old), ("current", ROOT)):
            package = base / ("timing-" + side)
            shutil.copytree(root / "src", package)
            data["sources"][side] = {f.name: digest(f) for f in sorted(package.glob("*.blood"))}
            shutil.copyfile(HERE / "frontend.blood", package / "frontend.blood")
            (package / "package.blood").write_text('Package { name: "timing", entry: "timing.main" }\n')
            helpers[side] = build(package, base / ("frontend-" + side), blood, env)
        for n, reps in CHAINS.items():
            src = base / "chain.rs"
            src.write_text(chain_source(n))
            case = {"bytes": src.stat().st_size, "batch": reps, "sha256": digest(src)}
            data["chains"][n] = case
            commands = {}
            for side, driver in drivers.items():
                dest = base / (side + ".blood")
                subprocess.run([driver, src, "-o", dest], cwd=base, env=env, check=True)
                commands[side] = [helpers[side], src, dest, str(reps)]
                case[side] = {"output_sha256": digest(dest), "ns_per_file": []}
            if case["original"]["output_sha256"] != case["current"]["output_sha256"]:
                raise ValueError(f"Different generated Blood for {n}-function chain")
            for i in range(-2, 10):
                for side in (list(drivers) if i % 2 == 0 else reversed(list(drivers))):
                    ns = int(subprocess.check_output(commands[side], env=env, cwd=base))
                    if i >= 0:
                        case[side]["ns_per_file"].append(ns / reps)
            print(n, "functions, us", *(round(median(case[s]["ns_per_file"]) / 1000, 2)
                                          for s in drivers), flush=True)
        src = HERE / "borrow.rs"
        data["borrow_sha256"] = digest(src)
        bins = {s: base / ("borrow-" + s) for s in [*drivers, "rust"]}
        for side, driver in drivers.items():
            dest = results / ("borrow-" + side + ".blood")
            subprocess.run([driver, src, "-o", dest], cwd=base, env=env, check=True)
            subprocess.run([driver, "build", src, "-o", bins[side]], cwd=base, env=env, check=True)
        subprocess.run([rust, *RUST_FLAGS, src, "-o", bins["rust"]], cwd=base, env=env, check=True)
        for side, binary in bins.items():
            data["borrow"][side] = {"artifact": artifact(binary, base), "runs": []}
            if side in drivers:
                data["borrow"][side]["blood_sha256"] = digest(results / ("borrow-" + side + ".blood"))
        orders = list(permutations(bins))
        for i in range(-2, 24):
            for side in orders[i % len(orders)]:
                row = measure([bins[side]], base, env, b"12500 90536\n")
                if i >= 0:
                    data["borrow"][side]["runs"].append(row)
        data["ended"] = datetime.now(timezone.utc).isoformat()
        (results / "optimization.json").write_text(json.dumps(data, indent=2) + "\n")
        for side, stats in data["borrow"].items():
            print(side, *(round(median(x[field] for x in stats["runs"]), 3)
                          for field in ("wall_ms", "cpu_ms", "rss_bytes")))


if __name__ == "__main__":
    main()
