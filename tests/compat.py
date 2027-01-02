"""Check Tetanus against golden outputs and, optionally, Rust 2021."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
TETANUS = HERE.parent / "tetanus"
LOCAL_BLOOD = HERE.parent / ".toolchain" / "bin" / "blood"
BLOOD = os.environ.get("BLOOD") or (LOCAL_BLOOD if LOCAL_BLOOD.is_file() else "blood")

PASS = {
    "functions": "fib(10) = 55, even = false\n",
    "expressions": "14 12 true -2 -1\n",
    "loops": "123 13 12 11 10 9\n",
    "order": "12 -> false true 12\n",
    "printing": '{42}\t"true"\\100%\n// not a comment\n\n',
    "variants": "0 7 6\n",
    "records": "8 3\n",
    "collections": "[5, 1, 4] [10, 2, 8]\n",
    "strings": "tetanus⚙! 11 true tanus\n",
    "formatting": '[3][4]"4"\\3:3 ${x} ok\tA☃\n',
    "integers": "175 -81 65408\n",
}

for golden in sorted((HERE / "pass").glob("*.out")):
    PASS[golden.stem] = golden.read_text()
untested = {p.stem for p in (HERE / "pass").glob("*.rs")} - PASS.keys()
if untested:
    raise SystemExit(f"Missing golden outputs: {sorted(untested)}")


REJECT = {
    "write_through_shared_reference_to_mutable_reference": (
        "fn main() { let mut value = 1; let shared = &&mut value; **shared = 5; }"
    ),
    "move_captured_enum_from_iterator_closure": (
        "enum Item { Text(String) } fn main() { let item = Item::Text(String::from(\"owned\")); "
        "let _: Vec<Item> = (0..2).map(|_| item).collect(); }"
    ),
    "trait_static_inference_preserves_associated_error": (
        "trait Source { type Error; } struct Token; impl Source for Token { type Error = u8; } "
        "trait Decode: Sized { fn decode<T: Source>(input: T) -> Result<Self, T::Error>; } "
        "impl Decode for u8 { fn decode<T: Source>(_: T) -> Result<Self, T::Error> { Ok(1) } } "
        "impl Decode for u32 { fn decode<T: Source>(_: T) -> Result<Self, T::Error> { Ok(2) } } "
        "fn main() { let _: Result<u8, u32> = Decode::decode(Token); }"
    ),
    "deferred_format_borrow_conflict": (
        "use std::fmt::Display; fn render<T: Display>(value: T) -> String { value.to_string() } "
        "fn main() { let mut n = 1; let _ = render(format_args!(\"{} {}\", n, { n = 2; n })); }"
    ),
    "generic_move_in_fallthrough_guard": (
        "fn consume<T>(_: T) -> bool { true } "
        "fn choose<T>(value: T, flag: bool) -> bool { "
        "match flag { true if consume(value) => false, _ => consume(value) } } fn main() {}"
    ),
    "borrowed_destructuring_destination": (
        "fn main() { let mut value = 1; let mut other = 2; let alias = &value; "
        "(value, other) = (other, value); println!(\"{alias}\"); }"
    ),
    "implicit_capture_in_concatenated_format": (
        "fn main() { let size = 12; println!(concat!(\"size \", \"{size}\")); }"
    ),
    "aliased_formatter_arguments": (
        "use std::fmt::Formatter; "
        "struct Writer<'a, 'b> { inner: &'a mut Formatter<'b> } "
        "fn emit(_: &mut Formatter<'_>, _: &mut Formatter<'_>) {} "
        "fn write(writer: &mut Writer<'_, '_>) { emit(writer.inner, writer.inner); } "
        "fn main() {}"
    ),
    "unbounded_generic_comparison_through_slice": (
        "fn largest<T>(values: &[T]) -> &T { let mut largest = &values[0]; "
        "for item in values { if item > largest { largest = item; } } largest } "
        "fn main() { let values = [1, 2, 3]; let _ = largest(&values); }"
    ),
    "unconstrained_box_from_slice": (
        "fn main() { let bytes = [1u8]; let slice = &bytes[..]; let _boxed = Box::from(slice); }"
    ),
    "unimported_alloc_box_constructor": (
        "fn main() { let bytes = [1u8]; let _boxed: Box<[u8]> = alloc::boxed::Box::from(&bytes[..]); }"
    ),
    "invalid_macro_expression_follower": (
        "macro_rules! invalid { ($value:expr [ $index:expr ]) => { () }; } "
        "fn main() {}"
    ),
    "nested_temporary_borrow_through_deref": (
        "fn value() -> i32 { 42 } "
        "fn main() { let &ref borrowed = *&&value(); let _ = *borrowed; }"
    ),
    "temporary_borrow_as_async_block_result": (
        "fn value() -> i32 { 42 } "
        "fn main() { let future = async { &value() }; let _ = future; }"
    ),
    "temporary_borrow_as_match_result": (
        "fn value() -> i32 { 42 } "
        "fn main() { let borrowed = match &value() { bound => bound }; let _ = *borrowed; }"
    ),
    "mutable_tree_item_retains_map_borrow": (
        "use std::collections::BTreeMap; fn main() { "
        "let mut map = BTreeMap::new(); map.insert(1, 2); "
        "let mut iter = map.values_mut(); let value = iter.next().unwrap(); "
        "map.insert(3, 4); *value = 5; }"
    ),
    "projected_map_range_is_not_exact_size": (
        "use std::collections::BTreeMap; fn main() { "
        "let mut table = BTreeMap::new(); table.insert(1, 2); "
        "let keys = table.range(1..=2).map(|(key, _)| key); let _ = keys.len(); }"
    ),
    "borrowed_text_enum_escapes_owner": (
        "enum Input { Text(String) } enum View<'a> { Text(&'a str) } "
        "fn escapes<'a>() -> View<'a> { let input = Input::Text(String::from(\"payload\")); "
        "match &input { Input::Text(value) => View::Text(value) } } fn main() {}"
    ),
    "borrow_from_local_enum_payload": (
        "struct Key { text: String } impl Key { fn key(&self) -> &String { &self.text } } "
        "enum Entry { Vacant(Key), Occupied(Key) } fn borrowed<'a>() -> &'a String { "
        "let entry = Entry::Vacant(Key { text: String::from(\"key\") }); "
        "match &entry { Entry::Vacant(e) => e.key(), Entry::Occupied(e) => e.key() } } "
        "fn main() {}"
    ),
    "map_eq_receiver_borrow": (
        "use std::collections::BTreeMap; fn main() { let mut a: BTreeMap<i32, i32> = BTreeMap::new(); "
        "let b = BTreeMap::new(); let _ = a.eq({ a.clear(); &b }); }"
    ),
    "map_equality_operand_borrow": (
        "use std::collections::BTreeMap; fn main() { let mut a: BTreeMap<i32, i32> = BTreeMap::new(); "
        "let b = BTreeMap::new(); let _ = &a == { a.clear(); &b }; }"
    ),
    "map_incomparable_value": (
        "use std::collections::BTreeMap; struct Entry { value: u32 } "
        "fn main() { let mut map = BTreeMap::new(); map.insert(1, Entry { value: 2 }); "
        "let _ = map.eq(&map); }"
    ),
    "map_unclonable_value": (
        "use std::collections::BTreeMap; struct Entry { value: u32 } "
        "fn main() { let mut map = BTreeMap::new(); map.insert(1, Entry { value: 2 }); "
        "let _ = map.clone(); }"
    ),
    "cyclic_iterator_item": "trait T: Iterator<Item = Option<Self::Item>> {} fn main() {}",
    "mutate_slice_during_skip_count": (
        "fn main() { let mut values = vec![1u8, 2]; "
        "for _ in values.iter().skip({ values.push(3); 1 }) {} }"
    ),
    "unimported_error_trait": (
        '#[derive(Debug)] struct Failure; impl std::fmt::Display for Failure { '
        "fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result { "
        'write!(f, "failure") } } impl Error for Failure {} fn main() {}'
    ),
    "short_self_slice_result": (
        "trait Decode<'a>: Sized { fn decode(bytes: &[u8]) -> Result<Self, u8>; } "
        "impl<'a> Decode<'a> for &'a [u8] { "
        "fn decode(bytes: &[u8]) -> Result<Self, u8> { Ok(bytes) } } fn main() {}"
    ),
    "unimported_io_write": (
        "struct Output; impl io::Write for Output { "
        "fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> { Ok(bytes.len()) } "
        "fn flush(&mut self) -> std::io::Result<()> { Ok(()) } } fn main() {}"
    ),
    "macro_recursion_limit": (
        '#![recursion_limit = "4"]\n'
        "macro_rules! m {() => {m!(1);}; (1) => {m!(2);}; (2) => {m!(3);}; "
        "(3) => {m!(4);}; (4) => {}; } fn main() { m!(); }"
    ),
    "static_enum_requires_sync": (
        "use std::cell::Cell; enum Node { Empty, Value(Cell<u8>) } "
        "static EMPTY: Node = Node::Empty; fn main() {}"
    ),
    "shared_result": 'fn view(s:&String)->&str{s.as_str()} fn main(){let mut s=String::from("a");let v=view(&s);s.clear();println!("{v}");}',
    "shared_direct": 'fn main(){let mut s=String::from("a");let v=s.as_str();s.clear();println!("{v}");}',
    "moved_some": 'fn main(){let s=Some(String::from("a"));if let Some(_val)=s {} println!("{s:?}");}',
    "missing_unsafe_impl": "unsafe trait T {} impl T for i32 {} fn main(){}",
    "unsafe_safe_impl": "trait T {} unsafe impl T for i32 {} fn main(){}",
    "wrong_default": "trait T<A=Self> { fn f(a:A); } impl T for i32 { fn f(a:bool) {} } fn main(){}",
    "duplicate_default": "trait T<A=Self> {} impl T for i32 {} impl T<i32> for i32 {} fn main(){}",
    "bad_receiver": "trait T { fn a(self: i32); } fn main() {}",
    "unknown_associated_owner": "trait T { fn a()->i32; } impl T for i32 { fn a()->i32{1} } fn main(){let a=T::a();}",
    "const_argument_with_ambiguous_namespace": (
        "type N = u8; const N: u64 = 2; struct Stamp<const V: u64> { value: u64 } "
        "fn main() { let _ = Stamp::<N> { value: 0 }; }"
    ),
    "unsafe_function": "unsafe fn danger() {} fn main(){danger();}",
    "unsafe_raw": "fn main(){let n = 2; let r = &raw const n; let x = *r;}",
    "raw_modify": "fn main(){let n = 2; let r = &raw const n; unsafe{ *r = 3; }}",
    "moved_concat": 'fn main(){let x=String::from("a"); let y=x+"b"; println!("{x}{y}");}',
    "unknown_enum_arg": "enum Pick<A,B>{A(A), B(B)} fn main(){ let x = Pick::A(1i32); }",
    "conflicting_enum_arg": "enum Pair<T>{Both(T,T)} fn main(){ let x = Pair::Both(3i32, true); }",
    "raw_self": "fn main(){ let r#self = 1; }",
    "missing_main": "fn other() {}",
    "missing_semicolon": "fn main() { let x = 1 let y = x; }",
    "open_comment": "fn main() {} /* unfinished",
    "open_string": 'fn main() { println!("missing); }',
    "immutable": "fn main() { let x = 0; x = 1; }",
    "out_of_scope": "fn main() { { let x = 0; } let y = x; }",
    "unknown_function": "fn main() { missing(); }",
    "duplicate_function": "fn f() {} fn f() {} fn main() {}",
    "arity": "fn f(x: i32) {} fn main() { f(); }",
    "argument": "fn f(x: i32) {} fn main() { f(false); }",
    "return_type": "fn f() -> bool { 1 } fn main() {}",
    "annotation": "fn main() { let x: i32 = true; }",
    "condition": "fn main() { if 1 {} }",
    "branches": "fn main() { let x = if true { 1 } else { false }; }",
    "operator": "fn main() { let x = true + 2; }",
    "break_outside_loop": "fn main() { break; }",
    "missing_argument": 'fn main() { println!("{}"); }',
    "invalid_format": 'fn main() { println!("{"); }',
    "enum_payload": "enum E { Item(i32) } fn main() { let x = E::Item(false); }",
    "nonexhaustive": "enum E { A, B } fn main() { match E::A { E::A => () } }",
    "missing_field": "struct P { x: i32, y: i32 } fn main() { let p = P { x: 2 }; }",
    "borrow_immutable": "fn f(x: &mut i32) {} fn main() { let n = 1; f(&mut n); }",
    "double_borrow": (
        "fn f(x: &mut i32, y: &mut i32) {} "
        "fn main() { let mut n = 1; f(&mut n, &mut n); }"
    ),
    "array_size": "fn main() { let a: [i32; 2] = [1, 2, 3]; }",
    "escaping_local": "fn f<'a>() { let x = 1; let y: &'a i32 = &x; } fn main() {}",
    "wrong_index": "fn main() { let a = [1, 2]; let b = a[1i32]; }",
    "vector_type": "fn main() { let mut v = vec![1, 2]; v.push(false); }",
    "immutable_string": 'fn main() { let s = String::from("x"); s.push_str("y"); }',
    "moved_string": 'fn main() { let s = String::from("x"); let t = s; println!("{s}"); }',
    "moved_vector": (
        "fn main() { let mut a = vec![1]; let b = vec![2]; "
        'a = b; println!("{}", b[0]); }'
    ),
    "unused_format_arg": 'fn main() { let s = format!("test", 4); }',
    "invalid_digit": "fn main() { let x = 0b12; }",
    "duplicate_method": "struct S; impl S { fn f() {} fn f() {} } fn main() {}",
    "mismatched_trait": (
        "struct S; trait A { fn n(&self) -> i32; } "
        "impl A for S { fn n(&self) -> bool { true } } fn main() {}"
    ),
    "bad_self": "struct S; impl S { fn f(&mut self) {} } fn main() { let s = S; s.f(); }",
    "type_parameter": "fn pair<T>(a:T,b:T) {} fn main(){ pair(1,false); }",
    "tuple_pattern": "fn main(){let (x,y)=(1,2,3);}",
    "tuple_index": "fn main(){ let x=(1, 2); let y=x.2; }",
    "bad_option": "fn main(){ let x:Option<bool> = Some(2); }",
    "bad_result": "fn main(){ let x:Result<bool,u8> = Err(false); }",
    "invalid_question": "fn main(){ let n = Some(1)?; }",
    "bad_character": "fn main(){let x = 'abc';}",
    "immutable_iter": "fn main(){let v=vec![1,2];for x in v.iter_mut(){ *x *= 2; }}",
    "array_bounds_type": "fn main(){ let v=[1,2]; let i=1u64; let x=v[i]; }",
    "mut_alias_overlap": "fn main(){let mut n=1;let b=&mut n;n+=1;*b+=1;}",
    "closure_wrong_arg": "fn main(){let f=|x:i32| x*2;f(false);}",
    "closure_wrong_arity": "fn main(){let f=|x:i32| x*2;f(1,2);}",
    "generic_conflict": "struct Pair<T>(T,T);fn main(){let p=Pair(4,true);}",
    "private_function": "mod a {fn private(){}} fn main(){a::private();}",
    "invalid_slice": "fn main(){let x=[1,2,3];let y=&x[1u32..];}",
    "immutable_cursor": "fn main(){let v=[1,2];let it=v.iter();it.next();}",
    "bad_macro": "macro_rules! num { ($e:expr) => { $e } } fn main(){num!();}",
    "stored_wrong_type": "fn main(){let f=|x| x;f(1);f(false);}",
    "post_drop": "fn main(){let v=vec![1];drop(v);println!(\"{:?}\",v);}",
    "bad_pointer": "fn main(){let raw:*const u8=&5;let bad=*raw;}",
    "duplicate_array_rest": "fn main(){match [1,2,3] { [.., ..] => () }}",
    "short_array_pattern": "fn main(){match [1,2,3] { [x,y] => () }}",
    "private_field": "mod m{pub struct S{n:i32}} fn main(){let s=m::S{n:2};}",
    "private_access": "mod m{pub struct S{n:i32} pub fn new()->S{S{n:0}}} fn main(){let n=m::new().n;}",
    "bad_label": "fn main(){loop{break 'missing;}}",
    "used_after_drop": "struct A;impl Drop for A{fn drop(&mut self){}}fn main(){let a=A;drop(a);drop(a);}",
    "literal_range": "fn main() { let x = 256u8; }",
}

# Passing a parameter keeps these runtime checks out of rustc's constant evaluator.
OVERFLOW = {
    "add": ("x + 1", "2147483647"),
    "subtract": ("x - 2", "-2147483647"),
    "multiply": ("x * x", "50000"),
}


def cases(directory):
    for name, expected in PASS.items():
        yield HERE / "pass" / (name + ".rs"), "pass", expected
    for name, source in REJECT.items():
        path = directory / (name + ".rs")
        path.write_text(source + "\n")
        yield path, "reject", None
    for name, (expr, arg) in OVERFLOW.items():
        path = directory / ("overflow_" + name + ".rs")
        path.write_text(
            f"fn f(x: i32) -> i32 {{ {expr} }}\n"
            f'fn main() {{ println!("{{}}", f({arg})); }}\n'
        )
        yield path, "overflow", None


def invoke(*args, outcome="success", expected=None, cwd=None):
    result = subprocess.run(args, capture_output=True, timeout=60, cwd=cwd)
    status = result.returncode
    if outcome == "reject":
        ok = status > 0 and result.stderr.strip()
    elif outcome == "overflow":
        ok = status != 0 and b"overflow" in result.stderr.lower()
    else:
        ok = status == 0
    if not ok or (expected is not None and result.stdout != expected.encode()):
        raise AssertionError(
            f"{' '.join(map(str, args))}\nexpected {outcome}, stdout {expected!r}\n"
            f"exit {status}, stdout {result.stdout!r}, stderr {result.stderr!r}"
        )
    return result.stdout


def check_emission(path, directory, outcome, expected):
    # The bare CLI writes beside its input. Only exercise that on disposable copies.
    source = directory / path.name
    if source != path:
        shutil.copyfile(path, source)
    output = source.with_suffix(".blood")
    invoke(TETANUS, source)
    code = output.read_text()
    if not code.startswith("// Generated by Tetanus") or "pub fn main()" not in code:
        raise AssertionError(f"missing generated Blood entry point in {output.name}")
    invoke(TETANUS, "emit", source, expected=code)
    manifest = path.with_suffix(".package.blood")
    if manifest.is_file():
        # Independent Blood builds of FFI fixtures need an explicit grant.
        package = directory / (path.stem + "-package")
        package.mkdir()
        shutil.copyfile(manifest, package / "package.blood")
        shutil.copyfile(output, package / "main.blood")
        blood = Path(shutil.which(BLOOD) or BLOOD).resolve()
        invoke(blood, "run", "--offline", cwd=package, outcome=outcome, expected=expected)
    else:
        invoke(BLOOD, "run", "--offline", output, outcome=outcome, expected=expected)


def check_cli(directory):
    source = directory / "own file.rs"
    original = 'fn main() { println!("intact"); }\n'
    source.write_text(original)
    neighboring = source.with_suffix(".blood")
    neighboring.write_text("// handwritten\n")
    invoke(TETANUS, source, outcome="reject")
    alias = directory / "link.blood"
    alias.symlink_to(source)
    for dest in (source, alias):
        invoke(TETANUS, "compile", source, "-o", dest, outcome="reject")
    invoke(TETANUS, "build", source, "-o", source, outcome="reject")
    if source.read_text() != original or not alias.is_symlink():
        raise AssertionError("clobbered the input or a symlink")
    explicit = directory / "my output.blood"
    invoke(TETANUS, "compile", source, "-o", explicit)
    invoke(TETANUS, source, "-o", "-", expected=explicit.read_text())
    if neighboring.read_text() != "// handwritten\n":
        raise AssertionError("clobbered unrelated Blood source")
    child = directory / "child.rs"
    original_child = "pub fn compute()->i32 { 3 }\n"
    child.write_text(original_child)
    source.write_text("mod child; fn main(){assert_eq!(child::compute(), 3);}\n")
    hardlink = directory / "child-copy.blood"
    os.link(child, hardlink)
    for destination in (child, hardlink):
        invoke(TETANUS, "compile", source, "-o", destination, outcome="reject")
    if child.read_text() != original_child:
        raise AssertionError("clobbered imported module")
    source.write_text("fn main() { let x = ; }\n")
    before = explicit.read_bytes()
    invoke(TETANUS, source, "-o", explicit, outcome="reject")
    if explicit.read_bytes() != before:
        raise AssertionError("failed translation modified the destination")


def check_store(directory):
    # The same store sees multiple source identities, a failed edit and a revert.
    store = directory / "test store"
    saved = os.environ.get("TETANUS_STORE")
    os.environ["TETANUS_STORE"] = str(store)
    try:
        binary = directory / "store-test"
        src = directory / "edited.rs"
        for path, result in ((src, 1), (src, 2), (directory / "different.rs", 3), (src, 1)):
            path.write_text(f'fn main() {{ println!("{result}"); }}\n')
            invoke(TETANUS, "check", path)
            invoke(TETANUS, "build", path, "-o", binary)
            invoke(binary, expected=f"{result}\n")
            invoke(TETANUS, "run", path, expected=f"{result}\n")
        if not any(f.is_file() for f in store.rglob("*")):
            raise AssertionError("empty persistent store")
        src.write_text(REJECT["nonexhaustive"])
        invoke(TETANUS, "check", src, outcome="reject")
        src.write_text('fn main(){println!("after");}')
        invoke(TETANUS, "build", src, "-o", binary)
        invoke(binary, expected="after\n")
    finally:
        if saved is None:
            os.environ.pop("TETANUS_STORE", None)
        else:
            os.environ["TETANUS_STORE"] = saved


def check(path, outcome, expected, directory, options):
    if options.rustc or options.reference_only:
        reference = directory / (path.stem + "-reference")
        rust = ["rustc", "--edition=2021", "-C", "overflow-checks=yes", path, "-o", reference]
        if outcome == "reject":
            invoke(*rust, "--emit=metadata", outcome="reject")
        else:
            invoke(*rust)
            invoke(reference, outcome=outcome, expected=expected)
    if options.reference_only:
        return
    if outcome == "reject":
        invoke(TETANUS, "check", path, outcome="reject")
        return
    check_emission(path, directory, outcome, expected)
    executable = directory / (path.stem + "-compiled")
    invoke(TETANUS, "check", path)
    invoke(TETANUS, "build", path, "-o", executable)
    invoke(executable, outcome=outcome, expected=expected)
    invoke(TETANUS, "run", path, outcome=outcome, expected=expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--rustc", action="store_true", help="also verify cases with rustc")
    mode.add_argument("--reference-only", action="store_true", help="verify fixtures with rustc alone")
    options = parser.parse_args()
    failed = 0
    total = len(PASS) + len(REJECT) + len(OVERFLOW)
    with tempfile.TemporaryDirectory(prefix="tetanus tests ") as tmp:
        directory = Path(tmp)
        if not options.reference_only:
            total += 2
            try:
                check_store(directory)
            except (AssertionError, OSError, subprocess.TimeoutExpired) as error:
                print(f"FAIL incremental store\n{error}")
                failed += 1
            try:
                check_cli(directory)
            except (AssertionError, OSError, subprocess.TimeoutExpired) as error:
                print(f"FAIL output safety\n{error}")
                failed += 1
        for path, outcome, expected in cases(directory):
            try:
                check(path, outcome, expected, directory, options)
            except (AssertionError, OSError, subprocess.TimeoutExpired) as error:
                print(f"FAIL {path.name}\n{error}")
                failed += 1
    target = "rustc" if options.reference_only else "Tetanus"
    if options.rustc:
        target += " and rustc"
    print(f"{total - failed}/{total} compatibility cases passed ({target})")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
