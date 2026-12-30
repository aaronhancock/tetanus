"""Sensitivity to Rust -O and an isolated front-end throughput measurement."""
from datetime import datetime, timezone
from itertools import permutations
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import tempfile

from measure import (HERE, ROOT, LOCAL, DRIVER, EXPECTED, SOURCES, BLOOD_FLAGS,
                     digest, measure, output, results_directory, tool)


def main():
    results = results_directory()
    main_data = json.loads((results / "samples.json").read_text())
    if main_data["info"]["tetanus_sha256"] != digest(DRIVER):
        raise SystemExit("Compiler has changed. Refresh the main measurements.")
    blood = tool("BLOOD", LOCAL if LOCAL.exists() else "blood").resolve()
    rust = tool("RUSTC", "rustc")
    if "RUSTC" not in os.environ and shutil.which("rustup") and rust.resolve().name == "rustup":
        rust = Path(output("rustup", "which", "rustc"))
    data = {"started": datetime.now(timezone.utc).isoformat(), "main_sha256": digest(results / "samples.json"),
            "rust": output(rust, "-vV"), "blood": output(blood, "--version"),
            "flags": ["--edition=2021", "-O"], "checked_extra": ["-C", "overflow-checks=yes"],
            "frontend_sha256": digest(HERE / "frontend.blood"), "batch": 2000, "cases": {}}
    with tempfile.TemporaryDirectory(prefix="tetanus-extra-") as tmp:
        base = Path(tmp)
        cache = base / "cache"
        cache.mkdir(mode=0o700)
        env = dict(os.environ, BLOOD=str(blood), BLOOD_CALLS="off", BLOOD_TOOLCHAIN="local",
                   XDG_CACHE_HOME=str(cache))
        env.pop("TETANUS_STORE", None)
        env.pop("TETANUS_CACHE", None)
        # Only install the sources in a private package for this timing entry.
        package = base / "frontend"
        shutil.copytree(ROOT / "src", package)
        shutil.copyfile(HERE / "frontend.blood", package / "frontend.blood")
        (package / "package.blood").write_text('Package { name: "timing", entry: "timing.main" }\n')
        helper = base / "front"
        subprocess.run([blood, "build", *BLOOD_FLAGS, "-o", helper], env=env, cwd=package, check=True)
        for source in SOURCES:
            key = source.stem
            expected = EXPECTED[key].encode()
            generated = results / "generated" / (key + ".blood")
            baseline = main_data["cases"][key]
            if digest(source) != baseline["rust_sha256"] or digest(generated) != baseline["blood_sha256"]:
                raise SystemExit("Source mismatch")
            binaries = {k: base / k for k in ("rust", "checked", "tetanus")}
            subprocess.run([rust, *data["flags"], source, "-o", binaries["rust"]], check=True, env=env)
            subprocess.run([rust, *data["flags"], *data["checked_extra"], source,
                            "-o", binaries["checked"]], check=True, env=env)
            subprocess.run([DRIVER, "build", source, "-o", binaries["tetanus"]], check=True, env=env)
            samples = {k: [] for k in binaries}
            samples["frontend_ns_per_file"] = []
            orders = list(permutations(binaries))
            for i in range(-2, 18):
                for side in orders[i % len(orders)]:
                    row = measure([binaries[side]], base, env, expected)
                    if i >= 0:
                        samples[side].append(row)
            for i in range(-2, 8):
                elapsed = int(output(helper, source, generated, str(data["batch"])))
                if i >= 0:
                    samples["frontend_ns_per_file"].append(elapsed / data["batch"])
            data["cases"][key] = samples
            print(key, *(round(median(row["wall_ms"] for row in samples[k]), 3) for k in binaries),
                  round(median(samples["frontend_ns_per_file"]) / 1000, 2), flush=True)
        data["ended"] = datetime.now(timezone.utc).isoformat()
        (results / "supplement.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
