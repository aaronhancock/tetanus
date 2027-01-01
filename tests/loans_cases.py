"""Compare loan, region and closure diagnostics, including edition-dependent code."""

import argparse
from pathlib import Path
import subprocess
import tempfile


# These are local differential tests. Each negative has a nearby valid
# program to catch overly broad checks on declaration or body syntax.
CASES = {
    "capture_method": (
        "#![deny(impl_trait_overcaptures)] struct X<'a>(&'a u8);"
        "impl<'a> X<'a>{fn read(&self)->impl SizedBOUND {}}",
        "BOUND", " + '_", "", "will capture more lifetimes", "impl_trait_overcaptures"),
    "capture_receiver": (
        "struct X<'a>(&'a u8); impl<'a> X<'a>{"
        "#[deny(impl_trait_overcaptures)] fn read(&MUT self)->impl Sized + '_ {}}",
        "MUT", "", "mut", "will capture more lifetimes", "impl_trait_overcaptures"),
    "capture_outlives": (
        "#[deny(impl_trait_overcaptures)] fn read<'a,'bBOUND>(_:&'a u8,_:&'b u8)->impl Sized+'a {}",
        "BOUND", ":'a", "", "will capture more lifetimes", "impl_trait_overcaptures"),
    "inferred_tuple_bound": (
        "#![deny(opaque_hidden_inferred_bound)] trait Mark {} impl Mark for i32 {}"
        "impl<T:Mark> Mark for (T,) {} trait Has {type A:Mark;}"
        "impl Has for i32 {type A=(i32,);} fn make()->impl Has<A=(impl BOUND,)> {42i32}",
        "BOUND", "Mark", "Sized", "does not satisfy its associated type bounds", "opaque_hidden_inferred_bound"),
    "blanket_receiver": (
        "trait Edit { fn edit(&mut self); } impl<T> Edit for T {fn edit(&mut self){}}"
        "trait CallBOUND { fn change(&mut self) { self.edit(); }}",
        "BOUND", ": Sized", "", "cannot borrow", "receiver binding"),
    "static_capture": (
        "fn take<U:'static>(u:U){} fn make<T:CopyBOUND>(t:T) -> impl FnMut() {"
        "move || { move || take(t); }}",
        "BOUND", "+'static", "", "may not live long enough", "'static bound"),
    "where_static": (
        "fn take<U>(u:U) where U:'static {} fn caller<T:CopyBOUND>(t:T) { take(t); }",
        "BOUND", "+'static", "", "may not live long enough", "'static bound"),
    "reborrow": (
        "struct Stream<R>(R); struct Receiver; trait Get<T> { fn get(x:T)->Self; }"
        "impl<T,V> Get<V> for T where T:From<V> {fn get(_:V)->Self {panic!()}}"
        "impl<'a,R> Get<&'a mut Stream<R>> for Receiver {fn get(_:&'a mut Stream<R>)->Self {Receiver}}"
        "fn test<R>(s:&mut Stream<R>){for _ in 0..2 { Receiver::get(ARG); }}",
        "ARG", "&mut *s", "s", "use of moved value", "previous iteration"),
    "box_type": (
        "fn wrap<F:FnMut()>(f:F){let _:Box<F>=Box::new(VALUE);}",
        "VALUE", "f", "|| ()", "mismatched types", "caller-selected"),
    "grouped_levels": (
        "#![deny(single_use_lifetimes,missing_debug_implementations)] "
        "#[derive(Debug)] pub struct Item; LEVEL fn f<'a>(_: &'a str) {}",
        "LEVEL", "#[warn(single_use_lifetimes)]", "", "only used once", "only used once"),
    "warnings_inherent_method": (
        "#![deny(warnings)] pub struct Reader; impl Reader {"
        "fn read(&self) -> i32 { 42 } pub fn fetch(&self) -> i32 { VALUE }}",
        "VALUE", "self.read()", "0", "never used", "unused item 'Reader::read'"),
    "warnings_specific_level": (
        "#![deny(warnings)] #[LEVEL(dead_code)] fn helper(){}",
        "LEVEL", "allow", "warn", "never used", "unused item 'helper'"),
    "warnings_allow_by_default": (
        "#![deny(warnings)] LEVEL pub fn read<'a>(_: &'a str) {}",
        "LEVEL", "", "#[warn(single_use_lifetimes)]", "only used once", "only used once"),
    "warnings_late_bound_call": (
        "#![deny(warnings)] pub struct Reader; impl Reader {fn read(&self){}} "
        "pub fn fetch(r:&Reader) { r.readARGS(); }",
        "ARGS", "", "::<'_>", "cannot specify lifetime arguments", "cannot specify lifetime arguments"),
    "warnings_late_bound_generic_body": (
        "#![deny(warnings)] #![allow(dead_code)] struct Reader; impl Reader {fn read(&self){}} "
        "fn fetch<T>(r:&Reader) { r.readARGS(); }",
        "ARGS", "", "::<'_>", "cannot specify lifetime arguments", "cannot specify lifetime arguments"),
    "warnings_and_unused_mut": (
        "#![deny(warnings)] pub fn update(mut value: i32) -> i32 { CHANGE value }",
        "CHANGE", "value += 1;", "", "does not need to be mutable", "unused mut"),
    "underscore_root": (
        "#![deny(dead_code)] fn helper(){} VIS fn _caller(){helper()}",
        "VIS", "pub", "", "never used", "dead_code"),
    "single_async_input": (
        "#[deny(single_use_lifetimes)] async fn get<'a>(x:&'a str) RETURN {}",
        "RETURN {}", "-> &'a str {x}", "{}", "only used once", "only used once"),
    "single_override": (
        "#![deny(single_use_lifetimes)] LEVEL fn f<'a>(_: &'a str) {}",
        "LEVEL", "#[allow(single_use_lifetimes)]", "", "only used once", "only used once"),
    "single_use_body": (
        "#[deny(single_use_lifetimes)] fn f<'a>(x:&'a str){USE}",
        "USE", "let y:&'a str=x;", "", "only used once", "only used once"),
    "public_debug": (
        "#![deny(missing_debug_implementations)] DERIVE pub struct Item(i32);",
        "DERIVE", "#[derive(Debug)]", "", "does not implement", "does not implement Debug"),
    "debug_visibility": (
        "#![deny(missing_debug_implementations)] VIS enum State { Ready }",
        "VIS", "", "pub", "does not implement", "does not implement Debug"),
    "unreachable_cycle": (
        "#![deny(dead_code)] fn first(){second()} fn second(){first()} pub fn entry(){CALL}",
        "CALL", "first()", "", "never used", "dead_code"),
    "shadowed_function": (
        "#![deny(dead_code)] fn helper(){} pub fn entry(){CALL let helper=1;}",
        "CALL", "helper();", "", "never used", "dead_code"),
    "elided_scope": (
        "struct Borrow<'a>(&'a i32); fn outside(x:Borrow){} "
        "#[deny(elided_lifetimes_in_paths)] mod group { fn check(x:super::BorrowLIFE) {} }",
        "LIFE", "<'_>", "", "hidden lifetime", "hidden lifetime"),
    "lint_override": (
        "struct Record<'a>(&'a i32); #[deny(elided_lifetimes_in_paths)] "
        "mod inner { LEVEL fn get(_:super::Record) {} }",
        "LEVEL", "#[allow(elided_lifetimes_in_paths)]", "", "hidden lifetime", "hidden lifetime"),
    "lint_forward": (
        "#[deny(elided_lifetimes_in_paths)] fn get(_:ViewLIFE) {} struct View<'a>(&'a i32);",
        "LIFE", "<'_>", "", "hidden lifetime", "hidden lifetime"),
    "enum_borrow": (
        "#[derive(Clone)] enum Wrap<'a>{Label(&'a str)} impl<'a> Wrap<'a>{"
        "fn select(&self, other: WrapLIFE) -> Wrap<'a> {match *self {"
        "Wrap::Label(s) => {if s==\"ok\" {other} else {self.clone()}} }}}",
        "LIFE", "<'a>", "", "explicit lifetime", "borrowed field"),
    "collected": (
        "fn strings<'a>() -> Vec<&'a str> {let v:Vec<String>=vec![String::from(\"abc\")];"
        "v.iter().map(|s| VIEW).collect()}",
        "VIEW", '"fixed"', "s.trim()", "return value referencing local", "required lifetime"),
    "indirect_field": (
        "type Ref<'a>=&'a i32; type Owner<'a>=Box<Ref<'a>>;"
        "struct Storage<'a>{data:Box<Owner<'a>>}"
        "impl<'a> Storage<'a> {fn set(&mut self, v:Box<OwnerLIFE>){self.data=v;}}",
        "LIFE", "<'a>", "", "explicit lifetime", "destination field"),
    "field_ref": (
        "struct Pair<'b,T>{n:T, flag:&'b bool} impl<'b,T> Pair<'b,T>{"
        "fn get<'a>(&'a self)->&'LIFE T {match *self.flag {true => &self.n,false => panic!()}}}",
        "LIFE", "a", "b", "lifetime may not live long enough", "borrowed parameter"),
    "borrow_callable": (
        "fn consume<F>(f:F)->i32{2} fn apply<F:FnMut(i32)->i32>(mut f:F)->i32{"
        "(|x|f(x))(ARG)}",
        "ARG", "consume(1)", "consume(f)", "cannot move out", "borrowed by the called closure"),
    "tuple_owner": (
        "fn run(){let a=1;let b=2;let mut x=&a; let mut y=&a;"
        "match (&x,&y) {(&ref first,_)=>{CHANGE=&b;drop(first);}}}",
        "CHANGE", "y", "x", "cannot assign", "borrowed by a pattern"),
    "tuple_last_use": (
        "fn run(){let a=1;let b=2;let mut x=&a;match (&x,) {(&ref r,)=>{ORDER}}}",
        "ORDER", "drop(r);x=&b;", "x=&b;drop(r);", "cannot assign", "borrowed by a pattern"),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver", type=Path, default=Path(__file__).resolve().parents[1] / "tetanus")
    driver = parser.parse_args().driver.resolve()
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "main.rs"

        def compare(name, source, edition, accepted, rust_error, expected):
            path.write_text(source + "\nfn main(){}\n")
            for command, reason in [
                (["rustc", "--emit=metadata", f"--edition={edition}", path], rust_error),
                ([driver, f"--edition={edition}", "check", path], expected),
            ]:
                result = subprocess.run(command, cwd=work, capture_output=True, text=True, timeout=30)
                if result.returncode != (0 if accepted else 1) or (not accepted and reason not in result.stderr):
                    raise SystemExit(f"{name} {accepted=} {command[0]}\n{result.stderr}")

        for name, (template, marker, good, bad, code, diagnostic) in CASES.items():
            for ok, variant in [(True, good), (False, bad)]:
                compare(name, template.replace(marker, variant), 2021, ok, code, diagnostic)

        for edition in (2015, 2018, 2021, 2024):
            compare("raw_lifetime", "fn f<'r#a>(_: &'a ()) {}", edition, edition >= 2021, "found `#`", "found '#'")
        source = "#![deny(impl_trait_overcaptures)] fn read(_: &u8) -> impl Sized {}"
        for edition in (2021, 2024):
            compare("capture_edition", source, edition, edition == 2024, "will capture more lifetimes", "impl_trait_overcaptures")
        source = "fn len(){let _ = {String::new().as_str()}.len();}"
        for edition in [2021, 2024]:
            compare("tail", source, edition, edition == 2021, "temporary value dropped", "temporary value dropped")
        compare("named", "fn len(){let s=String::new(); let _ = {s.as_str()}.len();}", 2024, True, "", "")
    print(f"loans: {len(CASES)} valid/invalid pairs and nine edition checks match Rust")


if __name__ == "__main__":
    main()
