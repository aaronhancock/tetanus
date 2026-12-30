"""Hold all generated code fixed except for cloning the shared call argument."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from statistics import median
import tempfile

from measure import LOCAL, digest, measure, output, results_directory, tool
from optimize import build


def control_programs(directory, optimization):
    for side in ("original", "current"):
        path = directory / ("borrow-" + side + ".blood")
        if digest(path) != optimization["borrow"][side]["blood_sha256"]:
            raise SystemExit(f"Changed {side} borrow translation. Rerun optimize.py.")
    original = (directory / "borrow-current.blood").read_text()
    call = "rs_has_end(v0_text)"
    if original.count(call) != 1:
        raise SystemExit("Expected one borrowed call in the generated benchmark")
    forced = original.replace(call, "rs_has_end((v0_text).clone())")
    if (directory / "borrow-original.blood").read_text().count("rs_has_end((v0_text).clone())") != 1:
        raise SystemExit("Expected the original Tetanus clone at this site")
    return original, forced


def main():
    directory = results_directory()
    blood = tool("BLOOD", LOCAL if LOCAL.exists() else "blood").resolve()
    optimization = directory / "optimization.json"
    original, forced = control_programs(directory, json.loads(optimization.read_text()))
    data = {"started": datetime.now(timezone.utc).isoformat(), "blood": output(blood, "--version"),
            "optimization_sha256": digest(optimization), "forced_sha256": hashlib.sha256(forced.encode()).hexdigest(),
            "source": digest(directory / "borrow-current.blood"), "runs": {}}
    with tempfile.TemporaryDirectory(prefix="tetanus-control-") as tmp:
        path = Path(tmp)
        cache = path / "cache"
        cache.mkdir(mode=0o700)
        env = dict(os.environ, BLOOD=str(blood), BLOOD_CALLS="off", BLOOD_TOOLCHAIN="local",
                   XDG_CACHE_HOME=str(cache))
        env.pop("TETANUS_STORE", None)
        env.pop("TETANUS_CACHE", None)
        binaries = {}
        for name, program in (("borrow", original), ("clone", forced)):
            root = path / name
            root.mkdir()
            (root / "package.blood").write_text('Package { name: "converted", entry: "converted.main" }\n')
            (root / "main.blood").write_text(program)
            binaries[name] = build(root, path / ("bin-" + name), blood, env)
            data["runs"][name] = []
        for i in range(-2, 24):
            for side in (list(binaries) if i % 2 == 0 else reversed(list(binaries))):
                sample = measure([binaries[side]], path, env, b"12500 90536\n")
                if i >= 0:
                    data["runs"][side].append(sample)
        data["ended"] = datetime.now(timezone.utc).isoformat()
    for name, rows in data["runs"].items():
        print(name, *(round(median(x[field] for x in rows), 3)
                      for field in ("wall_ms", "cpu_ms", "rss_bytes")))
    (directory / "clone-control.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
