"""Compare Cargo release builds on the same two-crate workspace and check each output."""
import json
import os
import shutil
from pathlib import Path
from statistics import median
import tempfile

from measure import DRIVER, ROOT, LOCAL, digest, measure, output, results_directory, tool

PROJECT = ROOT / "examples/cargo"
SOURCES = ["Cargo.lock", "Cargo.toml", "scale/Cargo.toml", "scale/src/lib.rs", "src/main.rs", "src/reading.rs"]
STAGES = ("fresh", "same", "edited")
REPEATS = 8


def main():
    results = results_directory()
    samples = results / "samples.json"
    info = json.loads(samples.read_text())["info"]
    if info["tetanus_sha256"] != digest(DRIVER):
        raise SystemExit("Refresh primary measurements with the current build.")
    # Use the same PATH lookup as the Tetanus Cargo driver.
    cargo = Path(shutil.which("cargo") or "cargo").absolute()
    blood = tool("BLOOD", LOCAL if LOCAL.exists() else "blood").resolve()
    data = dict(main_sha256=digest(samples), driver=digest(DRIVER), script=digest(Path(__file__)),
                cargo=output(cargo, "-V"), blood=output(blood, "--version"),
                sources={src: digest(PROJECT / src) for src in SOURCES}, stages={})
    with tempfile.TemporaryDirectory(prefix="tetanus-workspace-") as tmp:
        root = Path(tmp)
        work = root / "workspace"
        for rel in SOURCES:
            (work / rel).parent.mkdir(parents=True, exist_ok=True)
            (work / rel).write_bytes((PROJECT / rel).read_bytes())
        cache = root / "tools"
        cache.mkdir(mode=0o700)
        env = dict(os.environ, BLOOD=str(blood), BLOOD_TOOLCHAIN="local", BLOOD_CALLS="off",
                   XDG_CACHE_HOME=str(cache), CARGO_PROFILE_RELEASE_OVERFLOW_CHECKS="true",
                   CARGO_PROFILE_RELEASE_LTO="off")
        flags = ["build", "--release", "--offline", "--locked", "--features", "fahrenheit"]
        lib = work / "scale/src/lib.rs"
        original = lib.read_text()
        assert original.count("+ 32") == 1
        for stage in STAGES:
            rows = data["stages"][stage] = {"cargo": [], "tetanus": []}
            for i in range(-2, REPEATS):
                # No rebuilds in the unchanged case. Every edit changes the dependency and output.
                offset = 32 if stage != "edited" else 100 + i
                if stage == "edited":
                    lib.write_text(original.replace("+ 32", f"+ {offset}"))
                expected = "".join(f"{n + offset} °F\n" for n in (-72, 0, 45, 180)).encode()
                store = root / (f"fresh-{i}" if stage == "fresh" else stage)
                store.mkdir(exist_ok=True, mode=0o700)
                active = dict(env, CARGO_TARGET_DIR=str(store / "target"),
                              TETANUS_STORE=str(store / "store"), TETANUS_CACHE=str(store / "native"))
                programs = {"cargo": store / "target/release/thermometer", "tetanus": store / "thermometer"}
                commands = {"cargo": [cargo, *flags], "tetanus": [DRIVER, "cargo", *flags, "-o", programs["tetanus"]]}
                for side in (list(rows) if i % 2 == 0 else reversed(list(rows))):
                    row = measure(commands[side], work, active)
                    measure([programs[side]], work, active, expected)
                    row["binary_bytes"] = programs[side].stat().st_size
                    row["offset"] = offset
                    if i >= 0:
                        rows[side].append(row)
            print(stage, *(round(median(r["wall_ms"] for r in group), 2) for group in rows.values()), flush=True)
    (results / "workspace.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
