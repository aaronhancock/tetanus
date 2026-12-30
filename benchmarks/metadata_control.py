"""Alternate two local Tetanus builds on warm locked Cargo workspace builds."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
from statistics import median
import tempfile

from measure import DRIVER, LOCAL, digest, measure, output, tool
from workspace import PROJECT, SOURCES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path, help="Path to the earlier trusted Tetanus executable")
    parser.add_argument("output", type=Path, help="Output JSON file")
    args = parser.parse_args()
    drivers = {"before": args.previous.resolve(), "after": DRIVER}
    blood = tool("BLOOD", LOCAL if LOCAL.exists() else "blood").resolve()
    cargo = shutil.which("cargo")
    if not cargo:
        raise SystemExit("Install Cargo and make it available on PATH.")
    data = dict(started=datetime.now(timezone.utc).isoformat(), script=digest(Path(__file__)),
                drivers={k: digest(v) for k, v in drivers.items()},
                sources={s: digest(PROJECT / s) for s in SOURCES},
                blood=output(blood, "--version"), cargo=output(cargo, "-V"),
                runs={k: [] for k in drivers})
    if data["drivers"]["before"] == data["drivers"]["after"]:
        raise SystemExit("Provide the earlier, distinct compiler.")
    with tempfile.TemporaryDirectory(prefix="tetanus-metadata-") as tmp:
        root = Path(tmp)
        work = root / "workspace"
        for rel in SOURCES:
            (work / rel).parent.mkdir(parents=True, exist_ok=True)
            (work / rel).write_bytes((PROJECT / rel).read_bytes())
        expected = "-40 °F\n32 °F\n77 °F\n212 °F\n".encode()
        for i in range(-2, 24):
            for side in (list(drivers) if i % 2 == 0 else reversed(list(drivers))):
                state = root / side
                state.mkdir(mode=0o700, exist_ok=True)
                exe = state / "thermometer"
                active = dict(os.environ, BLOOD=str(blood), BLOOD_CALLS="off", BLOOD_TOOLCHAIN="local",
                              XDG_CACHE_HOME=str(state / "tools"), CARGO_TARGET_DIR=str(state / "target"),
                              TETANUS_STORE=str(state / "store"), TETANUS_CACHE=str(state / "native"))
                cmd = [drivers[side], "cargo", "build", "--release", "--offline", "--locked",
                       "--features", "fahrenheit", "-o", exe]
                row = measure(cmd, work, active)
                measure([exe], work, active, expected)
                if i >= 0:
                    data["runs"][side].append(row)
        for side, rows in data["runs"].items():
            if len(list((root / side / "native").rglob("*.digest"))) != 1:
                raise SystemExit("Expected a single native cache entry per compiler.")
            print(side, *(round(median(r[k] for r in rows), 3) for k in ("wall_ms", "cpu_ms", "rss_bytes")))
    data["ended"] = datetime.now(timezone.utc).isoformat()
    args.output.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
