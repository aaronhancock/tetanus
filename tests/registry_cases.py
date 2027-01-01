"""Build callers of unmodified, version-pinned crates from Cargo's offline cache."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

CASES = {
    "strsim": ("0.11.1", """
use dep::osa_distance;
fn main() {
    println!("{} {}", osa_distance("kitten", "sitting"), osa_distance("abcd", "acbd"));
    println!("{} {}", osa_distance("café", "cafés"), osa_distance("✨rust", "✨ruts"));
    println!("{} {}", osa_distance("left", ""), osa_distance("", "right"));
}
""", False),
    "bytesize": ("1.3.3", """
use dep::{kb, kib, mb, mib, gb, gib};
fn main() {
    println!("{} {} {} {}", kb(7u64), kib(7u32), mb(3u16), mib(3u8));
    println!("{} {}", gb(5u64), gib(5u32));
}
""", False),
    "xterm-color": ("1.0.2", """
use dep::Color;
fn main() {
    let dark = Color::rgb(0, 0, 0);
    let light = Color::rgb(65535, 65535, 65535);
    let sample = Color::rgb(62000, 8192, 1000);
    println!("{} {} {}", dark.alpha, light.red, sample.green);
    println!("{} {} {}", dark.perceived_lightness() as i32,
        (light.perceived_lightness() * 1000.0) as i32, (sample.perceived_lightness() * 1000.0) as i32);
}
""", False),
    "cfg-if": ("1.0.4", """
dep::cfg_if! {
    if #[cfg(target_pointer_width = "64")] { fn width() -> i32 { 64 } }
    else { fn width() -> i32 { 32 } }
}
fn main() { println!("{}", width()); }
""", True),
    "rustversion": ("1.0.23", """
#[dep::since(1.70)]
fn choice() -> i32 { 70 }
#[dep::before(1.70)]
fn choice() -> i32 { 69 }
fn main() { println!("{}", choice()); }
""", True),
    "itoa": ("1.0.19", """
fn main() {
    let mut buf = dep::Buffer::new();
    println!("{}", buf.format(-32768i32));
}
""", False),
}

APIS = {
    "memchr": ("2.8.4", """
fn main() {
    println!("{}", dep::memchr(b'b', b"abc").unwrap());
}
""", False),
    "smallvec": ("1.16.7", """
fn main() {
    let mut xs = dep::SmallVec::<[i32; 2]>::new();
    xs.push(40);
    xs.push(2);
    println!("{}", xs[0] + xs[1]);
}
""", False),
    "serde_json": ("1.0.157", """
fn main() {
    let xs: Vec<i32> = dep::from_str("[40, 2]").unwrap();
    println!("{}", xs[0] + xs[1]);
}
""", False),
    "tokio": ("1.55.0", """
fn main() {
    let (send, mut recv) = dep::sync::oneshot::channel();
    send.send(42i32).unwrap();
    println!("{}", recv.try_recv().unwrap());
}
""", False),
}

# Run the same standalone Blood executable with new data after compilation.
# Do not change the original caller corpus when adding coverage here.
EXTRA = {
    "itoa": """
use dep::Buffer as Decimal;
use std::io;
fn main() {
    let mut buf = Decimal::default();
    let mut line = String::new();
    io::stdin().read_line(&mut line).unwrap();
    let n = line.trim().parse::<i64>().unwrap();
    println!("{}", buf.format(n));
    println!("{}", buf.format(18446744073709551615u64));
    println!("{}", buf.format(0u8));
    println!("{}", buf.format(i128::MIN));
    println!("{}", buf.format(u128::MAX));
    println!("{}", buf.format(-128i8));
    println!("{}", buf.format(65535u16));
    println!("{}", buf.format(-32768i16));
    println!("{}", buf.format(4294967295u32));
    println!("{}", buf.format(123usize));
    println!("{}", buf.format(-456isize));
}
""",
    "memchr": """
use dep::{memchr2, memrchr3};
use dep::memmem::{find, rfind};
use std::io;
fn main() {
    let mut text = String::new();
    io::stdin().read_line(&mut text).unwrap();
    let bytes = text.as_bytes();
    println!("{}", memchr2(b'x', b'7', bytes).unwrap_or(99));
    println!("{}", memrchr3(b'y', b'7', b'2', bytes).unwrap_or(99));
    println!("{}", find(bytes, b"17").unwrap_or(99));
    println!("{}", rfind(bytes, b"").unwrap());
    println!("{}", rfind(b"aaaaa", b"aa").unwrap());
    println!("{}", dep::memrchr(b'6', b"").is_none());
}
""",
    "smallvec": """
use dep::SmallVec;
use std::io;
fn main() {
    let mut xs: SmallVec<[i64; 2]> = SmallVec::with_capacity(1);
    let mut line = String::new();
    io::stdin().read_line(&mut line).unwrap();
    xs.push(4);
    xs.push(line.trim().parse::<i64>().unwrap());
    xs.push(6);
    println!("{} {} {}", xs.inline_size(), xs.len(), xs[1]);
    xs.reverse();
    println!("{}", xs.pop().unwrap());
    let ys = xs.into_vec();
    println!("{} {}", ys[0], ys[1]);
}
""",
    "serde_json": r"""
use dep::{from_str, from_slice, to_string};
use std::io;
fn main() {
    let mut line = String::new();
    io::stdin().read_line(&mut line).unwrap();
    let n = from_str::<i64>(&line).unwrap();
    let xs = from_slice::<Vec<i32>>(b"[40,2,-1]").unwrap();
    println!("{} {}", n, to_string(&xs).unwrap());
    println!("{}", from_str::<Vec<i32>>("[1,]").is_err());
    println!("{}", from_str::<bool>("false").unwrap());
}
""",
    "tokio": """
use dep::sync::oneshot::channel;
use std::io;
fn main() {
    let mut line = String::new();
    io::stdin().read_line(&mut line).unwrap();
    let n = line.trim().parse::<i64>().unwrap();
    let (tx, mut rx) = channel::<i64>();
    println!("{}", rx.try_recv().is_err());
    tx.send(n).unwrap();
    println!("{}", rx.try_recv().unwrap());
    println!("{}", rx.try_recv().is_err());
    let (tx2, mut rx2) = channel::<i32>();
    rx2.close();
    println!("{}", tx2.send(73).unwrap_err());
    let (tx3, mut rx3) = channel::<i32>();
    drop(tx3);
    println!("{}", rx3.try_recv().is_err());
}
""",
}


def run(args, cwd, env, data=b""):
    proc = subprocess.run(args, cwd=cwd, env=env, input=data, capture_output=True, timeout=90)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode(errors="replace")[:1200])
    return proc.stdout


def exercise(name, driver, root, env, source_only, extra):
    version, source, expand = (CASES if name in CASES else APIS)[name]
    features = ', features = ["sync"]' if name == "tokio" else ""
    work = root / name
    (work / "src").mkdir(parents=True, exist_ok=True)
    (work / "src/main.rs").write_text(EXTRA[name] if extra else source)
    package = "caller_" + name.replace("-", "_")
    (work / "Cargo.toml").write_text(
        f'[package]\nname = "{package}"\nversion = "0.1.0"\nedition = "2021"\n[dependencies]\n'
        f'dep = {{ package = "{name}", version = "={version}"{features} }}\n[workspace]\n')
    run(["cargo", "generate-lockfile", "--offline"], work, env)
    inputs = [b"-1717\n", b"0\n", b"42172\n"] if extra else [b""]
    reference = ["cargo", "run", "--quiet", "--offline", "--locked"]
    expected = [run(reference, work, env, data) for data in inputs]
    options = ["--locked", "--trusted", "--reachable"]
    if expand:
        options.append("--expand")
    if source_only:
        options.append("--source-only")
    actual = run([driver, "cargo", "run", *options], work, env, inputs[0])
    if not expected[0] or actual != expected[0]:
        raise AssertionError((name, expected[0], actual))
    emitted = run([driver, "cargo", "emit", *options], work, env)
    api = name in APIS and not source_only
    assert emitted.startswith(b"// Generated by Tetanus") and str(root).encode() not in emitted
    assert (b"// Blood API lowering:" in emitted) == api
    if api:
        assert f"// Blood API lowering: {name}::".encode() in emitted
    # Build an emitted package in isolation from Cargo and its dependencies.
    direct = root / ("variant-" if extra else "standalone-") / name
    direct.parent.mkdir(parents=True, exist_ok=True)
    run([driver, "cargo", "emit", *options, "--emit-package", direct], work, env)
    assert (direct / "main.blood").read_bytes() == emitted
    binary = direct / "converted"
    run([env["BLOOD"], "build", "--offline", "-o", binary], direct, env)
    outputs = [run([binary], direct, env, data) for data in inputs]
    if outputs != expected:
        raise AssertionError((name, expected, outputs))
    method = "API" if api else "expanded" if expand else "source"
    print("ok", name, version, method, "standalone", len(inputs), "input(s)", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    parser.add_argument("--probe-gaps", action="store_true", help="also include all five API callers")
    parser.add_argument("--source-only", action="store_true", help="require translation without API lowering")
    parser.add_argument("--extended", action="store_true", help="also run variants with changing stdin")
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    names = args.names or [*CASES, *APIS]
    if args.probe_gaps:
        names.extend(name for name in APIS if name not in names)
    if set(names) - CASES.keys() - APIS.keys():
        parser.error("unknown caller. Choices are " + ", ".join([*CASES, *APIS]))
    local = ROOT / ".toolchain/bin/blood"
    blood = shutil.which(os.getenv("BLOOD", str(local) if local.exists() else "blood"))
    if not blood:
        parser.error("set BLOOD to the local compiler")
    errors = []
    with tempfile.TemporaryDirectory(prefix="tetanus-registry-") as tmp:
        root = Path(tmp)
        env = dict(os.environ, CARGO_TARGET_DIR=str(root / "target"), CARGO_NET_OFFLINE="true",
                   BLOOD=str(Path(blood).resolve()), BLOOD_CALLS="off", BLOOD_TOOLCHAIN="local")
        for name in names:
            try:
                exercise(name, args.driver.resolve(), root, env, args.source_only, False)
                if args.extended and name in EXTRA:
                    exercise(name, args.driver.resolve(), root, env, args.source_only, True)
            except (RuntimeError, AssertionError) as error:
                print(name, repr(error), flush=True)
                errors.append(name)
    if errors:
        raise SystemExit("Failed: " + ", ".join(errors))


if __name__ == "__main__":
    main()
