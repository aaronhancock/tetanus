"""Compare positive and negative place/loan checks with Rust 2021."""

import argparse
from pathlib import Path
import subprocess
import tempfile

# Each pair differs in the use of a place, the type of an owner or the
# lifetime of a loan. Check the reason for rejection on both compilers.
PAIRS = {
    "repeat_requires_copy": (
        "let a=[Box::new(7);COUNT];",
        "COUNT", "1", "2", "E0277", "must implement Copy"),
    "empty_repeat_move": (
        'let x=String::from("text");let a=[x;0];USE',
        "USE", "", 'println!("{}",x);', "E0382", "use after drop"),
    "temporary_repeat": (
        'let x=String::from("text");let a=[OWNER.as_str();2];println!("{}",a[0]);',
        "OWNER", "x", 'String::from("text")', "E0716", "temporary string"),
    "repeat_string_loan": (
        'let mut x=String::from("text");let a=[x.as_str();3];USE',
        "USE", 'println!("{}",a[1]);x.clear();', 'x.clear();println!("{}",a[1]);',
        "E0502", "requires a mutable binding"),
    "loop_initialization": (
        'let x; loop { if true { x=1; } ELSE break; } println!("{}", x);',
        "ELSE", "else { x=2; }", "", "E0381", "possibly uninitialized"),
    "record_pattern_field": (
        "struct P{a:i32,b:i32} let mut p=P{a:1,b:2};"
        "match p {P{ref a,..}=>{p.FIELD=3;drop(*a);}}",
        "FIELD", "b", "a", "E0506", "borrowed by a pattern"),
    "nested_field_capture": (
        "struct P{x:i32,y:i32} struct W{p:P} let mut w=W{p:P{x:1,y:2}};"
        "let a=&mut w.p.y; let c=||w.p.FIELD; c(); *a+=1;",
        "FIELD", "x", "y", "E0502", "exclusively borrowed field"),
    "nested_field_alias": (
        "struct P{x:i32,y:i32} struct W{p:P} let mut w=W{p:P{x:1,y:2}};"
        "let a=&mut w.p.y; w.p.FIELD=3; *a+=1;",
        "FIELD", "x", "y", "E0506", "exclusively borrowed"),
    "temporary_mutation": (
        "let x=1; let a=&mut VALUE; *a+=1;",
        "VALUE", "1", "x", "E0596", "immutable binding"),
    "delayed_branch": (
        "let flag=true; let x: i32; if flag {x=4;} OTHERWISE println!(\"{}\",x);",
        "OTHERWISE", "else {x=3;}", "", "E0381", "possibly uninitialized"),
    "delayed_shadow": (
        "let x=2; let x:i32; x=VALUE; println!(\"{}\",x);",
        "VALUE", "5", "x", "E0381", "use of uninitialized"),

    "vec_index": (
        "let mut xs=vec![1,2]; let i=xs.len()-1; xs[INDEX]=3;",
        "INDEX", "i", "xs.len()-1", "E0502", "assignment requires"),
    "array_capture": (
        "let mut xs=[1,2]; let mut f=||{xs[0]+=2;}; ORDER",
        "ORDER", "f();xs[1]=5;", "xs[1]=5;f();", "E0506", "exclusive borrow"),
    "separate_fields": (
        "let mut pair=(1,2); let mut f=||{pair.0+=2;};pair.FIELD=3; f();",
        "FIELD", "1", "0", "E0506", "exclusive borrow"),
    "shared_capture": (
        "let mut x=4; let f=||x+1; ORDER",
        "ORDER", "let y=f(); x=3;", "x=3; let y=f();", "E0506", "assignment requires"),
    "ref_pattern": (
        "let mut x:Option<i32>=Some(2);match x{Some(ref n)=>{x=Some(*n+1); USE}None=>{x=Some(0);}}",
        "USE", "", "drop(n);", "E0506", "borrowed by a pattern"),
    "index_tuple": (
        "let xs=[String::from(\"s\")]; let t=(VALUE,);",
        "VALUE", "xs[0].clone()", "xs[0]", "E0508", "non-Copy element"),
    "index_array": (
        "let xs=[String::from(\"s\")]; let arr=[VALUE];",
        "VALUE", "xs[0].clone()", "xs[0]", "E0508", "non-Copy element"),
    "tuple_deref": (
        "let mut x=(1,2); let mut y=&REF x; y.0=4;",
        "REF", "mut", "", "E0594", "assignment requires"),
    "loop_borrow": (
        "let mut x=4; let mut values=vec![]; loop { values.push(&mut x); EXIT }",
        "EXIT", "break;", "", "E0499", "across loop iterations"),
    "method_loop": (
        'struct Bag { text:String } impl Bag { fn read(&RECEIVER self)->&str{&self.text} }'
        'let mut b=Bag{text:String::from("hello")}; let mut v=vec![];'
        'loop { v.push(b.read()); if v.len()>2 { break; } } println!("{:?}",v);',
        "RECEIVER", "", "mut", "E0499", "across loop iterations"),
    "callback_overlap": (
        "fn apply<F:FnOnce()>(x:&i32, f:F){f();}"
        "let mut xs=vec![1,2]; let x=10; apply(&OWNER,||{xs[1]=3;});",
        "OWNER", "x", "xs[0]", "E0502", "exclusive access"),
    "block_value": (
        "let x=Box::new(true);drop(&VALUE);drop(x);",
        "VALUE", "x", "{x}", "E0382", "use after drop"),
}


# These functions are deliberately never instantiated.
DECLARATIONS = {
    "borrowed_option_unwrap": (
        "fn read(v:&Option<ITEM>)->ITEM{v.unwrap()}",
        "ITEM", "u64", "String", "E0507", "cannot move out of a borrowed enum"),
    "loop_loan": (
        "fn take<I: Iterator>(xs:&mut I)->Vec<&I::Item> { let mut out=Vec::new();"
        "for ref item in xs { BODY } out }",
        "BODY", "let _ = item;", "out.push(item);", "E0515", "iteration temporary"),
    "slice_or_pattern": (
        "fn select<TBOUND>(a:&[T], b:&[T]) { match (a,b) {"
        "(&[x,..], &[]) | (&[], &[x,..]) => {}, _ => {} } }",
        "BOUND", ":Copy", "", "E0508", "from a borrowed slice"),
    "slice_binding": (
        "fn first<T>(xs:&[T]) { match xs { &[MODE x, ..] => {}, _ => {} } }",
        "MODE", "ref", "", "E0508", "from a borrowed slice"),
    "slice_ergonomics": (
        "fn first<T>(xs:&[T]) { match xs { MODE[x, ..] => {}, _ => {} } }",
        "MODE", "", "&", "E0508", "from a borrowed slice"),
    "where_copy": (
        "fn first<T>(xs:&[T]) where T:BOUND { let &[x, ..]=xs else {return;}; }",
        "BOUND", "Copy", "Clone", "E0508", "from a borrowed slice"),
    "generic_param": (
        "fn get<'a,T>(x:ARG T) -> &'a T { (&x).clone() }",
        "ARG", "&'a", "", "E0515", "owned parameter"),
    "callback_mut": (
        "fn apply<F:FnMut()>(MUT f:F){f();}",
        "MUT", "mut", "", "E0596", "mutable parameter"),
    "callback_once": (
        "fn apply<F:BOUND()>(f:F){f();f();}",
        "BOUND", "Fn", "FnOnce", "E0382", "already been consumed"),
    "closure_move": (
        "fn apply<TBOUND>(value:T){||{value;value;};}",
        "BOUND", ":Copy", "", "E0382", "moved parameter"),
    "field_move": (
        "struct Pair<T>{ left:T,right:T } fn take<T>(x:T){} "
        "fn run<T>(p:Pair<T>){take(p.left);take(VALUE);}",
        "VALUE", "p.right", "p", "E0382", "partially moved"),
    "async_partial_move": (
        "struct Wrapper<T>(T);impl<TBOUND> Wrapper<T>{fn take(_:T){}fn all(self){}"
        "async fn run(self){Self::take(self.0);Self::all(self);}}",
        "BOUND", ":Copy", "", "E0382", "partially moved"),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver", type=Path, default=Path(__file__).resolve().parents[1] / "tetanus")
    driver = parser.parse_args().driver.resolve()
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "main.rs"
        cases = {**PAIRS, **DECLARATIONS}
        for name, (template, marker, good, bad, code, diagnostic) in cases.items():
            for allowed, variant in [(True, good), (False, bad)]:
                source = template.replace(marker, variant)
                path.write_text(source + " fn main(){}\n" if name in DECLARATIONS else "fn main(){" + source + "}\n")
                for command, reason in [
                    (["rustc", "--edition=2021", "--emit=metadata", path], code),
                    ([driver, "check", path], diagnostic),
                ]:
                    result = subprocess.run(command, cwd=work, capture_output=True, text=True, timeout=30)
                    if result.returncode != (0 if allowed else 1) or (not allowed and reason not in result.stderr):
                        raise SystemExit(f"{name} {allowed=} {command[0]}\n{result.stderr}")
    print(f"borrow checks passed for {len(cases)} positive and {len(cases)} negative cases")


if __name__ == "__main__":
    main()
