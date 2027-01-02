"""Compare edition-sensitive syntax, mixed Cargo targets and core layouts with Rust."""

import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

DISJOINT = """
    struct Point { x: i32, y: i32 }
    fn main() {
        let mut p = Point { x: 0, y: 0 };
        let mut x = || { p.x += 1; };
        let mut y = || { p.y += 2; };
        x();
        y();
        println!("{} {}", p.x, p.y);
    }
"""

JOINED_PREFIXES = """
    macro_rules! tokens { ($($_:tt)*) => {} }
    fn main() {
        tokens!(a#tag);
        tokens!(continue'label);
        tokens!(match"text" {});
        tokens!('prefix#name);
        println!("accepted");
    }
"""

PROGRAMS = [
    ("2015", 'fn main(){let async=1;let await=2;let dyn=3;let try=4;println!("{}",r#async+await+dyn+try);}'),
    ("2018", 'fn main(){let r#async=4;println!("{}",r#async);}'),
    ("2018", JOINED_PREFIXES),
    ("2021", 'fn main(){let gen=3;println!("{}",r#gen);}'),
    ("2024", 'fn main(){let r#gen=4;println!("{}",r#gen);}'),
    ("2024", """use core::mem::{self,size_of as width,align_of,MaybeUninit as Slot};
        fn main(){println!("{} {} {} {}",width::<Slot<u64>>(),align_of::<Slot<u32>>(),
            mem::size_of::<[u32;4]>(),width::<core::mem::MaybeUninit<u32>>());}"""),
    ("2021", """fn main(){println!("{} {} {} {}",core::mem::size_of::<&mut [u8]>(),
        std::mem::size_of::<Box<str>>(),core::mem::size_of::<Box<[u8]>>(),std::mem::size_of::<&[u8;4]>());}"""),
    ("2021", """use core::mem::{size_of,align_of}; fn main(){
        println!("{} {} {} {} {}",size_of::<[[u16;3];2]>(),align_of::<[[u32;2];3]>(),
            size_of::<&[[u8;3]]>(),size_of::<*const [u8]>(),size_of::<*mut i32>());}"""),
    ("2021", """use core::mem::size_of as width; fn main(){
        let v: [u8; core::mem::size_of::<u32>() + align_of::<u16>()] = [7; width::<[u16;3]>()];
        println!("{} {} {}", v.len(), size_of::<u16>(), align_of::<i64>());}"""),
    ("2021", """use core::mem::{size_of_val,align_of_val};
        fn main(){let data=[2u16,3,4];let view:&[u16]=&data[..];
            println!("{} {} {} {}",size_of_val(view),align_of_val(view),size_of_val("é"),align_of_val("ok"));}"""),
    ("2021", 'use core::cmp::{min as smaller,max}; fn main(){println!("{} {}",smaller(4,5),max(3,1));}'),
    ("2021", 'use core::val; mod core {pub fn val()->i32{8}}fn main(){println!("{}",val());}'),
    ("2021", DISJOINT),
    ("2024", DISJOINT),
]

INVALID = [
    ("2015", DISJOINT),
    ("2018", DISJOINT),
    ("2018", """#![deny(rust_2021_incompatible_closure_captures)]
        struct Foo(i32);
        impl Drop for Foo { fn drop(&mut self) { println!("{}", self.0); } }
        fn main() { let t = (Foo(1), Foo(2)); let c = move || drop(t.0); c(); }
    """),
    ("2018", "fn main(){let async=3;}"),
    ("2021", JOINED_PREFIXES),
    ("2024", "fn main(){let gen=1;}"),
    ("2024", "fn gen(){} fn main(){}"),
    ("2021", "fn main(){let _=core::mem::size_of::<MaybeUninit<u8>>();}"),
    ("2021", "fn main(){let _=core::mem::align_of_val(4);}"),
    ("2021", "fn main(){let _=core::mem::size_of::<*const Missing>();}"),
    ("2021", "fn size<T:?Sized>(){let _=size_of::<T>();} fn main(){}"),
    ("2021", "use core::mem::{size_of,missing}; fn main(){}"),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    driver = parser.parse_args().driver.resolve()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        case = root / "case.rs"

        def run(*cmd, code=0):
            result = subprocess.run(cmd, cwd=root, capture_output=True, timeout=60)
            if result.returncode != code or (code and not result.stderr):
                raise SystemExit(f"{cmd} exited {result.returncode}\n{result.stderr.decode()}\n{case.read_text()}")
            return result.stdout, result.stderr

        for edition, source in PROGRAMS:
            case.write_text(source)
            run("rustc", "--edition", edition, "case.rs", "-o", "rust")
            run(driver, "--edition", edition, "build", "case.rs", "-o", "translated")
            if run("./rust") != run("./translated"):
                raise SystemExit(f"Mismatch in {edition} program {source}")
        for edition, source in INVALID:
            case.write_text(source)
            run("rustc", "--edition", edition, "--emit=metadata", "case.rs", code=1)
            run(driver, f"--edition={edition}", "check", "case.rs", code=1)

        case.write_text("fn main(){let gen=1;}")
        run(driver, "--strict", "check", "case.rs")
        run(driver, "--edition=2024", "--strict", "check", "case.rs", code=1)
        case.write_text(PROGRAMS[0][1])
        run(driver, "--strict", "--edition=2015", "check", "case.rs")
        for options in [("--edition",), ("--edition=2022",), ("--edition=2015", "--edition", "2018")]:
            run(driver, *options, "check", "case.rs", code=2)

        # Change only the library's edition, keeping the binary's override.
        (root / "lib").mkdir()
        (root / "lib/lib.rs").write_text("pub fn gen()->i32{7}")
        (root / "Cargo.toml").write_text("""[package]
name="caller"
version="0.1.0"
edition="2024"
[dependencies]
support={path="lib"}
[[bin]]
name="caller"
path="case.rs"
edition="2021"
""")
        case.write_text('fn main(){let gen=support::r#gen();println!("{}",gen);}')
        for edition in ("2021", "2024"):
            (root / "lib/Cargo.toml").write_text(
                f'[package]\nname="support"\nversion="0.1.0"\nedition="{edition}"\n[lib]\npath="lib.rs"\n')
            run("cargo", "generate-lockfile", "--offline")
            if edition == "2021":
                rust, _ = run("cargo", "run", "--quiet", "--offline", "--locked")
                translated, _ = run(driver, "cargo", "run", "--locked")
                if rust != translated or rust != b"7\n":
                    raise SystemExit("Mixed edition Cargo results differ")
            else:
                run("cargo", "check", "--offline", "--locked", code=101)
                run(driver, "cargo", "check", "--locked", code=1)
    print(f"editions and core: {len(PROGRAMS)} native matches, {len(INVALID)} rejections, CLI and mixed Cargo checks")


if __name__ == "__main__":
    main()
