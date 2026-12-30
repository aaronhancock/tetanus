"""Compare fresh release builds with and without the installed empty Blood store."""

import argparse
from hashlib import sha256
import re
from datetime import datetime, timezone
from itertools import permutations
import json
import os
from pathlib import Path
from statistics import median
import tempfile

from blood_stages import load_store
from measure import DEFAULT_RESULTS, DRIVER, EXPECTED, LOCAL, ROOT, SOURCES, digest, measure, output, tool


# Computed from the original v0.6-results/seed-control.json installation.
V1_CONTENT = "74e618be2bcb07e6950f499e633cdcc6879e7c1fe853c4ee5fd1a14767ca4dd3"


def store_fingerprint(files):
    """Check all v1 content except the prepare process ID and its temporary directory."""
    state = files.copy()
    if not re.fullmatch(rb"[0-9]+ check\n", state.pop("k2/owner.info")):
        raise ValueError("Unexpected v1 store owner")
    root = state.pop("k2-cache/checkout-root.main")
    if (not re.search(rb"seed[.]blood-tmp-[a-z0-9-]+$", root)
            or state.pop("k2-cache/checkout-store.main") != root + b"/db"):
        raise ValueError("Unexpected v1 checkout")
    rows = [(name, sha256(value).hexdigest()) for name, value in sorted(state.items())]
    return sha256(json.dumps(rows).encode()).hexdigest()


def baseline_store(data, original):
    if data.get("previous_seed_sha256") == original["seed_sha256"]:
        return True
    return (data.get("reprepared_from") == original["seed_sha256"]
            and data.get("previous_store_content") == V1_CONTENT
            and bool(re.fullmatch("[a-f0-9]{64}", data.get("previous_seed_sha256", ""))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", nargs="?", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--driver", type=Path, default=DRIVER)
    parser.add_argument("--previous", type=Path, help="include the original measured 0.6 driver")
    parser.add_argument("--reprepared", action="store_true", help="check a freshly prepared 0.6 store against archived query content")
    parser.add_argument("--rounds", type=int, default=12)
    parser.add_argument("--warmups", type=int, default=2)
    args = parser.parse_args()
    modes = ["off", "required"]
    previous = args.previous.resolve() if args.previous else None
    if previous:
        modes.append("previous")
    orders = list(permutations(modes))
    if args.rounds < 1 or args.rounds % len(orders) or args.warmups < 0:
        parser.error(f"use a positive multiple of {len(orders)} rounds and nonnegative warmups")
    driver = args.driver.resolve()
    blood = tool("BLOOD", LOCAL if LOCAL.exists() else "blood").resolve()
    seed = driver.parent / ".toolchain/tetanus-seed/v2"
    if not seed.is_file():
        raise SystemExit("No installed seed. Run make seed first.")
    data = dict(started=datetime.now(timezone.utc).isoformat(), rounds=args.rounds, orders=orders, warmups=args.warmups,
                blood=output(blood, "--version"), tetanus=output(driver, "--version"),
                tetanus_sha256=digest(driver), blood_sha256=digest(blood),
                script_sha256=digest(Path(__file__)), seed_bytes=seed.stat().st_size,
                seed_sha256=digest(seed), cases={})
    if previous:
        baseline = ROOT / "benchmarks/v0.6-results/samples.json"
        original = json.loads(baseline.with_name("seed-control.json").read_text())
        previous_seed = previous.parent / ".toolchain/tetanus-seed/v1"
        data.update(previous_sha256=digest(previous), previous_seed_sha256=digest(previous_seed),
                    previous_seed_mode="required")
        if args.reprepared:
            files = load_store(previous_seed, data["previous_seed_sha256"], 1)
            data.update(reprepared_from=original["seed_sha256"], previous_store_content=store_fingerprint(files))
        if (not baseline_store(data, original) or
                data["blood_sha256"] != original["blood_sha256"]):
            raise SystemExit("Use the original 0.6 seed and Blood toolchain")
        if data["previous_sha256"] != json.loads(baseline.read_text())["info"]["tetanus_sha256"]:
            raise SystemExit("Previous compiler differs from the measured 0.6 release")
    with tempfile.TemporaryDirectory(prefix="tetanus-seed-control-") as directory:
        work = Path(directory)
        cache = work / "cache"
        cache.mkdir(mode=0o700)
        env = dict(os.environ, BLOOD=str(blood), BLOOD_TOOLCHAIN="local", BLOOD_CALLS="off",
                   XDG_CACHE_HOME=str(cache))
        env.pop("TETANUS_STORE", None)
        env.pop("TETANUS_CACHE", None)
        for source in SOURCES:
            key = source.stem
            binary = work / "program"
            build = ["build", source, "-o", binary]
            rows = dict(source=str(source.relative_to(ROOT)), source_sha256=digest(source),
                        stdout=EXPECTED[key], **{mode: [] for mode in modes})
            data["cases"][key] = rows
            # Rotate through every order. All builds use a fresh project and
            # output path. Test each binary before recording its measurement.
            for i in range(-args.warmups, args.rounds):
                for mode in orders[i % len(orders)]:
                    binary.unlink(missing_ok=True)
                    toolchain = previous if mode == "previous" else driver
                    setting = "off" if mode == "off" else "required"
                    sample = measure([toolchain, *build], work, dict(env, TETANUS_SEED=setting))
                    measure([binary], work, env, EXPECTED[key].encode())
                    sha = digest(binary)
                    if rows.setdefault("binary_sha256", sha) != sha:
                        raise RuntimeError(f"Different executable for {key}, {mode}, round {i}")
                    if i >= 0:
                        rows[mode].append(sample)
            times = [median(r["wall_ms"] for r in rows[mode]) for mode in ("off", "required")]
            print(f"{key} median build ms, empty {times[0]:.2f}, prepared {times[1]:.2f}", flush=True)
    if previous and (data["previous_sha256"] != digest(previous) or
                     data["previous_seed_sha256"] != digest(previous_seed)):
        raise RuntimeError("Previous driver or seed changed during comparison")
    if digest(seed) != data["seed_sha256"] or digest(driver) != data["tetanus_sha256"]:
        raise RuntimeError("Tetanus or its seed changed during the comparison")
    data["ended"] = datetime.now(timezone.utc).isoformat()
    args.results.mkdir(exist_ok=True, parents=True)
    (args.results / "seed-control.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
