"""Reject mixed compiler revisions, partial measurements and stale generated source."""
import hashlib
import json
from itertools import permutations
from statistics import median

from blood_stages import ROUNDS, STAGES
import workspace
from clone_control import control_programs
from format_control import BASELINE as STRINGS, variants
from seed_control import baseline_store
from measure import DRIVER, HERE, ROOT, SOURCES, EXPECTED, digest, results_directory
from optimize import ARCHIVE, BASELINE, CHAINS, chain_source


def require(condition, why):
    if not condition:
        raise SystemExit(why)


def verify_cache_pair(path, info, data):
    """Optional comparison against the archived v0.4 executable."""
    baseline = HERE / "v0.4-results/samples.json"
    old = json.loads(baseline.read_text())["info"]
    study = json.loads(path.read_text())
    hashes = study["sha256"]
    require(hashes["before"] == old["tetanus_sha256"] and hashes["after"] == info["tetanus_sha256"],
            "Different compiler in cache comparison")
    require(hashes["baseline"] == digest(baseline) and hashes["measure"] == info["driver_hash"]
            and hashes["script"] == digest(HERE / "cache_control.py") and study["blood"] == info["blood"],
            "Changed cache control inputs")
    require(set(study["cases"]) == {"collatz", "strings"} and study["pairs"] == 24,
            "Expected two warm build controls with 24 paired samples")
    for name, case in study["cases"].items():
        current = data["cases"][name]
        require(hashes[name] == current["rust_sha256"] and case["blood_sha256"] == current["blood_sha256"]
                and case["stdout_sha256"] == hashlib.sha256(EXPECTED[name].encode()).hexdigest(),
                "Warm build program changed")
        rows = case["pairs"]
        require(len(rows) == 24 and sum(r["first"] == "before" for r in rows) == 12,
                "Unbalanced cache measurements")
        for metric in ("wall_ms", "cpu_ms", "rss_bytes"):
            a = [r["before"][metric] for r in rows]
            b = [r["after"][metric] for r in rows]
            require(min(a + b) > 0 and case["medians"][metric] == dict(
                before=median(a), after=median(b), paired_delta=median(y - x for x, y in zip(a, b))),
                f"Unexpected {metric} summary for {name}")


def main():
    path = results_directory()
    def read(name):
        return json.loads((path / (name + ".json")).read_text())
    data = read("samples")
    info = data["info"]
    if path.name in ("v0.8-results", "v0.9-results", "v0.10-results", "v0.11-results", "v0.12-results", "v0.13-results", "v0.14-results", "v0.15-results", "v0.16-results", "v0.17-results", "v0.18-results", "v0.19-results", "v0.20-results", "v0.21-results", "v0.22-results") or (path / "seed-control.json").exists():
        seed = read("seed-control")
        modes = ["off", "required"]
        if "previous_sha256" in seed:
            old = json.loads((HERE / "v0.6-results/samples.json").read_text())
            base = json.loads((HERE / "v0.6-results/seed-control.json").read_text())
            require(seed["previous_seed_mode"] == "required" and baseline_store(seed, base)
                    and seed["blood_sha256"] == base["blood_sha256"], "Baseline seed or toolchain changed")
            require(seed["previous_sha256"] == old["info"]["tetanus_sha256"], "Different previous compiler")
            profile = read("blood-stages")
            require(profile["control"] == digest(path / "seed-control.json")
                    and profile["script"] == digest(HERE / "blood_stages.py")
                    and profile["rounds"] == ROUNDS and set(profile["cases"]) == set(EXPECTED),
                    "Different Blood stage inputs")
            for name, sides in profile["cases"].items():
                require(set(sides) == {"previous", "current"}, f"Missing profile for {name}")
                for rows in sides.values():
                    require(len(rows) == ROUNDS and all(r["wall"] > 0 and r["producers"] > 0
                            and all(r[k] >= 0 for k in (*STAGES, "scan")) for r in rows),
                            f"Incomplete Blood profile for {name}")
            modes.append("previous")
        require(info["seed"] == "required" and info["project_cache"] is False
                and info["blood_sha256"] == seed["blood_sha256"], "Fresh build profile changed")
        for case in data["cases"].values():
            require(set(case["cold"]) == {"rust", "tetanus"} and
                    all(len(rows) == 4 and all(row["wall_ms"] > 0 for row in rows)
                        for rows in case["cold"].values()), "Missing cold samples")
        require(seed["tetanus_sha256"] == info["tetanus_sha256"] and seed["blood"] == info["blood"]
                and seed["script_sha256"] == digest(HERE / "seed_control.py")
                and seed["orders"] == [list(p) for p in permutations(modes)]
                and seed["rounds"] == 12 and seed["warmups"] == 2 and seed["seed_bytes"] > 0
                and set(seed["cases"]) == set(data["cases"]), "Unexpected seed experiment inputs")
        for name, case in seed["cases"].items():
            require(case["source_sha256"] == data["cases"][name]["rust_sha256"]
                    and case["stdout"] == EXPECTED[name] and len(case["binary_sha256"]) == 64,
                    f"Seed workload changed for {name}")
            for arm in modes:
                rows = case[arm]
                require(len(rows) == seed["rounds"]
                        and all(row[k] > 0 for row in rows for k in ("wall_ms", "cpu_ms", "rss_bytes")),
                        f"Incomplete seed measurements for {name}")
        print("Verified fresh build comparison")
    opt = read("optimization")
    cache = read("store")
    control = read("clone-control")
    extra = read("supplement")
    sources = {p.name: digest(p) for p in sorted((ROOT / "src").glob("*.blood"))}
    require(sources == info["source_hashes"] == opt["sources"]["current"], "Compiler sources changed")
    require(info["package_sha256"] == digest(ROOT / "package.blood"), "Compiler manifest changed")
    require(opt["baseline_sha256"] == digest(BASELINE) and opt["archive_sha256"] == digest(ARCHIVE),
            "Baseline measurements or source archive changed")
    require(opt["sources"]["original"] == json.loads(BASELINE.read_text())["info"]["source_hashes"],
            "Baseline compiler sources differ from the original measurement")
    require(opt["frontend_sha256"] == extra["frontend_sha256"] == digest(HERE / "frontend.blood"),
            "Front-end timing helper changed")
    require(digest(DRIVER) == info["tetanus_sha256"] == opt["new_driver_sha256"] == cache["driver"],
            "Mixed compiler binaries")
    require(digest(HERE / "measure.py") == info["driver_hash"], "Measurement script changed")
    require(info["blood"] == control["blood"] == extra["blood"] == opt["blood"] == cache["blood"],
            "Different Blood versions")
    require(info["rust"] == extra["rust"] == opt["rust"], "Different Rust versions")
    require(info["rust_flags"] == opt["rust_flags"] and info["blood_flags"] == opt["blood_flags"],
            "Different build flags")
    require(extra["main_sha256"] == cache["main_sha256"] == digest(path / "samples.json"),
            "Supplement or store measurements refer to another run")
    require(set(data["cases"]) == set(extra["cases"]) == set(EXPECTED), "Missing workloads")
    for src in SOURCES:
        name = src.stem
        case = data["cases"][name]
        require(case["rust_sha256"] == digest(src), f"Rust changed for {name}")
        require(case["blood_sha256"] == digest(path / "generated" / (name + ".blood")),
                f"Generated code changed for {name}")
        require(case["stdout"] == EXPECTED[name], f"Incorrect expected output for {name}")
        require(set(case["run"]) == {"rust", "tetanus"} and
                set(case["build"]) == {"rust", "tetanus", "emit", "blood"}, f"Missing side for {name}")
        for stage, count in (("run", info["runs"]), ("build", info["builds"])):
            for side, rows in case[stage].items():
                require(len(rows) == count and all(r["wall_ms"] > 0 for r in rows), f"Incomplete {stage} {side}")
        for side in ("rust", "checked", "tetanus"):
            require(len(extra["cases"][name][side]) == 18, f"Short sensitivity run for {name}")
        require(len(extra["cases"][name]["frontend_ns_per_file"]) == 8, f"Missing translation timings for {name}")
    require(opt["borrow_sha256"] == digest(HERE / "borrow.rs"), "Changed borrow program")
    require(set(opt["borrow"]) == {"original", "current", "rust"} and
            all(len(case["runs"]) == 24 for case in opt["borrow"].values()), "Incomplete borrow measurements")
    require(control["optimization_sha256"] == digest(path / "optimization.json"),
            "Clone control refers to another optimization run")
    _, forced = control_programs(path, opt)
    require(control["forced_sha256"] == hashlib.sha256(forced.encode()).hexdigest(),
            "Changed clone control program")
    require(control["source"] == digest(path / "borrow-current.blood"), "Changed borrow translation")
    require(set(control["runs"]) == {"borrow", "clone"} and
            all(len(rows) == 24 for rows in control["runs"].values()), "Incomplete clone control")
    require(set(opt["chains"]) == set(map(str, CHAINS)), "Missing function chains")
    for key, chain in opt["chains"].items():
        source = chain_source(int(key)).encode()
        require(chain["sha256"] == hashlib.sha256(source).hexdigest() and chain["bytes"] == len(source),
                f"Changed input for {key}-function chain")
        require(chain["batch"] == CHAINS[int(key)] and
                all(len(chain[side]["ns_per_file"]) == 10 for side in ("original", "current")),
                f"Incomplete samples for {key}-function chain")
        require(chain["original"]["output_sha256"] == chain["current"]["output_sha256"],
                f"Translation mismatch for {key}-function chain")
    require(set(cache["cases"]) == {f"{p}-{s}" for p in ("collatz", "strings") for s in ("same", "edited")},
            "Missing store case")
    require(cache["script"] == digest(HERE / "store.py"), "Changed cache experiment")
    for key, case in cache["cases"].items():
        require(case["native_bytes"] > 0 and case["native_entries"] == (1 if key.endswith("same") else 12),
                "Unexpected native cache entries")
        require(len(case["build"]["native"]) == 10, "Incomplete native build comparison")
        for stage in ("check", "build"):
            require(case[stage + "_bytes"] > 0, "Missing cache")
            for side in ("fresh", "reuse"):
                require(len(case[stage][side]) == 10, "Incomplete cache comparison")
    fmt = read("format-control")
    require(fmt["script"] == digest(HERE / "format_control.py") and fmt["blood"] == info["blood"] and fmt["baseline"] == digest(STRINGS)
            and fmt["new"] == data["cases"]["strings"]["blood_sha256"], "Mismatched formatting control")
    require(fmt["runs"].keys() == variants(path).keys()
            and all(len(r) == 24 for r in fmt["runs"].values()), "Incomplete formatting comparison")
    project = read("workspace")
    require(project["main_sha256"] == digest(path / "samples.json") and project["driver"] == digest(DRIVER)
            and project["script"] == digest(HERE / "workspace.py") and project["blood"] == info["blood"],
            "Mismatched workspace measurements")
    require(project["sources"] == {s: digest(workspace.PROJECT / s) for s in workspace.SOURCES},
            "Workspace sources changed")
    require(set(project["stages"]) == set(workspace.STAGES), "Missing workspace stage")
    for stage, rows in project["stages"].items():
        expected = [100 + i if stage == "edited" else 32 for i in range(workspace.REPEATS)]
        require(set(rows) == {"cargo", "tetanus"}, "Missing workspace compiler")
        for group in rows.values():
            require([r["offset"] for r in group] == expected and
                    all(r["wall_ms"] > 0 and r["binary_bytes"] > 0 for r in group),
                    "Incomplete workspace measurements")
    print("Consistent compiler, sources and samples across the benchmark records")
    if (path / "cache-control.json").exists():
        verify_cache_pair(path / "cache-control.json", info, data)
        print("Verified the paired native cache comparison")
    for name in ("workspace-control", "workspace-repeat"):
        if not (path / (name + ".json")).exists():
            continue
        pair = read(name)
        previous = json.loads((HERE / "v0.4-results/samples.json").read_text())["info"]
        require(pair["drivers"] == {"before": previous["tetanus_sha256"], "after": info["tetanus_sha256"]}
                and pair["script"] == digest(HERE / "metadata_control.py") and pair["blood"] == info["blood"]
                and pair["sources"] == read("workspace")["sources"] and pair["cargo"] == read("workspace")["cargo"]
                and all(len(pair["runs"][side]) == 24 for side in ("before", "after")),
                "Workspace comparison inputs changed")
        print(f"Verified {name}")


if __name__ == "__main__":
    main()
