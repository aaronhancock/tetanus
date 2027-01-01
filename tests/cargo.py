"""Compare workspaces, offline dependency resolution and tests against Cargo."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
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


def publish(registry, name, version, source, *, extra="", features=None, deps=(), build=None):
    """Publish actual .crate archives and Cargo local-registry index entries."""
    stem = f"{name}-{version}"
    archive = registry / f"{stem}.crate"
    features = features or {}
    manifest = f'[package]\nname="{name}"\nversion="{version}"\nedition="2021"\n{extra}\n'
    manifest += "[features]\n" + "".join(f"{k} = {json.dumps(v)}\n" for k, v in features.items())
    files = {"Cargo.toml": manifest, "src/lib.rs": dedent(source)}
    if build is not None:
        files["build.rs"] = build
    registry.mkdir(exist_ok=True, parents=True)
    with tarfile.open(archive, "w:gz") as tar:
        for path, data in files.items():
            contents = data.encode()
            entry = tarfile.TarInfo(f"{stem}/{path}")
            entry.size = len(contents)
            tar.addfile(entry, io.BytesIO(contents))
    record = dict(name=name, vers=version, deps=deps, cksum=hashlib.sha256(archive.read_bytes()).hexdigest(),
                  features=features, yanked=False)
    # All fixture crate names have at least four characters.
    index = registry / "index" / name[:2] / name[2:4] / name
    index.parent.mkdir(exist_ok=True, parents=True)
    with index.open("a") as handle:
        handle.write(json.dumps(record) + "\n")


def offline_sources(root, env):
    registry = root / "registry"
    git_url = "https://example.invalid/tetanus-lib"
    vendor = root / "vendor"
    write(Path(env["CARGO_HOME"]) / "config.toml", f"""
        [source.crates-io]
        replace-with = "fixture-registry"
        [source.fixture-registry]
        local-registry = {json.dumps(str(registry))}
        [source.git-library]
        git = "{git_url}"
        replace-with = "vendored"
        [source.vendored]
        directory = {json.dumps(str(vendor))}
    """)
    # Cargo accepts a lock-pinned Git source and an offline directory replacement.
    # The real metadata must still report its git+ ID and custom library name.
    dep = vendor / "git-score"
    write(dep / "Cargo.toml", """
        [package]
        name = "git-score"
        version = "0.1.0"
        edition = "2021"
        [lib]
        name = "totals"
    """)
    write(dep / "src/lib.rs", "pub fn value() -> i32 { 41 }\n")
    checksums = {f: hashlib.sha256((dep / f).read_bytes()).hexdigest() for f in ("Cargo.toml", "src/lib.rs")}
    write(dep / ".cargo-checksum.json", json.dumps(dict(files=checksums, package=None)))
    git_app = package(root, "git-app", 'fn main() { println!("{}", totals::value() + 1); }\n',
                      f'[dependencies]\ngit-score = {{ git = "{git_url}" }}\n')
    write(git_app.parent / "Cargo.lock", f"""
        version = 4
        [[package]]
        name = "git-app"
        version = "0.1.0"
        dependencies = ["git-score"]
        [[package]]
        name = "git-score"
        version = "0.1.0"
        source = "git+{git_url}#{'1' * 40}"
    """)
    for major in (1, 2):
        publish(registry, "score-unit", f"{major}.0.0", f"""
            pub fn value() -> i32 {{
                if cfg!(feature = "plus") {{ {major * 10} }} else {{ {major} }}
            }}
        """, features={"plus": []})
    publish(registry, "score-wrap", "1.0.0", "pub fn value() -> i32 { inner::value() }\n",
            extra='[dependencies]\ninner = { package = "score-unit", version = "1" }',
            deps=[dict(name="inner", package="score-unit", req="^1", kind="normal", optional=False,
                       features=[], default_features=True, target=None)])
    app = package(root, "cached-app", """
        #[cfg(feature="modern")]
        fn second() -> i32 { modern::value() }
        #[cfg(not(feature="modern"))]
        fn second() -> i32 { 0 }
        fn main() {
            println!("{} {} {}", legacy::value(), second(), score_wrap::value());
        }
    """, """
        [dependencies]
        legacy = { package = "score-unit", version = "1" }
        modern = { package = "score-unit", version = "2", optional = true }
        score-wrap = "1"
        [dev-dependencies]
        legacy = { package = "score-unit", version = "1", features = ["plus"] }
        [features]
        default = ["new"]
        new = ["modern"]
        bonus = ["legacy/plus", "modern?/plus"]
    """)
    write(app.parent / "tests/registry.rs", """
        #[test]
        fn dev_feature() { assert_eq!(legacy::value(), 10); }
    """)
    return app, git_app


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
            fn dep_unit() {
                let expected = if cfg!(feature = "bonus") { 12 } else { 3 };
                assert_eq!(adjust(2), expected);
            }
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
        verify_shared = []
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

        #[cfg(not(feature = "verify_shared"))]
        #[test]
        fn lib_unit() { assert_eq!(score(5), 11); }

        #[cfg(feature = "verify_shared")]
        #[test]
        fn shared_member_feature() { assert_eq!(score(5), 20); }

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
                diagnostic=None, absent=None, tetanus_flags=()):
        nonlocal passed
        cmd = [action, "--manifest-path", file, *flags]
        logging = [] if action == "test" else ["--quiet"]
        rust = invoke(["cargo", "--offline", *logging, *cmd], root, env, reject=reject)
        results = [rust]
        if driver:
            results.append(invoke([driver, "cargo", *cmd, *tetanus_flags], root, env, reject=reject))
        for proc in results:
            log = proc.stdout + proc.stderr
            if expected is not None and proc.stdout != expected:
                raise AssertionError(f"{label}: {proc.args!r} stdout {proc.stdout!r}, expected {expected!r}")
            if test_name and test_name.encode() not in log:
                raise AssertionError(f"{label}: no evidence for {test_name} in {log!r}")
            if absent and absent.encode() in log:
                raise AssertionError(f"{label}: unexpected {absent} in {log!r}")
            if diagnostic and not re.search(diagnostic, log, re.IGNORECASE):
                raise AssertionError(f"{label}: unexpected diagnostic {log!r}")
        passed += 1
        print(f"ok {label}", flush=True)
        return rust

    rules = root / "rules"
    write(rules / "Cargo.toml", """
        [package]
        name = "rules"
        version = "0.1.0"
        edition = "2021"
    """)
    write(rules / "src/lib.rs", """
        pub fn offset(n:i32) -> i32 { n + 5 }
        mod hidden {
            #[macro_export]
            macro_rules! add { ($n:expr) => { $crate::offset($n) } }
            #[macro_export(local_inner_macros)]
            macro_rules! twice { ($n:expr) => { add!($n) + add!($n) } }
            #[macro_export]
            macro_rules! define { ($id:ident) => { pub fn $id() -> i32 { $crate::add!(3) } } }
            #[macro_export]
            macro_rules! relay { ($helper:ident, $n:expr) => { $crate::$helper!($n) } }
            #[macro_export]
            macro_rules! function {
                ($v:vis fn $id:ident) => { $v fn $id() -> i32 { 7 } }
            }
            macro_rules! private_rule { () => { 100 } }
        }
    """)
    write(root / "facade/Cargo.toml", """
        [package]
        name = "facade"
        version = "0.1.0"
        edition = "2021"
        [dependencies]
        renamed = { package = "rules", path = "../rules" }
    """)
    write(root / "facade/src/lib.rs", """
        pub use renamed::{define, twice as scale, add, relay};
        mod inner { renamed::function!(pub(crate) fn seven); }
        pub fn get() -> i32 { inner::seven() }
    """)
    caller = package(root, "macro-client", """
        use facade::{scale as calc, define};
        fn offset(n:i32) -> i32 { n - 1 }
        macro_rules! add { ($n:expr) => { $n - 4 } }
        mod via_glob {
            use facade::*;
            pub fn get() -> i32 { scale!(4) }
        }
        define!(value);
        fn main() {
            println!("{} {} {} {} {} {} {}", calc!(1+2), facade::add!(7), value(), add!(5), offset(2), via_glob::get() + facade::get(), facade::relay!(add, 10));
        }
    """, '[dependencies]\nfacade = { path = "../facade" }')
    compare("exported macro paths and helpers", "run", file=caller, expected=b"16 12 8 1 1 25 15\n")
    write(caller.parent / "Cargo.toml", caller.read_text().replace('facade = { path = "../facade" }',
                                                                'rules = { path = "../rules" }'))
    write(caller.parent / "src/main.rs", """
        use rules::{twice, relay};
        fn main() { println!("{} {}", twice!(9), relay!(add, 10)); }
    """)
    compare("direct macro from private module", "run", file=caller, expected=b"28 15\n")
    if driver:
        direct = invoke([driver, "cargo", "run", "--trusted", "--reachable", "--manifest-path", caller], root, env)
        if direct.stdout != b"28 15\n":
            raise AssertionError("reachable macro output differs")
    write(caller.parent / "src/main.rs", "use rules::private_rule; fn main() { private_rule!(); }")
    compare("private macro stays private", "check", file=caller, reject=True)

    generated = root / "generated-dep"
    write(generated / "Cargo.toml", """
        [package]
        name = "generated-dep"
        version = "0.1.0"
        edition = "2021"
    """)
    write(generated / "src/lib.rs", """
        #[macro_use]
        mod support;
        mod hidden;
        macro_rules! setup { () => { pub mod loaded; }; }
        setup!();
    """)
    write(generated / "src/support.rs", "macro_rules! late { () => { crate::hidden::payload() }; }\n")
    write(generated / "src/hidden.rs", "pub fn payload() -> u32 { 42 }\n")
    write(generated / "src/loaded.rs", "pub fn read() -> u32 { late!() }\n")
    generated_caller = package(root, "generated-caller", """
        fn main() { println!("{}", generated_dep::loaded::read()); }
    """, '[dependencies]\ngenerated-dep = { path = "../generated-dep" }')
    compare("macro-generated reachable module", "run", file=generated_caller, expected=b"42\n")
    dep_source = generated / "src/lib.rs"
    if driver:
        write(dep_source, "#![deny(unused_variables)]\n" + dep_source.read_text())
        result = invoke([driver, "cargo", "run", "--trusted", "--reachable",
                         "--manifest-path", generated_caller], root, env)
        if result.returncode or result.stdout != b"42\n":
            raise AssertionError(f"reachable generated module failed: {result.stderr!r}")

    dep_source = generated / "src/lib.rs"
    write(dep_source, dep_source.read_text().removeprefix("#![deny(unused_variables)]\n") + """
        #[non_exhaustive]
        pub enum Status { Ready, Waiting }
        impl Status {
            pub fn value(self) -> u32 {
                match self { Status::Ready => 5, Status::Waiting => 9 }
            }
        }
    """)
    write(generated_caller.parent / "src/main.rs", """
        use generated_dep::Status;
        fn main() {
            let value = match Status::Waiting {
                Status::Ready => 0u32,
                other => other.value(),
            };
            println!("{}", value);
        }
    """)
    compare("cross-crate non-exhaustive enum with named fallback", "run",
            file=generated_caller, expected=b"9\n")
    write(generated_caller.parent / "src/main.rs", """
        use generated_dep::Status;
        fn main() {
            let _ = match Status::Ready {
                Status::Ready => 5,
                Status::Waiting => 9,
                _ if true => 0,
            };
        }
    """)
    compare("guard cannot exhaust an external enum", "check", file=generated_caller, reject=True)

    receiver_dep = root / "receiver-dep"
    write(receiver_dep / "Cargo.toml", """
        [package]
        name = "receiver-dep"
        version = "0.1.0"
        edition = "2021"
    """)
    write(receiver_dep / "src/lib.rs", """
        pub mod live {
            pub struct Receiver;
            pub fn channel() -> Receiver { Receiver }
        }
        mod methods {
            impl super::live::Receiver {
                pub fn value(&self) -> u32 { 42 }
            }
        }
        mod unused {
            use std::panic::resume_unwind;
            struct Receiver;
            impl Receiver {
                fn value(&self) -> u32 { resume_unwind(Box::new(99u32)) }
            }
            trait Unused { fn unused(&self); }
            impl Unused for super::live::Receiver {
                fn unused(&self) { resume_unwind(Box::new(100u32)) }
            }
        }
    """)
    receiver_caller = package(root, "receiver-caller", """
        fn main() { println!("{}", receiver_dep::live::channel().value()); }
    """, '[dependencies]\nreceiver-dep = { path = "../receiver-dep" }')
    compare("reachable implementation with a same-named private receiver", "run",
            file=receiver_caller, expected=b"42\n", tetanus_flags=("--trusted", "--reachable", "--source-only"))

    compare("workspace check", "check", "--workspace")
    compare("multiple package names", "test", *select, "--package", "score-base", "--lib",
            "--features", "verify_shared,score-base/bonus", test_name="shared_member_feature")
    compare("one missing among selected packages", "check", "-p", "no-such-package", *select,
            reject=True, diagnostic=b"no-such-package")
    compare("exclude workspace member", "test", "--workspace", "--exclude", "counter-cli", "--lib",
            test_name="dep_unit")
    compare("exclude requires workspace", "check", "--exclude", "counter-cli", reject=True,
            diagnostic=b"workspace")
    compare("features on different workspace members", "check", "--workspace", "--locked",
            "--features", "local,score-base/bonus")
    compare("selected member features reach renamed workspace dependencies", "test", "--lib",
            "--workspace", "--features", "verify_shared,score-base/bonus", test_name="shared_member_feature")
    compare("unknown workspace feature", "check", "--workspace", "--features", "unknown", reject=True,
            diagnostic=b"unknown")
    compare("library selection", "check", *select, "--lib")
    compare("renamed dependency", "check", "-p", "score-base", "--lib")
    args = ("two words", "--flag", "café")
    reference = compare("default binary and argv", "run", "--", *args,
                        expected='score 11 ["two words", "--flag", "café"]\n'.encode())
    compare("features propagate to dependency", "run", *select, "--bin", "counter-cli",
            "--features", "local,extra", expected=b"score 120 []\n")
    compare("qualified member and dependency features", "run", "--features",
            "counter-cli/local,scoring/bonus", expected=b"score 120 []\n")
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
    compare("check a test target", "check", *select, "--test", "api")
    compare("integration test", "test", *select, "--test", "api", test_name="integration_api")
    compare("failed assertion", "test", *select, "--lib", "--features", "broken", reject=True,
            test_name="deliberate_failure", diagnostic=b"failed|assertion|panic")

    suite = package(root, "selection", """
        fn main() {}
        #[test] fn outer() { assert_eq!(40+2, 42); }
        mod nested {
            #[test] #[should_panic(expected="reason")]
            fn missing() { eprintln!("earlier"); let v: Option<i32> = None; v.expect("reason"); }
            #[test] #[should_panic] fn empty() { let v: Option<i32> = None; v.unwrap(); }
            #[test] fn outer() { assert_ne!(0, 3); }
            #[test] #[ignore="slow"] fn delayed() { assert!(true); }
            #[test] #[should_panic(expected="bad number")]
            fn where_failed() { panic!("bad number {}", 42); }
            #[test] #[should_panic(expected="size 04 exceeds 2")]
            fn formatted_assertion() {
                let limit = 2;
                assert!(4 <= limit, "size {size:02} exceeds {limit}", size = 4);
            }
            #[test] #[should_panic] fn assert_failed() { assert_eq!(4, 7); }
            #[test] #[should_panic(expected="not implemented: case 3")]
            fn missing_case() { unimplemented!("case {}", 3); }
            #[test] #[should_panic(expected="not yet implemented")]
            fn unfinished() { todo!(); }
            #[test] #[should_panic(expected="internal error: entered unreachable code: bad state")]
            fn invalid_state() { unreachable!("bad state"); }
        }
    """)
    write(suite.parent / "benches/sample.rs", "#[test] fn measured() { assert!(true); }\n")
    compare("named bench test", "test", "--bench", "sample", file=suite, test_name="measured")
    compare("bench group", "test", "--benches", file=suite, test_name="measured")
    compare("all target test", "test", "--all-targets", file=suite, test_name="nested::where_failed")
    compare("test no-run", "test", "--no-run", file=suite, absent=" ... ok")
    compare("earlier stderr", "test", "missing", "--", "--nocapture", file=suite, test_name="earlier")
    compare("substring selection", "test", "outer", file=suite, test_name="nested::outer", absent="delayed")
    compare("exact selection", "test", "outer", "--", "--exact", file=suite,
            test_name="test outer ... ok", absent="nested::outer")
    compare("filter union and skip", "test", "--", "outer", "failed", "--skip", "where_failed",
            "--skip", "nested::outer", file=suite, test_name="assert_failed", absent="nested::outer")
    compare("only ignored", "test", "--", "--ignored", file=suite,
            test_name="nested::delayed ... ok", absent="nested::outer")
    compare("include ignored", "test", "--", "--include-ignored", file=suite,
            test_name="nested::delayed ... ok", absent=" ... ignored")
    compare("conflicting ignored filters", "test", "--", "--include-ignored", "--ignored",
            file=suite, reject=True, diagnostic=b"ignored")
    compare("list names", "test", "--", "--list", "nested", file=suite,
            test_name="nested::outer: test", absent=" ... ok")
    compare("empty selection", "test", "absent", file=suite, test_name="running 0 tests", absent=" ... ok")
    for label, body in (
        ("unexpected success", "let _x = 1;"),
        ("different panic", 'panic!("a different reason");'),
        ("nonpanic exit", 'eprintln!("tetanus test panic: denied"); std::process::exit(101);'),
    ):
        write(suite.parent / "src/main.rs",
              'fn main() {} #[test] #[should_panic(expected="denied")] fn rejects() { ' + body + ' }')
        compare(label, "test", file=suite, reject=True, test_name=None if label == "nonpanic exit" else "rejects")
        compare(label + " built", "test", "--no-run", file=suite, absent="FAILED")
        compare(label + " listed", "test", "--", "--list", file=suite, test_name="rejects: test")

    write(suite.parent / "examples/invalid.rs", "fn main() { missing_example(); }")
    compare("default test checks examples", "test", "--no-run", file=suite, reject=True,
            diagnostic=b"missing_example")
    compare("named test skips examples", "test", "--bin", "selection", "--no-run", file=suite)
    targets = package(root, "groups", """
        fn main() {}
        #[test]
        fn main_case() { assert_eq!(3, 3); }
    """, """
        [[bin]]
        name = "manual"
        test = false
        [[test]]
        name = "disabled"
        test = false
    """)
    write(targets.parent / "src/bin/manual.rs", """
        fn main() {}
        #[test]
        fn forced_bin() { assert_eq!(3, 9); }
    """)
    write(targets.parent / "examples/display.rs", """
        fn main() {}
        #[test]
        fn example_case() { assert_eq!(4, 4); }
    """)
    write(targets.parent / "tests/disabled.rs", """
        #[test]
        fn forced_integration() { panic!("explicit target ran"); }
    """)
    write(targets.parent / "benches/measure.rs", "#[test] fn bench_body() { assert!(true); }\n")
    compare("all target groups", "check", "--all-targets", file=targets)
    compare("named bench check", "check", "--bench", "measure", file=targets)
    compare("all benches check", "check", "--benches", file=targets)
    write(targets.parent / "benches/measure.rs", "#[test] fn bench_body() { missing_bench(); }\n")
    compare("bench failures included", "check", "--benches", file=targets, reject=True, diagnostic=b"missing_bench")
    compare("bench failures excluded", "check", "--bins", file=targets)
    compare("test=false skips implicit targets", "test", "--tests", file=targets, test_name="main_case")
    compare("explicit --bins overrides test=false", "test", "--bins", file=targets, reject=True,
            test_name="forced_bin")
    compare("example test group", "test", "--examples", file=targets, test_name="example_case")
    compare("explicit integration overrides test=false", "test", "--test", "disabled", file=targets,
            reject=True, test_name="forced_integration")
    write(targets.parent / "tests/invalid.rs", "#[test] fn invalid() { absent_function(); }\n")
    compare("all targets checks integration bodies", "check", "--all-targets", file=targets,
            reject=True, diagnostic=b"absent_function")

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
        plain = package(root, "standalone", "fn main() {}\n")
        invoke([driver, "cargo", "check", "--offline", "--manifest-path", plain], root, env)
        if (plain.parent / "Cargo.lock").exists():
            raise AssertionError("default path-only checking wrote Cargo.lock")
        passed += 1
        print("ok lockfile-free default path check", flush=True)
        compare("locked empty example group", "check", "--locked", "--examples", file=plain,
                reject=True, diagnostic=b"lock")
        refused = invoke([driver, "cargo", "check", "--expand", "--manifest-path", plain],
                         root, env, reject=True)
        if b"--trusted" not in refused.stderr:
            raise AssertionError("macro expansion was not gated by --trusted")
        passed += 1
        print("ok expansion requires explicit trust", flush=True)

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

    cached, pinned = offline_sources(root, env)
    registry = root / "registry"
    lock = cached.parent / "Cargo.lock"
    compare("missing lockfile", "check", "--locked", file=cached, reject=True, diagnostic=b"lock")
    if lock.exists():
        raise AssertionError("--locked wrote a missing lockfile")
    compare("registry aliases, two versions and transitive dependencies", "run", file=cached,
            expected=b"1 2 1\n")
    compare("locked workspace with registry dependencies", "check", "--workspace", "--locked", file=cached)
    if driver:
        # A locked response includes the full graph. Only the workspace package may
        # contribute targets to --workspace, even when its dependencies have libs.
        refused = invoke([driver, "cargo", "check", "--workspace", "--locked", "--lib",
                          "--manifest-path", cached], root, env, reject=True)
        if b"no matching supported Cargo target" not in refused.stderr:
            raise AssertionError("a registry library leaked into workspace targets")
        passed += 1
        print("ok registry dependencies excluded from locked workspace roots", flush=True)
    original = lock.read_bytes()
    if b"registry+" not in original:
        raise AssertionError("registry fixture did not resolve registry source IDs")
    publish(registry, "score-unit", "1.1.0", "pub fn value() -> i32 { 99 }\n", features={"plus": []})
    compare("lock pin and shared feature unification", "run", "--locked", "--features", "bonus",
            file=cached, expected=b"10 20 10\n")
    compare("weak features leave optional crates disabled", "run", "--frozen", "--no-default-features",
            "--features", "bonus", file=cached, expected=b"10 0 10\n")
    compare("strong dependency feature enables the implicit optional feature", "run", "--locked",
            "--no-default-features", "--features", "modern/plus", file=cached, expected=b"1 20 1\n")
    compare("registry dev features in integration tests", "test", "--test", "registry", "--locked",
            file=cached, test_name="dev_feature")
    if lock.read_bytes() != original:
        raise AssertionError("locked resolution changed Cargo.lock")
    write(cached, cached.read_text().replace('version = "0.1.0"', 'version = "0.1.1"'))
    compare("stale lockfile", "check", "--frozen", file=cached, reject=True, diagnostic=b"lock")
    if lock.read_bytes() != original:
        raise AssertionError("failed frozen resolution rewrote Cargo.lock")
    compare("vendored Git source and custom library name", "run", "--frozen", file=pinned, expected=b"42\n")
    patch = root / "local-patch"
    write(patch / "Cargo.toml", '[package]\nname="score-unit"\nversion="1.3.0"\nedition="2021"\n')
    write(patch / "src/lib.rs", "pub fn value() -> i32 { 77 }\n")
    patched = package(root, "patched-app", 'fn main() { println!("{}", patched::value()); }\n', """
        [dependencies]
        patched = { package = "score-unit", version = "1" }
        [patch.crates-io]
        score-unit = { path = "../local-patch" }
    """)
    compare("registry dependency overridden by path", "run", file=patched, expected=b"77\n")
    missing = package(root, "missing-registry", "fn main() {}\n", '[dependencies]\nnot-cached = "1"\n')
    compare("offline registry miss", "check", file=missing, reject=True, diagnostic=b"not-cached")
    unpinned = package(root, "missing-git", "fn main() {}\n",
                       '[dependencies]\nabsent = { git = "https://example.invalid/absent" }\n')
    compare("offline Git miss", "check", file=unpinned, reject=True, diagnostic=b"offline")

    # No compilation of the guarded sources, including in the reference toolchain.
    publish(registry, "has-build", "1.0.0", "pub fn value() -> i32 { 1 }\n",
            build=(guarded.parent / "build.rs").read_text())
    publish(registry, "has-plugin", "1.0.0", "extern crate proc_macro;\n",
            extra="[lib]\nproc-macro = true")
    for dep, detail in (("has-build", b"custom-build"), ("has-plugin", b"proc-macro")):
        case = package(root, f"guard-{dep}", "fn main() {}\n", f'[dependencies]\n{dep} = "1"\n')
        invoke(["cargo", "metadata", "--offline", "--format-version=1", "--manifest-path", case], root, env)
        if driver:
            result = invoke([driver, "cargo", "check", "--manifest-path", case], root, env, reject=True)
            if detail not in result.stderr:
                raise AssertionError(f"missing diagnostic for {dep}: {result.stderr!r}")
        if any(root.rglob("build-script-ran")):
            raise AssertionError("a registry build script was executed")
        passed += 1
        print(f"ok registry {dep} remained inactive", flush=True)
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
