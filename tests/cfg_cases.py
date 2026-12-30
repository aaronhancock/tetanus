"""Compare target configuration and macro expansion with Rust's native compiler."""

import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def exercise(work, driver):
    env = dict(os.environ, CARGO_NET_OFFLINE="true", CARGO_HOME=str(work / "cargo"),
               CARGO_TARGET_DIR=str(work / "artifacts"))
    env.setdefault("BLOOD", str(ROOT / ".toolchain/bin/blood") if (ROOT / ".toolchain/bin/blood").exists()
                   else "blood")
    rust = env.get("RUSTC") or shutil.which("rustc") or "rustc"
    for flag in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS"):
        env.pop(flag, None)

    def call(*cmd, reject=None):
        result = subprocess.run(cmd, cwd=work, env=env, capture_output=True, timeout=90)
        if reject:
            assert result.returncode > 0 and reject in result.stderr, (cmd, result)
        else:
            assert result.returncode == 0, (cmd, result)
        return result.stdout

    def write(path, contents):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")

    def compare(path):
        executable = work / "reference"
        call(rust, "--edition=2021", path, "-o", executable)
        reference = call(executable)
        assert reference and call(driver, "run", path) == reference

    # Derive values from the selected toolchain, including one unsupported
    # feature to verify negative as well as positive selection.
    output = call(rust, "--print", "cfg").decode()
    features = [json.loads(line.split("=", 1)[1]) for line in output.splitlines()
                if line.startswith("target_feature=")]
    feature = features[0] if features else "nonexistent"
    predicate = f'target_feature="{feature}"'
    abi = [line for line in output.splitlines() if line.startswith(("target_env=", "target_abi="))]
    configuration = f'all({", ".join([predicate, *abi])})'
    src = work / "src/main.rs"
    write(src, """
mod helper;
fn main() {
    println!("{} {} {}", cfg!(CONDITION), cfg!(target_has_atomic="ptr"), helper::value());
}
""".replace("CONDITION", configuration))
    write(src.parent / "helper.rs", """
#[cfg(target_feature="nonexistent_feature")]
mod missing;
#[cfg_attr(target_has_atomic="ptr", cfg(not(CONDITION)))]
pub fn value() -> i32 { 12 }
#[cfg(all(target_has_atomic="ptr", CONDITION))]
pub fn value() -> i32 { 24 }
""".replace("CONDITION", predicate))
    probe = work / "rustc-probe"
    trace = work / "calls"
    write(probe, '#!/bin/sh\nprintf "%s\\n" "$*" >> ' + shlex.quote(str(trace)) +
          '\nexec ' + shlex.quote(rust) + ' "$@"\n')
    probe.chmod(0o700)
    env["RUSTC"] = str(probe)
    compare(src)
    assert trace.read_text().splitlines() == ["--print cfg"]
    print("ok native predicates queried once across module files")

    # Unexpanded syntax is data, even if it looks like a malformed cfg.
    # No rustc query is permitted while a macro is unused or stringified.
    trace.write_text("")
    write(src, """
macro_rules! unused { ($x:literal) => { cfg!(target_feature=$x) }; }
fn main() {
    println!("{}", stringify!(cfg!(target_feature = "unknown")));
}
""")
    compare(src)
    assert not trace.read_text()
    write(src, """
macro_rules! has { ($x:literal) => { cfg!(target_feature=$x) }; }
fn main() { println!("{}", has!("FEATURE")); }
""".replace("FEATURE", feature))
    compare(src)
    assert trace.read_text().splitlines() == ["--print cfg"]
    env["RUSTC"] = str(work / "missing-rustc")
    call(driver, "emit", src, reject=b"rustc --print cfg")
    write(src, 'fn main() { println!("{}", cfg!(unix)); }')
    compare(src)
    write(src, 'fn main() { println!("{}", cfg!(target_feature = "disabled")); }')
    call(driver, "check", src, reject=b"rustc --print cfg")
    env["RUSTC"] = rust
    print("ok delayed macro predicates, stringify, ordinary cfg and missing rustc")

    # Cross the Cargo boundary with the same cfg in a manifest, in a caller
    # and inside an imported no_std crate. Only the projected library gets
    # the no_std allowance.
    write(work / "Cargo.toml", """
[package]
name="app"
version="0.1.0"
edition="2021"
[target.'cfg(target_has_atomic="ptr")'.dependencies]
helper={path="helper"}
[workspace]
""")
    write(work / "helper/Cargo.toml", """
[package]
name="helper"
version="0.1.0"
edition="2021"
""")
    dep = work / "helper/src/lib.rs"
    write(dep, """
#![no_std]
macro_rules! has { ($x:literal) => { cfg!(target_feature=$x) }; }
pub fn active() -> bool { has!("FEATURE") }
""".replace("FEATURE", feature))
    write(src, """
#[cfg(target_has_atomic="ptr")]
fn main() { println!("{} {}", helper::active(), cfg!(CONDITION)); }
#[cfg(not(target_has_atomic="ptr"))]
fn main() { println!("no pointer atomics"); }
""".replace("CONDITION", predicate))
    run = [driver, "cargo", "run", "--frozen", "--trusted", "--reachable", "--source-only"]
    expected = call("cargo", "run", "--offline", "--quiet")
    assert expected and call(*run) == expected
    if features:
        # Use rustc itself as the reference for both Cargo flag encodings.
        env["RUSTC"] = str(probe)
        trace.write_text("")
        # Emit the same architecture setting the host already has. Only
        # target flags should be forwarded by the separate cfg query.
        flag = f"target-feature=+{feature}"
        for key, value in (("RUSTFLAGS", "-C " + flag + " --cfg other"),
                           ("CARGO_ENCODED_RUSTFLAGS", "-C" + flag + "\x1f--cfg\x1fother")):
            env[key] = value
            assert call(*run) == expected
            config = [line for line in trace.read_text().splitlines() if line.startswith("--print cfg")]
            assert config and all(flag in line and "other" not in line for line in config), config
            trace.write_text("")
            del env[key]
        env["RUSTC"] = rust
    if "target_has_atomic=\"ptr\"" in output:
        write(dep, "#![no_std]\n#![no_main]\npub fn active() -> bool { true }\n")
        call(*run, reject=b"unsupported crate attribute")
    print("ok target dependencies and checked no_std projection")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tetanus cfg ") as tmp:
        exercise(Path(tmp), args.driver.resolve())
