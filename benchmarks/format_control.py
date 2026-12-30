"""Isolate temporary strings when appending decimal integers."""
import json
import os
import re
from pathlib import Path
from statistics import median
import tempfile

from measure import (EXPECTED, HERE, LOCAL, artifact, digest, measure, output,
                     results_directory, tool)
from optimize import build

BASELINE = HERE / "v0.3-results/generated/strings.blood"


def variants(directory):
    current = directory / "generated/strings.blood"
    source = current.read_text()
    old = BASELINE.read_text()
    control, count = re.subn(r"std\.text\.push_u64\(mut formatted, (arg[0-9]+)\)",
                             r"formatted.push(std.text.show(\1))", source)
    if count != 3 or old != control:
        raise SystemExit("Direct integer writes must be the only difference from v0.3")
    return {"temporary": old, "direct": source}


def main():
    directory = results_directory()
    sources = variants(directory)
    blood = tool("BLOOD", LOCAL if LOCAL.exists() else "blood").resolve()
    data = {"script": digest(Path(__file__)), "blood": output(blood, "--version"), "baseline": digest(BASELINE),
            "new": digest(directory / "generated/strings.blood"), "runs": {}, "artifacts": {}}
    with tempfile.TemporaryDirectory(prefix="tetanus-format-") as tmp:
        path = Path(tmp)
        env = dict(os.environ, BLOOD=str(blood), BLOOD_CALLS="off", BLOOD_TOOLCHAIN="local",
                   XDG_CACHE_HOME=str(path / "cache"))
        env.pop("TETANUS_STORE", None)
        env.pop("TETANUS_CACHE", None)
        binaries = {}
        for label, src in sources.items():
            root = path / label
            root.mkdir()
            (root / "package.blood").write_text('Package { name: "converted", entry: "converted.main" }\n')
            (root / "main.blood").write_text(src)
            binaries[label] = build(root, path / (label + "-bin"), blood, env)
            data["artifacts"][label] = artifact(binaries[label], root)
            data["runs"][label] = []
        for i in range(-2, 24):
            for label in list(binaries) if i % 2 == 0 else reversed(list(binaries)):
                row = measure([binaries[label]], path, env, EXPECTED["strings"].encode())
                if i >= 0:
                    data["runs"][label].append(row)
    for label, rows in data["runs"].items():
        print(label, *(round(median(r[field] for r in rows), 3)
                       for field in ("wall_ms", "cpu_ms", "rss_bytes")))
    (directory / "format-control.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
