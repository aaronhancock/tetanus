"""Build callers of unmodified, version-pinned crates from Cargo's offline cache."""
import argparse
import os
from pathlib import Path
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
}

# Additional callers are kept executable as a backlog. They have exactly the
# same Rust reference and stdout requirements as the ordinary regression set.
PROBES = {
    "itoa": ("1.0.19", """
fn main() {
    let mut buf = dep::Buffer::new();
    println!("{}", buf.format(-32768i32));
}
""", False),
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


def run(args, cwd, env):
    proc = subprocess.run(args, cwd=cwd, env=env, capture_output=True, timeout=90)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode(errors="replace")[:900])
    return proc.stdout


def exercise(name, driver, root, env):
    version, source, expand = (CASES if name in CASES else PROBES)[name]
    features = ', features = ["sync"]' if name == "tokio" else ""
    work = root / name
    (work / "src").mkdir(parents=True, exist_ok=True)
    (work / "src/main.rs").write_text(source)
    package = "caller_" + name.replace("-", "_")
    (work / "Cargo.toml").write_text(
        f'[package]\nname = "{package}"\nversion = "0.1.0"\nedition = "2021"\n[dependencies]\n'
        f'dep = {{ package = "{name}", version = "={version}"{features} }}\n[workspace]\n')
    run(["cargo", "generate-lockfile", "--offline"], work, env)
    expected = run(["cargo", "run", "--quiet", "--offline", "--locked"], work, env)
    args = [driver, "cargo", "run", "--locked", "--trusted", "--reachable"]
    if expand:
        args.append("--expand")
    actual = run(args, work, env)
    if not expected or actual != expected:
        raise AssertionError((name, expected, actual))
    print("ok", name, version, actual.strip(), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    parser.add_argument("--probe-gaps", action="store_true",
                        help="include experimental callers and fail on any remaining gap")
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    names = args.names or list(CASES)
    if args.probe_gaps:
        names.extend(name for name in PROBES if name not in names)
    if set(names) - CASES.keys() - PROBES.keys():
        parser.error("unknown caller. Choices are " + ", ".join([*CASES, *PROBES]))
    errors = []
    with tempfile.TemporaryDirectory(prefix="tetanus-registry-") as tmp:
        root = Path(tmp)
        env = dict(os.environ, CARGO_TARGET_DIR=str(root / "target"), CARGO_NET_OFFLINE="true")
        for name in names:
            try:
                exercise(name, args.driver.resolve(), root, env)
            except RuntimeError as error:
                print(name, error, flush=True)
                errors.append(name)
    if errors:
        raise SystemExit("Failed: " + ", ".join(errors))


if __name__ == "__main__":
    main()
