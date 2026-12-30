"""Measure fresh builds, Blood store reuse and native cache reuse with the same edits."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from statistics import median
import tempfile

from measure import HERE, DRIVER, LOCAL, EXPECTED, tool, digest, measure, output, results_directory


def main():
    results = results_directory()
    info = json.loads((results / "samples.json").read_text())["info"]
    if digest(DRIVER) != info["tetanus_sha256"]:
        raise SystemExit("Refresh primary results before comparing package stores.")
    blood = tool("BLOOD", LOCAL if LOCAL.exists() else "blood").resolve()
    data = dict(started=datetime.now(timezone.utc).isoformat(), blood=output(blood, "--version"),
                script=digest(Path(__file__)), driver=info["tetanus_sha256"], main_sha256=digest(results / "samples.json"), cases={})
    with tempfile.TemporaryDirectory(prefix="tetanus-reuse-") as tmp:
        base = Path(tmp)
        cache = base / "cache"
        cache.mkdir(mode=0o700)
        env = dict(os.environ, BLOOD=str(blood), BLOOD_TOOLCHAIN="local", BLOOD_CALLS="off",
                   XDG_CACHE_HOME=str(cache))
        env.pop("TETANUS_STORE", None)
        env.pop("TETANUS_CACHE", None)
        for program in ("collatz", "strings"):
            original = HERE / "programs" / (program + ".rs")
            if digest(original) != json.loads((results / "samples.json").read_text())["cases"][program]["rust_sha256"]:
                raise SystemExit("Benchmark source changed.")
            src = original.read_text()
            head, sep, tail = src.rpartition("}")
            if not sep or tail.strip():
                raise ValueError("Expected program ending in main")
            for scenario in ("same", "edited"):
                key = program + "-" + scenario
                case = data["cases"][key] = {}
                work = base / key
                work.mkdir()
                path = work / "program.rs"
                binary = work / "bin"
                for action in ("check", "build"):
                    rows = case[action] = {"fresh": [], "reuse": []}
                    store = work / ("store-" + action)
                    native = work / "native"
                    if action == "build":
                        rows["native"] = []
                    for i in range(-2, 10):
                        # Each edit yields new observable output, including the two warm-ups.
                        extra = "" if scenario == "same" else f"revision {i}"
                        path.write_text(src if not extra else head + f'    println!("{extra}");\n}}\n')
                        expected = EXPECTED[program].encode() + ((extra + "\n").encode() if extra else b"")
                        # Rotate all six orders for the three-way comparison, including warm-ups.
                        order = list(rows)
                        k = i % len(order)
                        order = order[k:] + order[:k]
                        if i % 2 and action == "build":
                            order.reverse()
                        for side in order:
                            active = env
                            if side == "reuse":
                                active = dict(env, TETANUS_STORE=str(store))
                            elif side == "native":
                                active = dict(env, TETANUS_CACHE=str(native))
                            command = [DRIVER, action, path]
                            if action == "build":
                                binary.unlink(missing_ok=True)
                                command.extend(["-o", binary])
                            row = measure(command, work, active)
                            if action == "build":
                                measure([binary], work, env, expected)
                            if i >= 0:
                                rows[side].append(row)
                    print(key, action, *(round(median(x["wall_ms"] for x in v), 2) for v in rows.values()),
                          flush=True)
                    case[action + "_bytes"] = sum(x.stat().st_size for x in store.rglob("*") if x.is_file())
                    if action == "build":
                        case["native_bytes"] = sum(x.stat().st_size for x in native.rglob("*") if x.is_file())
                        case["native_entries"] = len(list(native.rglob("*.digest")))
                        if case["native_entries"] != (1 if scenario == "same" else 12):
                            raise RuntimeError("Unexpected number of distinct native cache entries")
                    if not case[action + "_bytes"]:
                        raise RuntimeError("Store not populated")
    data["ended"] = datetime.now(timezone.utc).isoformat()
    (results / "store.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
