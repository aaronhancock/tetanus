"""Check named borrows, loan duration and shared slice returns against rustc."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

FIRST = "fn first<'a,'b>(x:&'a str,y:&'b str)->&'a str{x}"
LONG = "fn choose<'a>(x:&'a str,y:&'a str,b:bool)->&'a str{if b{x}else{y}}"
DATA = 'let mut x=String::from("x"); let mut y=String::from("yy");'
CASES = {
    "only_left": FIRST + "fn main(){" + DATA + """
        let selected=first(&x,&y); y.clear(); println!("{selected}"); x.clear();
    }""",
    "shared_region": LONG + "fn main(){" + DATA + """
        let selected=choose(&x,&y,false);
        println!("{selected}"); x.clear(); y.clear(); println!("{} {}", x.len(), y.len());
    }""",
    "either_origin": """
        fn choose<'a,'b>(x:&'a str,y:&'b str,b:bool)->&'b str where 'a:'b {
            let left: &'b str = x.trim();
            if b { return left; }
            y
        }
        fn main(){println!("{} {}", choose(" one ","two",true),choose("a","b",false));}
    """,
    "transitive": """
        fn shorten<'a:'b, 'b, 'c>(a:&'a str,b:&'b str,c:&'c str)->&'c str
            where 'b:'c, {
            let v:&'b str = a;
            let u:&'c str = v;
            u
        }
        fn main(){println!("{}",shorten("cat","mouse","dog"));}
    """,
    "local_static": """
        fn heading()->&'static str { " Title ".trim() }
        fn always(x:&'static str)->&'static str{x}
        fn main(){let name:&'static str=heading(); println!("{}",always(name));}
    """,
    "scalar": """
        fn pick<'a,'b>(x:&'a i32,y:&'b i32)->&'a i32 where 'b:'a { if *x>*y {x}else{y} }
        fn main(){let mut n=3;let m=5; let out=pick(&n,&m); println!("{out}"); n+=1;println!("{n}");}
    """,
    "slice": """
        fn suffix<'a>(xs:&'a [i32], n:usize)->&'a [i32] { &xs[n..] }
        fn choose<'a,'b>(xs:&'a [i32],ys:&'b [i32],b:bool)->&'b [i32]
            where 'a:'b { if b {suffix(xs,1)}else{ys} }
        fn main(){let x=[1,2,3];let y=[4,5];let a=choose(&x,&y,true);let b=choose(&x,&y,false);
            println!("{} {} {}",a.len(),a[1],b[0]);}
    """,
    "project": """
        fn head(xs:&[u8])->&[u8] { &xs[..2] }
        fn main(){let v=vec![3u8,5,7]; let h=head(&v); println!("{} {}",h[0],h[1]);}
    """,
    "record_bounds": """
        struct Pair<'long:'short,'short>{first:&'long i32,second:&'short i32}
        struct Fixed<'r:'static>(&'r i32);
        fn main(){let p=Pair{first:&4,second:&5}; println!("{} {}",p.first,p.second);}
    """,
    "match": """
        fn route<'a>(a:&'a str,b:&'a str,n:u8)->&'a str {
            match n {0=>a,1=>b,_=>"none"}
        }
        fn main(){println!("{} {}",route("a","b",1),route("a","b",42));}
    """,
}

BAD_DECL = {
    "undeclared_input": "fn f(x:&'a str) {}",
    "duplicate": "fn f<'a,'a>(x:&'a str) {}",
    "duplicate_record": "struct Bad<'r,'s,'r>{a:&'r u8,b:&'s u8}",
    "reserved_static": "struct Bad<'static>(&'static u8);",
    "reserved_placeholder": "struct Bad<'_>(&'_ u8);",
    "duplicate_with_bounds": "struct Bad<'r:'s,'s,'r>{a:&'r u8,b:&'s u8}",
    "wrong_origin": "fn f<'a,'b>(x:&'a str,y:&'b str)->&'a str{y}",
    "wrong_bound": "fn f<'a,'b>(x:&'a str,y:&'b str)->&'a str where 'a:'b {y}",
    "narrow": "fn f<'a>(x:&'a str)->&'static str{x}",
    "early_return": "fn f<'a,'b>(x:&'a str,y:&'b str)->&'a str {if true { return y; } x}",
    "one_arm": "fn f<'a>(x:&'a str,y:&str,b:bool)->&'a str{if b{x}else{y}}",
    "match_origin": "fn f<'a>(x:&'a str,y:&str,b:bool)->&'a str{match b {true=>x,false=>y}}",
    "wrong_local": "fn f<'a,'b>(x:&'a str,y:&'b str){let incorrect:&'a str=y;}",
    "unbound_local": "fn f(x:&str){let incorrect:&'a str=x;}",
    "dangling": """fn f<'a>()->&'a str{let s=String::from("local");let view=s.trim();view}""",
    "scalar_escape": "fn f<'a>()->&'a i32{let n=4; &n}",
    "slice_escape": "fn f<'a>()->&'a [u8] {let a=[1u8,2];&a[..]}",
    "slice_origin": "fn f<'a>(x:&'a [i32],y:&[i32])->&'a [i32]{ &y[..] }",
}
INVALID = {name: code+" fn main(){}" for name, code in BAD_DECL.items()}
INVALID.update({
    "borrowing_first": FIRST + "fn main(){" + DATA + 'let v=first(&x,&y); x.clear(); println!("{v}");}',
    "both_sides": LONG + "fn main(){" + DATA + 'let v=choose(&x,&y,true); y.clear(); println!("{v}");}',
    "alias": LONG + "fn main(){" + DATA + 'let v=choose(&x,&y,false); let z=v; x.clear(); println!("{z}");}',
    "via_trim": "fn main(){" + DATA + 'let v=y.trim();y.clear();println!("{v}");}',
    "scalar_alias": "fn main(){let mut n=1; let v=&n; n+=1; println!(\"{v}\");}",
    "static_arg": "fn f(x:&'static str){} fn main(){" + DATA + "f(&x);}",
    "static_local": "fn main(){" + DATA + "let v:&'static str=&x;}",
    "static_member": "struct S{v:&'static str} fn main(){" + DATA + "let s=S{v:&x};}",
    "alias_record": "struct S<'a>{v:&'a str} fn main(){" + DATA + 'let s=S{v:&x};x.clear();println!("{}",s.v);}',
})


def run(driver, work):
    for name, source in {**CASES, **INVALID}.items():
        path = work / f"{name}.rs"
        path.write_text(source)
        outputs = []
        for tool in ("rust", "translated"):
            binary = work / tool
            check = name in INVALID
            cmd = (["rustc", "--edition=2021", "-Awarnings", path, "-o", binary] if tool == "rust"
                   else [driver, "check", path] if check else [driver, "build", path, "-o", binary])
            result = subprocess.run(cmd, cwd=work, capture_output=True, timeout=60)
            if result.returncode != int(check) or b"blood trap:" in result.stderr:
                raise AssertionError((name, tool, result.returncode, result.stderr))
            if not check:
                native = subprocess.run([binary], cwd=work, capture_output=True, timeout=5, check=True)
                outputs.append((native.stdout, native.stderr))
        if outputs and outputs[0] != outputs[1]:
            raise AssertionError((name, outputs))
    print(f"lifetimes: {len(CASES)} runtime matches and {len(INVALID)} matching rejections")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tetanus-lifetimes-") as tmp:
        run(args.driver.resolve(), Path(tmp))
