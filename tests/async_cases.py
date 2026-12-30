"""Compare Tetanus async lowering with Rust 2021 and a local one-poll driver."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

# Bind the selected driver paths in the Rust oracle without network or Cargo
# dependencies. Pending is a test failure. No test fixture needs a scheduler.
DRIVER = """
pub fn block_on<F: std::future::Future>(f: F) -> F::Output {
    let mut f = std::pin::pin!(f);
    let mut cx = std::task::Context::from_waker(std::task::Waker::noop());
    match f.as_mut().poll(&mut cx) {
        std::task::Poll::Ready(output) => output,
        std::task::Poll::Pending => panic!("fixture unexpectedly suspended"),
    }
}
pub mod executor { pub use super::block_on; }
pub mod future { pub use super::block_on; }
"""

PASS = {
    "arguments": ("""
use futures::executor::block_on as launch;
async fn pair(x:i32,y:i32)->i32{print!("{x}{y} "); x + y}
fn arg(x:i32)->i32{print!("[{x}]"); x}
fn main(){
let f=pair(arg(1),arg(2));
let g = async move { let a = (f).await; let b = ((pair(a, a))).await; b };
std::mem::drop(pair(arg(0),arg(9)));
println!("{}",launch(g));
}
""", "[1][2][0][9]12 33 6\n"),
    "out_of_order": ("""
use futures::executor::block_on;
fn trace(x:i32) -> i32 { print!("arg{x} "); x }
async fn fetch(x:i32) -> i32 { print!("poll{x} "); x + 1 }
async fn outer() -> i32 {
    let a = fetch(trace(1));
    let b = fetch(trace(2));
    print!("begin ");
    let y = b.await;
    let x = a.await;
    x + y
}
fn main() {
    let never = fetch(trace(0));
    drop(never);
    let lazy = async { print!("lazy "); outer().await };
    print!("first ");
    println!("{}", block_on(lazy));
}
""", 'arg0 first lazy arg1 arg2 begin poll2 poll1 5\n'),
    "blocks": ("""
use pollster::block_on as drive;
fn main() {
    let mut count = 2;
    let x = async move { print!("m{count} "); count + 1 };
    count += 6;
    let y = async { count += 1; count };
    let z = async { print!("never "); 20 };
    drop(z);
    print!("start ");
    let a = drive(y);
    let b = drive(x);
    println!("{} {} {}", a,b,count);
}
""", 'start m2 9 3 9\n'),
    "nested": ("""
use std::future::ready;
async fn double(x:i32) -> i32 { x * 2 }
fn main() {
    let value = futures_lite::future::block_on(async {
        let x = ready(2).await;
        let y = async { double(x).await + 1 }.await;
        double(ready(y).await).await
    });
    println!("{value}");
}
""", '10\n'),
    "err": ("""
async fn maybe(x:i32) -> Result<i32,&'static str> {
    if x < 0 { Err("negative") } else { Ok(x + 1) }
}
async fn eval(x:i32) -> Result<i32,&'static str> {
    let v = maybe(x).await?;
    let y = std::future::ready(v * 2).await;
    Ok(y)
}
fn main() {
    println!("{:?} {:?}", pollster::block_on(eval(4)), pollster::block_on(eval(-2)));
}
""", 'Ok(10) Err("negative")\n'),
    "discard": ("""
async fn trace(x: i32) { print!("bad{x} "); }
fn arg(x: i32) -> i32 { print!("{x} "); x }
fn main() {
    let _ = trace(arg(1));
    trace(arg(2));
    drop(trace(arg(3)));
    let _unused = async { trace(arg(4)).await; };
    let x = std::future::ready(arg(5));
    print!("done ");
    println!("{}", pollster::block_on(x));
}
""", "1 2 3 5 done 5\n"),
    "branches": ("""
async fn tick(n: &mut i32) -> bool { *n += 1; true }
async fn count() -> i32 {
    let mut n = 0;
    for i in 0..5 {
        if i > 2 && tick(&mut n).await { print!("{i} "); }
    }
    n
}
fn main() { println!("{}", futures::executor::block_on(count())); }
""", "3 4 2\n"),
}

REJECT = {
    "loop": ("async fn f() {} fn main() { let p = f(); loop { pollster::block_on(p); } }", "repeating"),
    "capture": ("fn main() { let a = async { 2 }; let b = async move { a.await }; }", "moving"),
    "shadow": ("use pollster::block_on; fn main() { let block_on = |x| 0; block_on(async {}); }", "ambiguous"),
    "custom_drop": ("struct S; impl Drop for S { fn drop(&mut self) {} } async fn f() {} fn main() {}", "destructors"),
    "outside": ("async fn f() {} fn main() { f().await; }", "outside"),
    "escaping": ("async fn f() {} fn main() { let x = f(); unknown(x); }", "future must"),
    "twice": ("async fn f() {} fn main() { let x = f(); pollster::block_on(x); pollster::block_on(x); }", "consumed"),
    "recursive": ("async fn f() { g().await; } async fn g() { f().await; } fn main() {}", "recursive"),
    "entry": ("async fn main() {}", "synchronous main"),
    "pending": ("async fn f() { std::future::pending().await; } fn main() {}", "non-suspending"),
    "dynamic": ("fn main() { pollster::block_on(make_future()); }", "non-suspending"),
    "async_closure": ("fn main() { let f = async || 2; }", "async block"),
    "nested_driver": ("async fn f() { pollster::block_on(async {}); } fn main() {}", "nested"),
    "bad_block": ("fn main() { let _unused = async { missing(); }; }", "missing"),
    "bad_args": ("async fn f(x: i32) {} fn main() { let _ = f(); }", "arguments"),
    "borrow": ("async fn f(x: &mut i32) {} fn main() { let mut x = 0; let _ = f(&mut x); }", "immediate await"),
    "unrecognized": ("async fn f() {} fn main() { other::block_on(f()); }", "future must"),
}


def run(*cmd, reject=None):
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if reject is not None:
        if result.returncode <= 0 or reject not in result.stderr:
            raise AssertionError(f"Expected diagnostic containing {reject!r} for {cmd}\n{result.stderr}")
    elif result.returncode:
        raise AssertionError(f"{cmd} failed\n{result.stderr}")
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    tetanus = args.driver.resolve()
    blood = ROOT / ".toolchain/bin/blood"
    if blood.is_file():
        os.environ.setdefault("BLOOD", str(blood))
    with tempfile.TemporaryDirectory(prefix="tetanus-async-") as tmp:
        directory = Path(tmp)
        shim = directory / "driver.rs"
        shim.write_text(DRIVER)
        lib = directory / "libdriver.rlib"
        rustc = [os.environ.get("RUSTC", "rustc"), "--edition=2021", "-Awarnings"]
        run(*rustc, "--crate-type=rlib", shim, "-o", lib)
        for name in ("futures", "futures_lite", "pollster"):
            rustc.extend(["--extern", f"{name}={lib}"])
        for name, (source, expected) in PASS.items():
            path = directory / f"{name}.rs"
            path.write_text(source)
            exe = directory / name
            run(*rustc, path, "-o", exe)
            reference = run(exe)
            actual = run(tetanus, "run", path)
            if reference != expected or actual != reference:
                raise AssertionError(f"{name} expected {expected!r}, Rust {reference!r}, Tetanus {actual!r}")
        for name, (source, reason) in REJECT.items():
            path = directory / f"{name}.rs"
            path.write_text(source)
            run(tetanus, "check", path, reject=reason)
    print(f"async passed {len(PASS)} Rust comparisons and {len(REJECT)} diagnostics")


if __name__ == "__main__":
    main()
