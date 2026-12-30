"""Profile stock Blood on identical generated inputs with the two installation stores."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from statistics import median
import struct
import subprocess
import tempfile

from measure import DEFAULT_RESULTS, EXPECTED, LOCAL, ROOT, digest, tool

STAGES = ("check", "emit", "link", "dispatch", "stage", "close")
ROUNDS = 6


def records(data, version):
    if version == 1:
        for row in data.decode().splitlines()[2:]:
            name, value = row.split(":")
            yield name, bytes.fromhex(value)
        return
    pos = 128
    while pos < len(data):
        size, = struct.unpack_from("<Q", data, pos)
        name = data[pos + 8:pos + 8 + size].decode()
        pos += 8 + size
        size, = struct.unpack_from("<Q", data, pos)
        pos += 8
        if size > len(data) - pos:
            raise ValueError("Short installation record")
        yield name, data[pos:pos + size]
        pos += size


def load_store(path, expected, version):
    if path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("Unexpected installation store size")
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError("Installation store changed since fresh build measurements")
    files = {}
    for name, contents in records(data, version):
        if (name in files or len(files) >= 256 or len(name) > 512
                or any(part in {"", ".", ".."} or not re.fullmatch(r"[a-zA-Z0-9_.-]+", part)
                       for part in name.split("/"))
                or not (name.startswith(("k2/", "k2-cache/")) or name == "k2-objects/scan-table.v24.release"
                        or (version == 1 and not contents and name in {"k2-staged-checkout.lock", "k2.init.lock"}))):
            raise ValueError("Unexpected installation record")
        files[name] = contents
    return files


def parse(log):
    rows = dict(re.findall(r"^([a-z_]+)\s+(\d+\.\d+)\s+\d+\.\d+\s+\d+\s+", log, re.M))
    stages = {key: float(rows[key]) for key in STAGES}
    stages["wall"] = float(re.search(r"profile: wall ([\d.]+) ms", log)[1])
    stages["producers"] = int(re.search(r"query wave .*?(\d+) producers", log)[1])
    stages["scan"] = float(re.search(r"emit \(ms\): .*?scan=([\d.]+)", log)[1])
    return stages


def profile(blood, work, env, files, code, expected):
    (work / "package.blood").write_text('Package { name: "converted", entry: "converted.main" }\n')
    (work / "main.blood").write_bytes(code)
    for name, value in files.items():
        path = work / ".seed" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)
    binary = work / "program"
    build = subprocess.run([blood, "build", "--release", "--opt=3", "--lto=off", "--offline", "--db",
                            ".seed", "-o", binary, "--self-profile"], cwd=work, env=env, capture_output=True,
                           text=True, check=True, timeout=60)
    run = subprocess.run([binary], cwd=work, env=env, capture_output=True, check=True, timeout=30)
    if run.stdout != expected or run.stderr:
        raise RuntimeError("Profiled program output mismatch")
    return parse(build.stdout + build.stderr), digest(binary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, nargs="?", default=DEFAULT_RESULTS)
    parser.add_argument("--previous", required=True, type=Path, help="measured 0.6 driver beside the v1 store")
    args = parser.parse_args()
    blood = tool("BLOOD", LOCAL if LOCAL.exists() else "blood").resolve()
    path = args.results / "seed-control.json"
    study = json.loads(path.read_text())
    samples = json.loads((args.results / "samples.json").read_text())
    if digest(blood) != study["blood_sha256"] or digest(args.previous) != study["previous_sha256"]:
        raise SystemExit("Use the measured compiler binaries")
    stores = {
        "previous": load_store(args.previous.resolve().parent / ".toolchain/tetanus-seed/v1",
                               study["previous_seed_sha256"], 1),
        "current": load_store(ROOT / ".toolchain/tetanus-seed/v2", study["seed_sha256"], 2),
    }
    data = dict(script=digest(Path(__file__)), control=digest(path), rounds=ROUNDS, cases={})
    with tempfile.TemporaryDirectory(prefix="tetanus-profile-") as tmp:
        cache = Path(tmp) / "cache"
        cache.mkdir(mode=0o700)
        env = dict(os.environ, BLOOD_TOOLCHAIN="local", BLOOD_CALLS="off", BLOOD_QUERY_PROFILE="1",
                   XDG_CACHE_HOME=str(cache))
        for name, expected in EXPECTED.items():
            code = (args.results / "generated" / f"{name}.blood").read_bytes()
            if sha256(code).hexdigest() != samples["cases"][name]["blood_sha256"]:
                raise ValueError("Generated input changed")
            rows = data["cases"][name] = {k: [] for k in stores}
            for i in range(-2, ROUNDS):
                for side in (list(stores) if i % 2 == 0 else reversed(stores)):
                    with tempfile.TemporaryDirectory(dir=tmp) as work:
                        sample, binary = profile(blood, Path(work), env, stores[side], code, expected.encode())
                    if binary != study["cases"][name]["binary_sha256"]:
                        raise RuntimeError(f"{name} binary changed under profiling")
                    if i >= 0:
                        rows[side].append(sample)
            print(name, {k: median(x["check"] for x in v) for k, v in rows.items()}, flush=True)
    (args.results / "blood-stages.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
