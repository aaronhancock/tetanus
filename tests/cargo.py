"""Compare local Cargo workspaces and test harnesses against Cargo offline."""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from textwrap import dedent

ROOT = Path(__file__).resolve().parents[1]


def write(path, source):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dedent(source).lstrip())


def package(root, name, source, extra=""):
    folder = root / name
    manifest = folder / "Cargo.toml"
    write(manifest, f'[package]\nname = "{name}"\nversion = "0.1.0"\nedition = "2021"\n{extra}')
    write(folder / "src/main.rs", source)
    return manifest


def workspace(root):
    folder = root / "local workspace"
    manifest = folder / "Cargo.toml"
    write(manifest, """
        [workspace]
        resolver = "2"
        members = ["adjustments", "counter-cli"]
        default-members = ["counter-cli"]
    """)
    dep = folder / "adjustments"
    write(dep / "Cargo.toml", """
        [package]
        name = "score-base"
        version = "0.1.0"
        edition = "2021"

        [features]
        bonus = []
    """)
    write(dep / "src/lib.rs", """
        mod arithmetic;
        fn identity(n: i32) -> i32 { n }
        pub fn adjust(n: i32) -> i32 { arithmetic::plus(crate::identity(n)) }

        #[cfg(test)]
        mod tests {
            use super::*;
            #[test]
            fn dep_unit() { assert_eq!(adjust(2), 3); }
        }
    """)
    write(dep / "src/arithmetic.rs", """
        #[cfg(feature = "bonus")]
        pub fn plus(n: i32) -> i32 { n + 10 }
        #[cfg(not(feature = "bonus"))]
        pub fn plus(n: i32) -> i32 { n + 1 }
    """)
    app = folder / "counter-cli"
    write(app / "Cargo.toml", """
        [package]
        name = "counter-cli"
        version = "0.1.0"
        edition = "2021"
        default-run = "counter-cli"

        [dependencies]
        scoring = { package = "score-base", path = "../adjustments" }

        [features]
        default = ["double"]
        double = []
        extra = ["scoring/bonus"]
        local = []
        broken = []
        missing = []

        [[example]]
        name = "demo"
        required-features = ["local"]
    """)
    write(app / "src/lib.rs", """
        mod steps;
        #[path = "config/settings.rs"]
        mod config;
        #[cfg(feature = "missing")]
        mod absent;
        #[cfg(test)]
        mod tests;

        pub fn score(n: i32) -> i32 { scoring::adjust(steps::compute(n)) + config::offset() }
        pub fn label() -> &'static str { "score" }
    """)
    write(app / "src/steps/mod.rs", """
        mod factor;
        pub fn compute(n: i32) -> i32 { n * factor::amount() }
    """)
    write(app / "src/steps/factor.rs", """
        #[cfg(feature = "double")]
        pub fn amount() -> i32 { 2 }
        #[cfg(not(feature = "double"))]
        pub fn amount() -> i32 { 1 }
    """)
    write(app / "src/config/settings.rs", """
        pub fn offset() -> i32 { if cfg!(feature = "local") { 100 } else { 0 } }
    """)
    write(app / "src/main.rs", """
        use std::env;
        use counter_cli::{label, score};

        fn main() {
            let args: Vec<String> = env::args().collect();
            println!("{} {} {:?}", label(), score(5), &args[1..]);
        }

        #[test]
        fn binary_unit() { assert_eq!(score(5), 11); }
    """)
    write(app / "src/bin/other.rs", 'fn main() { println!("other {}", counter_cli::score(3)); }\n')
    write(app / "examples/demo.rs", 'fn main() { println!("demo {}", counter_cli::score(4)); }\n')
    write(app / "src/tests.rs", """
        use super::*;

        #[test]
        fn lib_unit() { assert_eq!(score(5), 11); }

        #[test]
        #[ignore = "not part of the normal test run"]
        fn ignored_case() { panic!("ignored body executed"); }

        #[cfg(feature = "broken")]
        #[test]
        fn deliberate_failure() { assert_eq!(score(5), -1); }
    """)
    write(app / "tests/api.rs", """
        use counter_cli::score;

        #[test]
        fn integration_api() -> Result<(), &'static str> {
            if score(8) == 17 { Ok(()) } else { Err("unexpected score") }
        }
    """)
    return manifest


def private_fixture(root, leak):
    source = """
        mod vault;
        fn main() {
            let gate = vault::Gate::new(12);
            println!("{}", gate.METHOD());
        }
    """.replace("METHOD", "secret" if leak else "value")
    manifest = package(root, "private-leak" if leak else "private-ok", source)
    write(manifest.parent / "src/vault.rs", """
        pub struct Gate { n: i32 }
        impl Gate {
            pub fn new(n: i32) -> Gate { Gate { n } }
            fn secret(&self) -> i32 { self.n + 2 }
            pub fn value(&self) -> i32 { self.secret() }
        }
    """)
    return manifest


def invoke(cmd, root, env, *, reject=False):
    result = subprocess.run(cmd, cwd=root, env=env, capture_output=True, stdin=subprocess.DEVNULL,
                            timeout=90)
    if reject:
        ok = result.returncode > 0 and (result.stdout.strip() or result.stderr.strip())
    else:
        ok = result.returncode == 0
    if not ok:
        expected = "failure" if reject else "success"
        raise AssertionError(f"{cmd!r} expected {expected}, exit {result.returncode}\n"
                             f"{result.stdout.decode(errors='replace')}\n{result.stderr.decode(errors='replace')}")
    return result


def exercise(root, driver, env):
    manifest = workspace(root)
    select = ("-p", "counter-cli")
    passed = 0

    def compare(label, action, *flags, file=manifest, expected=None, reject=False, test_name=None,
                diagnostic=None):
        nonlocal passed
        cmd = [action, "--manifest-path", file, *flags]
        logging = [] if action == "test" else ["--quiet"]
        rust = invoke(["cargo", "--offline", *logging, *cmd], root, env, reject=reject)
        results = [rust]
        if driver:
            results.append(invoke([driver, "cargo", *cmd], root, env, reject=reject))
        for proc in results:
            log = proc.stdout + proc.stderr
            if expected is not None and proc.stdout != expected:
                raise AssertionError(f"{label}: {proc.args!r} stdout {proc.stdout!r}, expected {expected!r}")
            if test_name and test_name.encode() not in log:
                raise AssertionError(f"{label}: no evidence for {test_name} in {log!r}")
            if diagnostic and not re.search(diagnostic, log, re.IGNORECASE):
                raise AssertionError(f"{label}: unexpected diagnostic {log!r}")
        passed += 1
        print(f"ok {label}", flush=True)
        return rust

    compare("workspace check", "check", "--workspace")
    compare("library selection", "check", *select, "--lib")
    compare("renamed dependency", "check", "-p", "score-base", "--lib")
    args = ("two words", "--flag", "café")
    reference = compare("default binary and argv", "run", "--", *args,
                        expected='score 11 ["two words", "--flag", "café"]\n'.encode())
    compare("features propagate to dependency", "run", *select, "--bin", "counter-cli",
            "--features", "local,extra", expected=b"score 120 []\n")
    compare("no default features", "run", *select, "--no-default-features", expected=b"score 6 []\n")
    compare("example", "run", *select, "--example", "demo", "--features", "local",
            expected=b"demo 109\n")
    compare("feature-gated example", "run", *select, "--example", "demo", reject=True,
            diagnostic=b"feature")
    compare("disabled module becomes required", "check", *select, "--lib", "--features", "missing",
            reject=True, diagnostic=b"absent")
    compare("unknown feature", "check", *select, "--features", "undefined", reject=True,
            diagnostic=b"undefined")
    compare("private method inside module", "run", file=private_fixture(root, False), expected=b"14\n")
    compare("private method outside module", "check", file=private_fixture(root, True), reject=True,
            diagnostic=b"private")
    compare("library unit tests", "test", *select, "--lib", test_name="lib_unit",
            diagnostic=b"ignored_case.*ignored")
    compare("dependency unit tests", "test", "-p", "score-base", "--lib", test_name="dep_unit")
    compare("binary unit tests", "test", *select, "--bin", "counter-cli", test_name="binary_unit")
    compare("integration test", "test", *select, "--test", "api", test_name="integration_api")
    compare("failed assertion", "test", *select, "--lib", "--features", "broken", reject=True,
            test_name="deliberate_failure", diagnostic=b"failed|assertion|panic")

    # Cargo has no stable build -o. Compare the selected native artifacts.
    build = ["build", "--manifest-path", manifest, *select, "--bin", "other"]
    invoke(["cargo", "--offline", "--quiet", *build], root, env)
    rust = invoke([root / "target/debug/other"], root, env)
    if rust.stdout != b"other 7\n":
        raise AssertionError(f"unexpected reference executable output {rust.stdout!r}")
    if driver:
        exe = root / "built program"
        invoke([driver, "cargo", *build, "-o", exe], root, env)
        actual = invoke([exe], root, env)
        if (actual.stdout, actual.stderr) != (rust.stdout, rust.stderr):
            raise AssertionError("built executable differs from Cargo")
    passed += 1
    print("ok selected binary build", flush=True)

    if driver:
        emitted = invoke([driver, "cargo", "emit", "--manifest-path", manifest, *select, "--bin",
                          "counter-cli"], root, env)
        if b"namespace converted" not in emitted.stdout or b"pub fn main()" not in emitted.stdout:
            raise AssertionError(f"expected Blood source, got {emitted.stdout[:160]!r}")
        standalone = root / "emitted"
        write(standalone / "package.blood", 'Package { name: "converted", entry: "converted.main" }\n')
        (standalone / "main.blood").write_bytes(emitted.stdout)
        binary = root / "rebuilt"
        invoke([env["BLOOD"], "build", "--offline", "-o", binary], standalone, env)
        actual = invoke([binary, *args], root, env)
        if actual.stdout != reference.stdout:
            raise AssertionError(f"standalone emitted Blood output {actual.stdout!r}")
        passed += 1
        print("ok independent build from emitted Blood", flush=True)

    # Metadata only. Never ask Cargo to compile or invoke this build script.
    guarded = package(root, "guarded", "fn main() {}\n")
    write(guarded.parent / "src/lib.rs", "pub fn value() -> i32 { 2 }\n")
    write(guarded.parent / "build.rs", """
        fn main() {
            std::fs::write("build-script-ran", "unexpected").unwrap();
            panic!("build script executed");
        }
    """)
    dependent = package(root, "dependent", 'fn main() { println!("{}", guarded::value()); }\n',
                        '[dependencies]\nguarded = { path = "../guarded" }\n')
    for case in (guarded, dependent):
        invoke(["cargo", "metadata", "--offline", "--format-version=1", "--no-deps",
                "--manifest-path", case], root, env)
        if driver:
            rejection = invoke([driver, "cargo", "check", "--manifest-path", case], root, env, reject=True)
            if b"build" not in rejection.stderr.lower():
                raise AssertionError(f"missing build script diagnostic {rejection.stderr!r}")
        if any(root.rglob("build-script-ran")):
            raise AssertionError("the unsupported build script was executed")
        passed += 1
        print(f"ok {case.parent.name} build script remained inactive", flush=True)
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    parser.add_argument("--reference-only", action="store_true")
    args = parser.parse_args()
    driver = None if args.reference_only else args.driver.resolve()
    with tempfile.TemporaryDirectory(prefix="tetanus cargo ") as tmp:
        root = Path(tmp)
        env = dict(os.environ, CARGO_NET_OFFLINE="true", CARGO_TARGET_DIR=str(root / "target"),
                   CARGO_HOME=str(root / "cargo-home"), CARGO_TERM_COLOR="never")
        if driver:
            blood = env.get("BLOOD") or str(ROOT / ".toolchain/bin/blood")
            env["BLOOD"] = str(Path(shutil.which(blood) or blood).resolve())
        count = exercise(root, driver, env)
        print(f"{count} Cargo cases passed")


if __name__ == "__main__":
    main()
