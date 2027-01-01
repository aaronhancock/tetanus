"""Paired local regressions for compiler changes found by the upstream probe."""

import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SLOT = "struct Slot<'r>{value:&'r i32} "
ITEM = "struct Item(i32); "
LEASE = "struct Lease<'a>(&'a i32); "

DROP = ("struct Guard { value: String, n: i32 } "
        "impl Drop for Guard {fn drop(&mut self){}} ")
OUTPUT = ("struct Wrap<T>(T); trait Like{type Output;} "
          "impl<T> Like for Wrap<T>{type Output=T;} trait Family{type Item;} ")
WIDTH = ("trait Width: Copy { const N: usize; } impl Width for u8 { const N: usize = 5; } "
         "const fn width<T: Width>(_: T) -> usize { <T as Width>::N } ")

CALL_INPUT = ("trait Source<'a>{type Input;} "
              "impl<F: Fn(u32)> Source<'_> for F {type Input=u32;} ")
CALL_SUPER = (CALL_INPUT + "trait Action: for<'a> Source<'a> + for<'a> Fn(<Self as Source<'a>>::Input) {} "
              "impl<T> Action for T where T: for<'a> Fn(<Self as Source<'a>>::Input) + for<'a> Source<'a> {} ")

VALID = {
    "projected_inferred": (CALL_SUPER + "fn needs(_: impl Action){} fn f(){needs(|_| {});}"),
    "reverse_lifetimes": ("fn seq<'a,'b>(v:Vec<(&'a u32,&'b u32)>) -> "
                          "impl DoubleEndedIterator<Item=(&'a u32,&'b u32)> {v.into_iter()}"),
    "boxed_invariant_same": (
        "struct P<'a>(Box<dyn FnOnce(&mut &'a isize)+'static>);"
        "fn convert<'b>(x:P<'b>)->P<'b>{let y=x;y}"),
    "slice_alternatives": (
        "#![deny(unreachable_patterns)] fn f(s:&[bool]){match s {[true,..] => (),[..,true] => (),"
        "[false] if s[0] => (),[false] => (),_ => ()}}"),
    "type_case": ("#![deny(non_camel_case_types)] struct _Version1_2; #[allow(non_camel_case_types)] "
                  "struct lower_name; #[repr(C)] struct c_type { field:u8 }"),
    "static_supertrait": ("trait Q: 'static {} trait Child: Q {} struct X<T>(T); "
                          "impl<T: Child> Q for X<T> {} impl Q for &'static i32 {}"),
    "sized_associated": "trait Tr {type Item where Self:Sized;} fn f(_: &dyn Tr){}",
    "cell_equal_regions": (
        "use std::cell::Cell; fn hide<'a:'b,'b:'a>(x:Cell<&'a u8>)->impl Sized + 'b {x}"),
    "discard_cell_parameter": (
        "struct State<'a>(std::cell::Cell<(&'a u8, &'a u8)>); "
        "fn consume<T>(_: T) {} fn verify<'a>() { |s: State<'a>| consume(s); }"),
    "copy_update": DROP + "fn copy(g:Guard){let _x=Guard{value:String::new(),..g};}",
    "opaque_wrap": OUTPUT + "fn wrap<T:Family>(x:T::Item)->impl Like<Output=T::Item>{Wrap(x)}",
    "module_mut_ref": ("mod m { pub struct Key(i32); "
                       "pub fn read<'a>(x:&'a mut Key)->i32{x.0} }"),
    "projected_marker": ("use std::marker::PhantomData; trait Family{type Item;} "
                         "struct Marker<T:Family>(PhantomData<T::Item>);"),
    "generic_hash": ("use std::hash::{Hash,Hasher}; struct Key<T>(T); "
                     "impl<T:Hash> Hash for Key<T> {fn hash<H:Hasher>(&self,h:&mut H){self.0.hash(h)}} "
                     "fn need<T:Hash>(_:T){} fn check(){need(Key(1i32));}"),
    "marker_variance": ("use std::marker::PhantomData; struct P<'a>(PhantomData<&'a ()>); "
                        "struct F<'a>(PhantomData<fn(&'a ())>); "
                        "fn shorten<'a, 'b: 'a>(p:P<'b>)->P<'a>{p} "
                        "fn widen<'a, 'b: 'a>(p:F<'a>)->F<'b>{p}"),
    "marker_path": ("use std::marker; struct Tag<T>(marker::PhantomData<T>); "
                    "fn make()->Tag<u8> { Tag(marker::PhantomData::<u8>) }"),
    "phantom_clone": ("use std::marker::PhantomData; struct Data; "
                      "#[derive(Clone)] struct Tag(PhantomData<Data>);"),
    "async_bound": ("trait A {async fn run<'a,F:FnOnce(&'a i32)>(&'a self, f:F);}"
                    "impl A for i32 {async fn run<'b,F:FnOnce(&'b i32)>(&'b self, f:F){f(self)}}"),
    "local_trait": "fn go(){trait T { async fn next(&mut self) where Self: Unpin; }}",
    "static_move": ("fn call<F:FnOnce()+'static>(f:F){f()} "
                    "fn go(){let n=3; call(move || println!(\"{}\",n));}"),
    "static_no_capture": "fn call<F>(f:F) where F:FnOnce()+'static {f()} fn go(){call(|| {});}",
    "used_impl": ("struct Item<T>(T); impl<T> Item<T> {}"),
    "unit_pattern": "fn unit((): (), x:i32) -> i32 { x } fn invoke() -> i32 { unit((), 17) }",
    "explicit_path": LEASE + "async fn read(x:Lease<'_>){} fn ordinary(x:Lease){}",
    "bounds_first": "fn id<'r, T>(n:&'r T)->&'r T{n}",
    "copy_pattern": "fn inspect(n:&Option<i32>){ match n { &Some(k) => (), &None => () } }",
    "read_index": ITEM + "fn read(v:[Item;2])->i32{v[1].0}",
    "read_copy": "#[derive(Clone, Copy)] " + ITEM + "fn read(v:[Item;2])->Item{v[1]}",
    "field_same": SLOT + "fn set<'a>(mut s:Slot<'a>, x:&'a i32){s.value=x;}",
    "field_outlives": SLOT + "fn set<'a,'b:'a>(mut s:Slot<'a>, x:&'b i32){s.value=x;}",
    "field_literal": SLOT + "fn set(mut s:Slot){s.value=&3;}",
    "return_bound": SLOT + "fn trim<'a:'b,'b>(s:Slot<'a>)->Slot<'b>{s}",
    "field_static": SLOT + "fn set<'r>(mut s:Slot<'r>, x:&'static i32){s.value=x;}",
}
MOVED = "struct S; impl Drop for S { fn drop(&mut self) {} } fn f(b:bool){ let mut g=S; "

CALLBACK = "struct S; impl S { fn call(&self, f:fn(i32)->i32)->i32 { f(5) } } "

DROP_PAIR = ("struct Tag(i32); impl Drop for Tag {fn drop(&mut self){}} struct Pair(Tag,Tag); "
             "fn f(){let pair=Pair(Tag(1),Tag(2));let c=||{let t=pair.1;};c();")

PROJECTED_DEBUG = """
trait Source { type Item<'a>; }
struct Input;
impl Source for Input { type Item<'a> = u32; }
struct Wrapper<T>(T);
trait Read { fn read(&self) -> u32; }
impl<T: Source> Read for Wrapper<T> where for<'a> T::Item<'a>: std::fmt::Debug {
    fn read(&self) -> u32 { 42 }
}
"""

BORROWED_WRAPPER = "fn wrap(p:&mut impl FnMut()->i32)->impl FnMut()->i32 + '_ { move || p() } "

SLICE_FIELD = ("struct Window<'a>{data:&'a mut [i32]} "
               "fn first<'a>(w:&'a Window<'a>)->&'a i32{&w.data[0]} "
               "fn bad(){let mut a=[1,2];let w=Window{data:&mut a};")

INVALID = {
    "reborrow_capture_requires_fnmut": (
        "struct Value(i32);fn accept(_:impl Fn()){}"
        "fn f(){let mut v=Value(1);let r=&mut v;accept(|| drop::<&mut Value>(r));}",
        "reborrow requires a mutable closure",
    ),
    "inferred_drop_moves_mutable_capture": (
        "struct Value(i32);fn accept(_:impl FnMut()){}"
        "fn f(){let mut v=Value(1);let r=&mut v;accept(|| drop::<_>(r));}",
        "reusable callback cannot move a captured value",
    ),
    "use_after_dropping_mutable_reference": (
        "fn f(){let mut value=1;let reference=&mut value;drop(reference);*reference=2;}",
        "use after drop",
    ),
    "typed_drop_static_input": (
        "fn f(x:&mut i32){drop::<&'static mut i32>(x);}",
        "does not live long enough",
    ),
    "typed_drop_wrong_type": (
        'fn f(){std::mem::drop::<i32>("bad");}',
        "expected i32",
    ),
    "projected_return_wrong_input": (
        "struct V(i32); fn pick<'a,'b>(a:&'a (V,i32),b:&'b (V,i32))->&'a V{&b.0}",
        "does not live long enough",
    ),
    "projected_array_wrong_extent": (
        "struct V(i32); fn needs(_: &[V;3]){}"
        "fn f(v:&[V;4]){let [_,rest @ ..,_]=v; needs(rest);}",
        "expected &[V; 3]",
    ),
    "shared_whole_alias_stays_live": (
        "struct V(i32); fn f(){let mut v=V(1);let ref a @ ref b=v;"
        "drop(a);v.0=7;println!(\"{}\",b.0);}",
        "assignment requires a mutable binding",
    ),
    "shared_whole_temporary_escape": (
        "struct V(i32); fn make()->V{V(1)}"
        "fn f(){let r={let ref a @ ref b=make();b};println!(\"{}\",r.0);}",
        "borrow escapes a local binding",
    ),
    "shared_whole_reference_slot_escape": (
        "fn f<'a>(input:&'a i32)->&'a &'a i32 {let ref a @ &ref b = input; a}",
        "does not live long enough",
    ),
    "shared_whole_nested_move": (
        "struct V(i32); fn f(ref all @ (first, _): (V,[V;2])) {}",
        "cannot move a borrowed pattern field",
    ),
    "shared_whole_mutable_rest": (
        "struct V(i32); fn f(ref all @ (ref first,[ref mut rest @ ..]): (V,[V;2])) {}",
        "ref mut requires a writable array or slice place",
    ),
    "unconstrained_imported_variant": (
        "enum E<A,B>{L(A),R(B)} use self::E::*; fn f(){match L(3){L(_)|R(_)=>()}}",
        "cannot infer enum parameter",
    ),
    "unconstrained_nested_variant": (
        "enum E<A,B>{L(A),R(B)} use self::E::*; "
        "fn f(){match R(&L(&3)){L(L(&a))|L(R(&a))|R(L(&a))=>{let _=a;},_=>()}}",
        "cannot infer enum parameter",
    ),
    "incompatible_imported_patterns": (
        "enum E<A,B>{L(A),R(B)} use self::E::*; fn f(){match L::<i32,u32>(3){L(a)|R(a)=>{let _=a;}}}",
        "or-pattern bindings must have the same",
    ),
    "alternative_moves_borrowed_payload": (
        "fn f(){match Ok(String::from(\"x\")){Ok(ref a @ b)|Err(b @ ref a)=>{let _=&a;drop(b);}}}",
        "cannot move both",
    ),
    "whole_shared_reference_escape": (
        "fn f<'a>(_: &'a i32) -> &'a (i32,i32) { let local=(1,2); let a @ &(x,y)=&local; a }",
        "borrow escapes a local binding",
    ),
    "explicit_record_pattern_move": ("""
struct Tuple<T>(T);
fn bad() {
    let pair = Tuple(String::from("x"));
    let Tuple::<String>(value) = pair;
    println!("{}", value);
    println!("{}", pair.0);
}
""", "use of moved field"),
    "default_import_type_collision": ("""
use std::default::Default;
trait Default {}
""", "duplicate type name 'Default'"),
    "explicit_record_pattern_mismatch": ("""
struct Tuple<T>(T);
fn bad() { let input = Tuple(2u16); let Tuple::<u8>(_) = input; }
""", "expected Tuple<u8>"),
    "explicit_record_pattern_arity": ("""
struct Tuple<T>(T);
fn bad() { let Tuple::<u8, u16>(_) = Tuple(2u8); }
""", "wrong type argument count in record pattern"),
    "callable_constant_field_evaluated": (
        'struct R { n:u32, cb:fn(i32)->i32 } const VALUE:R=R{n:100/(5-5),cb:|n|n+1}; '
        'fn exercise(){println!("{}",VALUE.n);}', "division by zero",
    ),
    "parent_path_escapes": (
        "use std::path::Path; fn f()->Option<&'static Path>{ let s=String::from(\"a/b\"); Path::new(&s).parent() }",
        "does not live long enough",
    ),
    "parent_path_owner_mutated": (
        'use std::path::Path; fn exercise(){let mut s=String::from("a/b");let p=Path::new(&s).parent();'
        's.push_str("/c");println!("{:?}",p.unwrap().display());}', "requires a mutable binding",
    ),
    "operator_item_pointer_mismatch": (
        "fn run(){let _: fn(i32,u32)->i32 = std::ops::Add::add;}",
        "primitive operator item requires matching scalar operands and result",
    ),
    "discard_malformed_expression": (
        "macro_rules! erase {($x:expr)=>{}} fn exercise(){erase!(async || {let a = });}",
        "discarding macro arguments without parsing",
    ),
    "discard_malformed_repeat": (
        "macro_rules! erase {($($x:expr),*)=>{}} fn exercise(){erase!(42, move { 1 });}",
        "discarding macro arguments without parsing",
    ),
    "ctor_identity": ('enum E { A(i32), B(i32) } fn f() { let mut make=E::A; make=E::B; }', "expected"),
    "ctor_moved": ('enum E { A(String) } fn f(s:String) { let make=E::A; let _v=make(s); println!("{}",s); }', "moved"),
    "ctor_arg": ('enum E { A(i32) } fn f() { let make=E::A; let _v=make(true); }', "expected i32"),
    "boxed_output_conflict": ("""
fn apply<F:Fn(i32)->i32, G: Fn(Box<F>)->i32>(g:G, f:Box<F>)->i32 {g(f)}
fn bad() {
   let n = apply(|f| (*f)(4), Box::new(|x| true));
   println!("{}",n);
}
""", "expected i32, found bool"),
    "consume_second_twice": ("""
fn both<F:FnOnce(), G:FnOnce()>(f:F,g:G){f();g();g();}
fn bad(){both(||{},||{});}
""", "FnOnce parameter has already been consumed"),
    "second_input_conflict": ("""
fn apply<F:Fn(i32)->i32,G:Fn(bool)->bool>(f:F,g:G) { f(1);g(false); }
fn bad(){apply(|x|x, |x:i32|x>0);}
""", "expected i32, found bool"),
    "overlapping_callbacks": ("""
fn pair<A: FnOnce(), B: FnOnce()>(a:A,b:B) { a(); b(); }
fn bad(){let mut x = 1; pair(|| x += 1, || x += 2);}
""", "conflicting callback captures"),
    "callback_output_conflict": ("""
fn both<F:Fn()->T,G:Fn()->T,T>(f:F,g:G)->(T,T){(f(),g())}
fn bad(){let _ = both(|| 42i32, || false);}
""", "expected i32, found bool"),
    "nested_annotation": ("""
fn bad(){let ((x,y),z): (_,bool) = ((1,2),3u8);}
""", "expected (_, bool)"),
    "byte_pattern_length": ("""
fn load<T>() -> Option<T> { None }
fn bad(){if let Some(t)=load(){match &t {b"hi"=>{}, b"abc"=>{}, _=>{}}}}
""", "expected &[u8; 2]"),
    "pair_single_gap": ("""
fn gap(x:i8,y:i8)->i32 {
    match (x,y) {
        (..0,_) | (1..,_) => 0,
        (0,..0) | (0,1..) => 1,
    }
}
""", "integer pair match is not exhaustive"),
    "pair_guard_gap": ("""
fn gap(x:u8,y:u8,ok:bool)->i32 {
    match (x,y) {
        (0..=10,_) if ok => 1,
        (11..,_) => 2,
    }
}
""", "integer pair match is not exhaustive"),
    "slice_duplicate": ("""
fn get(x:&[Option<i32>])->i32 {match x { [Some(n), Some(n)] => *n, _=>0 }}
""", "duplicate array binding"),
    "slice_escape": ("""
fn leak()->&'static i32 {
    let data=[Some(4)];
    let view:&[Option<i32>]=&data;
    match view { [Some(n)]=>n, _=>&0 }
}
""", "borrow escapes a local binding"),
    "enum_const_equality": ("""
enum E { N(u8) }
impl E { const ZERO: Self = Self::N(0); }
fn classify(x:E) -> bool { match x { E::ZERO => true, _ => false } }
""", "requires derived PartialEq"),
    "unused_associated_const": ("""
#![deny(dead_code)]
pub enum A { Empty }
pub enum B { Empty }
impl A { const LIMIT:u8 = 4; }
impl B { const LIMIT:u8 = 5; }
pub fn limit() -> u8 { A::LIMIT }
""", "unused item 'B::LIMIT'"),
    "opaque_private_method": ("""
trait Public { fn again(self) -> Self; }
trait Other { fn secret(&self); }
struct A;
impl Public for A { fn again(self) -> Self { self } }
impl Other for A { fn secret(&self) {} }
fn produce() -> impl Public { A }
fn bad() { produce().again().secret(); }
""", "unsupported method 'secret'"),
    "opaque_ambiguous_method": ("""
trait Left { fn read(&self); }
trait Right { fn read(&self); }
struct A;
impl Left for A { fn read(&self) {} }
impl Right for A { fn read(&self) {} }
fn produce() -> impl Left + Right { A }
fn bad() { produce().read(); }
""", "ambiguous method 'read'"),
    "item_late": ("fn get<'a>(v:&'a i32)->i32{*v} fn bad(){let f=get::<'static>;}",
                  "cannot specify late-bound lifetimes"),
    "item_static": ("fn get<'a:'a>(v:&'a i32)->i32{*v} "
                    "fn bad(){let f=get::<'static>;let g=f;let x=4;g(&x);}",
                    "borrowed value does not live long enough"),
    "item_outlives": ("fn tag<'a:'b,'b>(){} fn bad<'x>(){let _=tag::<'x,'static>;}",
                      "function item lifetime bound"),
    "item_count": ("fn tag<'a:'a,'b:'b>(){} fn bad(){let f=tag::<'static>;}",
                   "wrong number of function lifetime arguments"),
    "opaque_constructor_capture": (
        "struct Inv<'a>(*mut &'a i32);"
        "fn make<'a>()->impl Sized+use<>{Inv::<'a>(std::ptr::null_mut())}",
        "hidden invariant type captures an unlisted lifetime"),
    "record_array_loan": (
        "struct U;fn bad(){let arr=[U,U];let [ref a,..]=arr;let [b,..]=arr;drop(a);}",
        "overlapping array pattern borrows"),
    "record_array_missing": (
        "struct Point{x:i32,y:i32}fn bad(){let xs=[Point{x:1,y:2}];let [Point{x}]=xs;}",
        "incomplete struct pattern"),
    "tuple_rest_moved": (
        "struct U;fn bad(){let tup=(U,U);let (a,..)=tup;let (b,..)=tup;}", "use of moved field"),
    "tuple_rest_loan": (
        "struct U;fn bad(){let tup=(U,U);let (ref a,..)=tup;let (b,..)=tup;drop(a);}",
        "cannot move a borrowed tuple field"),
    "array_capture_once": (
        'fn bad(){let x=[String::from("a"),String::from("b")];let f=||{let [a,b @ ..]=x;};f();f();}',
        "closure has already been consumed"),
    "array_capture_exclusive": (
        'fn bad(){let mut x=[String::from("a")];let mut f=||{let [ref mut a]=x;};println!("{}",x[0]);f();}',
        "closure holds an exclusive borrow"),
    "slice_capture_immutable": (
        "fn bad(x:&mut [String]){let f=||{if let [a,b @ ..]=x{std::mem::swap(a,&mut b[0]);}};f();}",
        "slice pattern requires a mutable closure"),
    "slice_field_shared": (SLICE_FIELD + "let r=first(&w);w.data[0]+=1;let x=*r;}",
                           "assignment requires a mutable binding"),
    "slice_field_indexed": (SLICE_FIELD + "let r=&w.data[0];w.data[1]=3;let x=*r;}",
                            "assignment requires a mutable binding"),
    "slice_field_owner": (SLICE_FIELD + "let x=a[0];w.data[0]+=x;}", "exclusively borrowed"),
    "clone_exclusive_field": (
        "#[derive(Clone)] struct Wrap<'a,T>{p:&'a mut T}", "mutable references do not implement Clone"),
    "invariant_record_field": (
        "struct Item<'a>{x:&'a str} struct Wrap<'a>{p:&'a mut Item<'a>} "
        "fn bad<'a>(p:&'a mut Item<'static>)->Wrap<'a>{Wrap{p}}", "invariant record lifetime"),
    "exclusive_record_read": (
        "struct Point{x:i32} struct Wrap<'a>{p:&'a mut Point} "
        "fn bad(){let mut a=Point{x:1};let w=Wrap{p:&mut a};let x=a.x;w.p.x+=x;}",
        "while exclusively borrowed"),
    "frozen_record_write": (
        "struct Point{x:i32} struct Wrap<'a>{p:&'a mut Point} "
        "fn bad(w:&Wrap){w.p.x+=1;}", "assignment requires a mutable binding"),
    "wrapper_exclusive": (BORROWED_WRAPPER + "fn bad(){let mut cb=||2;let mut w=wrap(&mut cb);cb();w();}",
                          "closure holds an exclusive borrow"),
    "wrapper_temporary": (BORROWED_WRAPPER + "fn bad(){let mut w=wrap(&mut ||2);w();}",
                          "temporary callback dropped while borrowed"),
    "wrapper_immutable": (BORROWED_WRAPPER + "fn bad(){let cb=||2;let mut w=wrap(&mut cb);w();}",
                          "cannot mutably borrow an immutable closure"),
    "wrapper_capture": (BORROWED_WRAPPER.replace(" + '_", "") + "fn bad(){wrap(&mut ||2);}",
                        "must capture the input lifetime"),
    "mutable_slot_write": ("fn set<'a>(x:&'a mut &'static i32, val:&i32)->&'a mut &'static i32{*x=val;x}",
                           "borrowed value does not live long enough"),
    "returned_slot_write": ("fn same<'a>(x:&'a mut &'static i32)->&'a mut &'static i32{x} static N:i32=6;"
                            "fn bad(){let mut v:&'static i32=&N;let a=4;*same(&mut v)=&a;}",
                            "borrowed value does not live long enough"),
    "mutable_inner_lifetime": ("fn bad<'a,'b>(x:&'a mut &'static i32)->&'a mut &'b i32{x}",
                               "mutable return requires invariant inner lifetimes"),
    "static_inner_forward": ("fn needs(x:&mut &'static i32){} fn bad<'a>(x:&mut &'a i32){needs(x);}",
                             "cannot establish static lifetime of inner reference"),
    "static_inner_local": ("fn needs(x:&mut &'static i32){} fn bad(){let n=4;let mut a=&n;needs(&mut a);}",
                           "borrowed value does not live long enough"),
    "mutable_return_live": ("fn same<T>(x:&mut T)->&mut T{x} fn bad(){let mut n=4;let v=same(&mut n);"
                            "let w=same(v);n=0;*w+=7;}", "exclusively borrowed"),
    "missing_projected_debug": (PROJECTED_DEBUG.replace("= u32;", "= Input;") +
                                "fn test(){Wrapper(Input).read();}", "unsupported method 'read'"),
    "empty_unknown_subject": ("fn f() where Missing: {}", "unsupported type 'Missing'"),
    "qualified_error_bound": ("fn need<E: std::error::Error>(_: E) {} fn test(){ need(42u8); }",
                              "unsatisfied bound 'u8: Error'"),
    "unpolled_type": ("fn invoke<T>(f: impl Fn() -> T){f();} fn test(){invoke(async || {let y:u8=true;});}",
                      "expected u8, found bool"),
    "unpolled_mut": ("fn invoke<T>(mut f: impl FnMut() -> T){f();} fn test(){let mut y=0;invoke(async || {y+=1;});}",
                     "async callback lends a mutable capture"),
    "track_caller_struct": ("#[track_caller] struct Bad;", "track_caller requires a Rust function"),
    "projected_wrong_input": (CALL_SUPER + "fn needs(_: impl Action){} fn f(){needs(|_:u16| {});}",
                              "no matching associated type"),
    "projected_wrong_literal": (CALL_SUPER + "fn needs(f: impl Action){f(1);}",
                                "literal requires an associated type equality"),
    "projected_mutable": (CALL_SUPER + "fn needs<F: Action>(f:F, x:<F as Source<'static>>::Input){f(x);}"
                          "fn g(){let mut n=0u32; needs(|v| {n+=v;},1u32);}",
                          "assignment requires a mutable binding"),
    "array_double_mut": ("fn f(){let mut a=1;let refs=[&mut a,&mut a];*refs[0]=3;}",
                         "cannot borrow the same local mutably"),
    "array_mut_read": ("fn f(){let mut a=1;let refs=[&mut a];let c=a;*refs[0]=3;}",
                       "while exclusively borrowed"),
    "array_mut_move": ("fn take<T>(_:T){} fn f(){let mut a=1;let refs=[&mut a];take(refs[0]);}",
                       "cannot move a non-Copy element"),
    "array_mut_overlap": ("fn add(x:&mut i32,y:&mut i32){*x+=*y;}"
                          "fn f(){let mut a=1;let mut b=2;let refs=[&mut a,&mut b];add(refs[0],refs[1]);}",
                          "already exclusively borrowed"),
    "reverse_second_field": ("fn seq<'a,'b>(v:Vec<(&'a u32,&'b u32)>) -> "
                             "impl DoubleEndedIterator<Item=(&'a u32,&'a u32)> {v.into_iter()}",
                             "tuple field does not live long enough"),
    "forward_only": ("fn seq(v:Vec<i32>)->impl Iterator<Item=i32>{v.into_iter()}"
                     "fn f(){seq(vec![1]).next_back();}", "next_back requires DoubleEndedIterator"),
    "reverse_item": ("fn seq(v:Vec<i32>)->impl DoubleEndedIterator<Item=u32>{v.into_iter()}",
                     "expected u32, found i32"),
    "reverse_static": ("fn seq<'a>(v:Vec<(u32,&'a u32)>)->impl DoubleEndedIterator<Item=(u32,&'static u32)>"
                       "{v.into_iter()}", "does not live long enough"),
    "reverse_drop": ("fn seq<'a>(v:Vec<(u32,&'a u32)>)->impl DoubleEndedIterator<Item=(u32,&'a u32)>"
                     "{v.into_iter()} fn f(){let mut n=1u32;let mut it=seq(vec![(1u32,&n)]);"
                     "it.next_back(); n=2;}", "assignment requires a mutable binding"),
    "reverse_loan": ("fn seq<'a>(v:Vec<(u32,&'a u32)>)->impl DoubleEndedIterator<Item=(u32,&'a u32)>"
                     "{v.into_iter()} fn f(){let mut n=1u32;let mut it=seq(vec![(1u32,&n)]);"
                     "let (_,v)=it.next_back().unwrap(); drop(it); n=2; let x=*v;}",
                     "assignment requires a mutable binding"),
    "ord_float": ("#[derive(PartialEq, Eq, PartialOrd, Ord)] struct X(f32);",
                  "deriving Ord requires Ord fields"),
    "ord_missing_eq": ("#[derive(PartialEq, PartialOrd, Ord)] struct X(i32);",
                       "deriving Ord requires Eq"),
    "static_pointer_payload": ("enum E{P(*const u8), Empty} static S:E=E::Empty;",
                               "unsupported constant type"),
    "constant_no_equality": ("struct N { n:i32 } const C:N=N{n:1};"
                             "fn f(x:N){match x { C=>(), _=>() }}",
                             "constant pattern requires derived PartialEq"),
    "branch_read": (
        "fn f(c:bool){let mut a=0;let mut b=1;let p=if c{&mut a}else{&mut b};let v=a;*p+=2;}",
        "while exclusively borrowed"),
    "branch_write": (
        "fn f(c:bool){let mut a=0;let mut b=1;let p=if c{&mut a}else{&mut b};b=4;*p+=2;}",
        "while exclusively borrowed"),
    "branch_move": (
        "fn take<T>(_:T){} fn f(c:bool){let mut a=0;let mut b=1;"
        "let p=if c{&mut a}else{&mut b};take(p);*p+=2;}", "use after drop"),
    "indexed_record_move": (
        "use std::collections::HashMap;struct Pair(i32,i32);"
        "fn f(){let mut m=HashMap::new();m.insert(1,Pair(2,3));let x=m[&1];}",
        "cannot move a non-Copy element"),
    "indexed_record_loan": (
        "use std::collections::HashMap;struct Pair(i32,i32);"
        "fn f(){let mut m=HashMap::new();m.insert(1,Pair(2,3));let Pair(ref a,ref b)=m[&1];"
        "m.insert(2,Pair(3,4));let x=*a;}", "requires a mutable binding"),
    "indexed_match_loan": (
        "use std::collections::HashMap;struct Pair(i32,i32);"
        "fn f(){let mut m=HashMap::new();m.insert(1,Pair(2,3));"
        "let (x,y)=match m[&1]{Pair(ref a,ref b)=>(a,b)};m.insert(1,Pair(4,5));let n=*y;}",
        "requires a mutable binding"),
    "boxed_invariant_shorter": (
        "struct P<'a>{f:Box<dyn FnOnce(&'a isize)+'static>}"
        "fn convert<'b>(x:P<'static>)->P<'b>{let y=x;y}", "invariant field lifetime"),
    "boxed_invariant_longer": (
        "struct P<'a>(Box<dyn FnOnce(&mut &'a isize)+'static>);"
        "fn convert<'b>(x:P<'b>)->P<'static>{x}", "borrowed input does not live long enough"),
    "boxed_wrong_source": (
        "fn f(){let g:Box<dyn for<'a,'b> Fn(&'a i32,&'b i32)->&'a i32>=Box::new(|x,y|y);}",
        "boxed closure result lifetime mismatch"),
    "boxed_wrong_function": (
        "fn second<'a,'b>(x:&'a i32,y:&'b i32)->&'b i32{y}"
        "fn f(){let g:Box<dyn for<'a,'b> Fn(&'a i32,&'b i32)->&'a i32>=Box::new(second);}",
        "boxed function result lifetime mismatch"),
    "boxed_local_return": (
        "fn f()->&'static i32 {let g:Box<dyn Fn(&i32)->&i32>=Box::new(|x|x);let n=7;g(&n)}",
        "borrow escapes a local binding"),
    "boxed_static_input": (
        "fn f(){let g:Box<dyn Fn(&'static i32)>=Box::new(|_|());let n=7;g(&n);}",
        "does not live long enough"),
    "boxed_option_escape": (
        "fn f(){let g:Box<dyn Fn(&i32)->Option<&i32>>=Box::new(|x|Some(x));"
        "let n=7;let a:Option<&'static i32>=g(&n);}", "does not live long enough"),
    "boxed_stored_return": (
        "fn f(){let g=|x:&i32|x;let h:Box<dyn Fn(&i32)->&i32>=Box::new(g);}",
        "boxed closure result lifetime mismatch"),
    "short_field_capture": (
        "struct Int(i32); struct Pair<'a>{x:&'a Int} "
        "fn f(p:&Pair)->impl Fn()->i32+'static {||p.x.0}", "returned closures must capture by move"),
    "wrong_array_constant": (
        "const A:&[Option<u16>;1]=&[Some(2)]; fn f(x:&[Option<u8>;1]){"
        "match x { &[None]=>{}, A=>{}, _=>{} }}", "expected &[Option<u8>; 1]"),
    "opaque_array_bound": (
        "fn make()->[impl Copy;2]{[String::new(),String::new()]}", "does not implement 'Copy'"),
    "opaque_array_identity": (
        "fn make()->[impl Copy;2]{[3u8,4]} fn f(){let a:[u8;2]=make();}", "expected [u8; 2]"),
    "opaque_array_length": ("fn make()->[impl Copy;2]{[3u8,4,5]}", "wrong signature"),
    "opaque_array_private_eq": (
        "fn make()->[impl Copy;2]{[3u8,4]} fn f(){let a=make();let _=a[0]==a[1];}",
        "opaque result requires PartialEq"),
    "push_record_escape": (
        "struct T{n:i32} fn f(){let mut out:Vec<&T> = Vec::new();"
        "let mut put=|v:&T|{out.push(v);};let t=T{n:3};put(&t);}", "borrowed data escapes"),
    "push_alias_escape": (
        "fn f(){let mut out:Vec<&i32> = Vec::new();let mut put=|v:&i32|{let a=v;out.push(a);};put(&3);}",
        "borrowed data escapes"),
    "push_str_escape": (
        'fn f(){let mut out:Vec<&str> = Vec::new();let mut put=|v:&str|{out.push(v);};put("a");}',
        "borrowed data escapes"),
    "push_static_short": (
        "fn f(){let mut out:Vec<&'static i32> = Vec::new();"
        "let mut put=|v:&'static i32|{out.push(v);};let n=3;put(&n);}", "does not live long enough"),
    "transmute_safe": (
        "fn f(){let x=std::mem::transmute::<u32,f32>(1);}", "requires unsafe"),
    "transmute_size": (
        "fn f(){let x=unsafe{std::mem::transmute::<_,u32>(10u16)};}", "equal sizes"),
    "transmute_arg": (
        "fn f(){let x=unsafe{std::mem::transmute::<u32,f32>(10u64)};}", "expected u32"),
    "transmute_target": (
        "fn f(){let x:i32=unsafe{std::mem::transmute::<u32,f32>(10)};}", "expected i32"),
    "transmute_opaque": (
        "fn n()->impl Sized{2u8}fn f(){unsafe{std::mem::transmute::<u8,i8>(n());}}", "expected u8"),
    "transmute_missing": (
        "fn f(){unsafe{std::mem::transmute(42);}}", "destination type"),
    "transmute_arity": (
        "fn f(){unsafe{std::mem::transmute::<u32>(42);}}", "two type arguments"),
    "find_aggregate_move": (
        "struct T(i32);fn f(v:Vec<T>){v.iter().find(|&&x| x.0==1);}", "cannot move an iterator item"),
    "find_aggregate_type": (
        "struct T(i32);fn f(v:Vec<T>){v.iter().find(|x| x.0);}", "expected bool"),
    "find_shared_write": (
        "struct T{n:i32} fn f(x:&&T){x.n=1;}", "mutable binding"),
    "find_bad_local": (
        "struct T(i32);fn f(v:Vec<T>){v.iter().find(|x| {let y:&T=**x; true});}", "expected &T"),
    "transmute_type_bound": (
        "fn n()->impl Copy{String::from(\"x\")}fn f(){unsafe{std::mem::transmute::<_,u8>(n());}}", "does not implement"),
    "transmute_moved": (
        "fn make()->impl Sized{7u32} fn f(){let x=make();unsafe{let a=std::mem::transmute::<_,i32>(x);"
        "let b=std::mem::transmute::<_,i32>(x);}}", "use after drop"),
    "matches_guard": ("fn f(){let _=matches!(Some(3),Some(n) if n);}", "expected bool"),
    "matches_leak": ("fn f(){let _=matches!(Some(2),Some(t));let a=t;}", "unknown binding"),
    "matches_tail": ("fn f(){let _=matches!(1,1,2);}", "unexpected tokens after matches!"),
    "reachable_moves": ("struct S;fn f(){let a @ (b,c)=(S,S);}", "cannot move both"),
    "dead_bad_field": ("struct S{a:i32} fn f(){return; let x @ S{b}=S{a:1};}", "unknown pattern field"),
    "part_twice": ("struct S{n:i32} fn f(){let p=Some(S{n:1});if let Some(x @ S{n})=p{} let a=p;}", "use after drop"),
    "part_conflict": ("struct T(String);fn f(p:Option<T>){if let Some(x @ T(s))=p{}}", "cannot move both"),
    "duplicate_part": ("struct T(i32);fn f(p:Option<T>){if let Some(x @ T(x))=p{}}", "duplicate pattern binding"),
    "bad_stmt": ("macro_rules! ignore { ($s:stmt)=>{}; } ignore!{let n=}", "no matching arm"),
    "length_const_capture": ("fn f(_: [(); {let n=2usize; const { n }}]){}", "expected a constant array length"),
    "length_type_capture": ("fn f(_: [(); {let n=2usize; std::mem::size_of::<[u8;n]>()}]){}", "expected a constant array length"),
    "length_bad_ref": ("fn f(_: [(); {let n=3usize;let r:&u32=&n;*r as usize}]){}", "expected &u32"),
    "length_static_ref": ("fn f(_: [(); {let n=3usize;let r:&'static usize=&n;*r}]){}", "local reference lifetime"),
    "length_bad_closure": ("fn f(_: [(); match || 1 + true { _ => 3 }]){}", "expected"),
    "length_local_type": ("fn f(_: [(); {struct Inner{n:Missing} 3}]){}", "unsupported type"),
    "length_local_escape": ("fn f(_: [(); {struct Inner; 3}], _: Inner){}", "unsupported type"),
    "captured_move_twice": (DROP_PAIR + "c();}", "already been consumed"),
    "captured_field_after_move": (DROP_PAIR + "let x=pair.1.0;}", "use of moved field"),
    "generic_callable_missing": ("fn f<T>(t:T)->Box<dyn Fn(T)->Missing>{loop{}}", "unsupported type"),
    "generic_tuple_field": ("type Pair<T>=(T,T); fn f<T>(p:Pair<T>){let x=p.first;}", "no named field"),
    "exclusive_copy_capture": (
        "struct A{value:i32} fn f(){let mut a=A{value:2};let r=&mut a.value;let c=move||a.value;*r=3;c();}",
        "exclusively borrowed"),
    "method_capture": (CALLBACK + "fn f(){ let n=3; S.call(|x|x+n); }", "noncapturing closure"),
    "method_unsafe": (CALLBACK + "unsafe fn g(x:i32)->i32{x} fn f(){ S.call(g); }", "unsafe pointer"),
    "method_signature": (CALLBACK + "fn g(x:u32)->u32{x} fn f(){ S.call(g); }", "expected #FnPtr"),
    "method_shadow": (CALLBACK + "fn g(x:i32)->i32{x} fn f(){ let g=3; S.call(g); }", "expected #FnPtr"),
    "shadowed_suffix": (
        "#![deny(unreachable_patterns)] fn f(s:&[bool]){match s {[..,true] => (),[true] => (),_ => ()}}",
        "unreachable pattern"),
    "shadowed_fixed": (
        "#![deny(unreachable_patterns)] fn f(s:[i32;3]){match s {[1,ref x,3] => (),[1,2,3] => (),_ => ()}}",
        "unreachable pattern"),
    "type_case_generic": ("#![deny(non_camel_case_types)] fn f<bad>(_:bad){}", "upper camel case"),
    "type_case_variant": ("#![deny(non_camel_case_types)] enum State { Not_ready }", "upper camel case"),
    "type_case_alias": ("#![deny(non_camel_case_types)] type bad_name = i32;", "upper camel case"),
    "shadowed_option": (
        "#![deny(unreachable_patterns)] fn f(x:Option<i32>){match x {Some(_) => (),Some(2) => (),None => ()}}",
        "unreachable pattern"),
    "covered_bool": (
        "#![deny(unreachable_patterns)] fn f(x:bool){match x {true | false => (),_ => ()}}",
        "unreachable pattern"),
    "byte_overlap": (
        "#![deny(unreachable_patterns)] fn f(s:&[u8]){match s {[1..=12] => (),[4..6] => (),_ => ()}}",
        "unreachable pattern"),
    "byte_gap": ("fn f(s:&[u8]){match s {[] => (),[0..128] => (),[129..=255] => (),[_,_,..] => ()}}",
                 "not exhaustive"),
    "byte_guard": ("fn f(s:&[u8],b:bool){match s {[] => (),[0..=255] if b => (),[_,_,..] => ()}}",
                   "not exhaustive"),
    "open_slice_range": ("fn f(s:&[u8]){match s {[1..] => (),_ => ()}}", "open-ended slice range"),
    "different_generic_cast": (
        "struct S<T>(T);fn f(x:S<u32>){let _=x as S::<i32>;}", "only integer casts"),
    "unknown_layout_payload": (
        "fn f(){let _=std::mem::size_of::<Option<Missing>>();}", "unsupported Rust layout"),
    "enum_loan_used_later": (
        "enum E{V(u8,u8)} fn f(mut x:E){let E::V(ref mut a,_)=x;"
        "*a=3;let y=x;*a=4;}", "field is already mutably borrowed"),
    "enum_loan_captured": (
        "enum E{V(u8,u8)} fn f(mut x:E){let E::V(ref mut a,_)=x;"
        "let mut inc=||{*a+=1;};let y=x;inc();}", "field is already mutably borrowed"),
    "overlapping_enum_captures": (
        "enum E{V(u8,u8)} fn f(mut x:E){"
        "let mut a=||{let E::V(ref mut n,_)=x;*n=1;};"
        "let mut b=||{let E::V(ref mut n,_)=x;*n=2;};a();b();}",
        "overlapping closure captures"),
    "immutable_enum_capture": (
        "enum E{V(u8,u8)} fn f(x:E){let E::V(ref mut a,_)=x;*a=1;}",
        "expected a mutable enum binding"),
    "duplicate_param_field": ("struct P{x:i32} fn f(P{x,x:y}:P){}", "duplicate field"),
    "missing_param_field": ("struct P{x:i32,y:i32} fn f(P{x}:P){}", "incomplete struct"),
    "wrong_param_type": ("struct P<T>{x:T} fn f(P::<u8>{..}:P<u16>){}", "expected P<u16>"),
    "borrowed_param_move": ("struct P(String); fn f(&P(x):&P){}", "cannot move"),
    "block_module_private": ("fn f(){mod t{fn n(){}} t::n();}", "private item"),
    "block_module_escape": ("fn f(){{mod t{pub fn n(){}}} t::n();}", "t::n"),
    "block_module_duplicate": ("fn f(){mod t{} mod t{}}", "duplicate block module"),
    "block_module_unused": ("fn f(){mod t{pub fn n()->u8{true}}}", "expected u8"),
    "move_static_enum": ("enum E{A} static C:E=E::A;fn f(){let a=C;}", "cannot move"),
    "immutable_variant": (
        "fn f(x:Option<i32>){match x{Some(ref mut n)=>{*n+=1;},None=>()}}",
        "ref mut requires a writable"),
    "write_in_guard": (
        "fn f(mut x:Option<i32>){match x{Some(ref mut n) if {*n=2;true}=>(),_=>()}}",
        "assignment requires a mutable"),
    "replace_borrowed_variant": (
        "fn f(mut x:Option<i32>){match x{Some(ref mut n)=>{x=None;*n+=1;},None=>()}}",
        "already exclusively borrowed"),
    "variant_binding_type": (
        "fn f(mut x:Result<u8,i32>){match x{Ok(ref mut n)|Err(ref mut n)=>()}}",
        "inconsistent or-pattern bindings"),
    "recursive_immutable_callback": (
        "fn apply<F:FnMut(i32)->i32>(n:i32,f:F)->i32 {"
        "if n==0 {f(n)} else {apply(n-1,f)}} fn use_it(){apply(2,|x|x);}",
        "FnMut needs a mutable parameter"),
    "alternative_names": ("fn f(x:(i32,i32)){let ((0,a)|(b,_))=x;}", "inconsistent or-pattern"),
    "alternative_types": ("fn f(x:(u8,i32)){let ((0,a)|(a,_))=x;}", "inconsistent or-pattern"),
    "alternative_mut": ("fn f(x:(i32,i32)){let ((0,a)|(mut a,_))=x;}", "inconsistent or-pattern"),
    "inner_unused_mut": ("#![deny(unused_mut)] fn f(){let a @ mut b=1; let _=b;}", "unused mut"),
    "early_read": ("fn f(){let n; let x=4; n=n+x;}", "use of uninitialized"),
    "deferred_twice": ("fn f(){let n; let x=4; n=x; n=2;}", "mutable binding"),
    "missing_arm_write": ("fn f(b:bool){let n; match b {true=>n=1,false=>{}} let x=n;}",
                          "possibly uninitialized"),
    "shadowed_arm_write": ("fn f(){let n; match 42 {mut n=>{n=1;}} let x=n;}",
                           "pattern shadows uninitialized"),
    "live_payload_loan": ("enum Wrap<'a>{V(&'a isize)} fn f(){let mut x=3;let y=Wrap::V(&x);"
                          "let z:&isize;match y{Wrap::V(a)=>{z=a;}}x=7;let v=*z;}", "mutable binding"),
    "borrowed_static_impl": ("trait Q: 'static {} impl<'a> Q for (&'a i32,) {}", "requires a 'static reference"),
    "static_type_argument": ("fn need<T:'static>(){} fn f<'a>(){need::<Box<&'a i32>>();}",
                             "required 'static lifetime"),
    "sized_vtable_call": ("trait Q {fn go(&self) where Self:Sized {}} fn f(x:&dyn Q){x.go();}",
                          "method requires a sized receiver"),
    "method_predicate": ("trait Good{} trait Super<T>{fn run(&self) where T:Good {}} "
                         "impl<T> Super<T> for i32 {} fn f(x:&dyn Super<u8>){x.run();}",
                         "unsatisfied trait method bound"),
    "bad_template_type": ("struct X<T>(T); impl<T> X<T>{const N:i32=12usize;}", "expected i32"),
    "shared_parameter_write": ("fn f(ref a: Vec<i32>) {a.push(1);}", "requires a mutable collection"),
    "unused_tuple_mut": ("#![deny(unused_mut)] async fn f((x,mut y):(u32,u32)) {}", "unused mut"),
    "dead_await": ("#![deny(unreachable_code)] async fn f(){return; g().await;} async fn g(){}",
                   "unreachable code"),
    "mutable_unwind": ("use std::panic::UnwindSafe; fn need<T:UnwindSafe>(){} "
                       "fn check(){need::<&mut i32>();}", "unsatisfied bound"),
    "move_break": (MOVED + "loop { let h=g; break; } drop(g); }", "use after drop"),
    "move_partial_reinit": (MOVED + "let h=g; if b { g=S; } drop(g); }", "use after drop"),
    "move_missing_reinit": (MOVED + "loop { let h=g; if b { g=S; continue; } } }",
                            "value moved on a previous loop iteration"),
    "move_continue": (MOVED + "loop { let h=g; if b { continue; } g=S; } }",
                      "value moved on a previous loop iteration"),
    "reachable_write": ("fn f(){let v=1; 'a:loop{loop{break 'a;}} v=2;}", "mutable binding"),
    "dead_wrong_type": ("fn f(){let v=1; loop{} v=true;}", "expected i32, found bool"),
    "dependent_pattern": (
        "trait Code {const N:usize;} impl Code for u32 {const N:usize=10;} "
        "fn hit<T:Code>(n:usize)->bool {match n {<T as Code>::N=>true,_=>false}} "
        "fn call(){let _=hit::<u32>(10);}", "depends on a generic parameter"),
    "missing_const_bound": (
        "trait Code {const N:usize;} impl<T:Copy> Code for T {const N:usize=10;} "
        "fn check(){match 10usize {<String as Code>::N=>(),_=>()}}", "unknown associated constant"),
    "reversed_associated_range": (
        "trait Zero {const ZERO:Self;} impl Zero for i32 {const ZERO:Self=0;} "
        "fn check(){match 1 {2..=Zero::ZERO=>(),_=>()}}", "empty or reversed"),
    "tuple_binding_escape": (
        "fn check(){let a={let pair=(3,);let (x,)=&pair;x};println!(\"{}\",*a);}", "borrow escapes"),
    "tuple_binding_write": (
        "fn check(){let mut pair=(3,4);let (a,_)=&pair;pair.0=8;println!(\"{}\",*a);}", "mutable binding"),
    "nested_duplicate": (
        "struct Pair([i32; 2], i32); fn test() { let Pair([a,b],a) = Pair([1,2],3); }",
        "duplicate struct binding"),
    "nested_wrong_length": (
        "struct Pair([i32; 2], i32); fn test() { let Pair([a,b,c],x) = Pair([1,2],3); }",
        "wrong number of array elements"),
    "nested_refutable": (
        "struct Pair([i32; 2], i32); fn test() { let Pair([a,0],x) = Pair([1,2],3); }",
        "refutable array pattern"),
    "arc_option_reuse": (
        "use std::sync::Arc; fn test(){let x=Arc::new(3); let o=Some(x); "
        "match o{Some(z)=>drop(z),None=>{}} drop(o);}", "use after drop"),
    "arc_option_borrow": (
        "use std::sync::Arc; fn test(){let x=Arc::new(3); let r=&*x; let o=Some(x); "
        "assert_eq!(*r,3);}", "cannot move"),
    "arc_pattern_reuse": (
        "use std::sync::Arc; fn take(a:Arc<i32>){} fn test(){let o=Some(Arc::new(3)); "
        "if let Some(a)=o {take(a); take(a);}}", "use after drop"),
    "move_borrowed_arc": (
        "use std::sync::Arc; fn test(){let x=Arc::new(3); let r=&*x; let f=move||*x; assert_eq!(*r,f());}",
        "cannot move"),
    "reuse_arc_capture": (
        "use std::sync::Arc; fn test(){let x=Arc::new(3); let f=move||drop(x); f(); f();}",
        "already been consumed"),
    "write_shared_arc": (
        "use std::sync::Arc; fn test(){let mut x=Arc::new(3); *x=4;}", "mutable binding"),
    "boxed_move_twice": (
        "fn test(){let f=Box::new(|x|x+3); let g=f; g(3); f(3);}", "already been consumed"),
    "boxed_immutable_capture": (
        "fn test(){let x=1; let f=Box::new(move||{x=2;});}", "mutable binding"),
    "distinct_field_closures": (
        "struct Pair<T>(T,T); fn test(){ let pair=Pair(||3,||4); }", "expected #FieldFn"),
    "shared_field_signature": (
        "struct Pair<T>(T,T); fn test(){ let f=|x|x+1; let Pair(a,b)=Pair(f,f); a(1u16); b(2u8); }",
        "expected u16, found u8"),
    "unused_field_callback": (
        "struct W<F:Fn(i32)->i32>(F); fn test(){ let w=W(|x|false); }", "expected i32, found bool"),
    "unconstrained_field_closure": (
        "struct W<T>(T); fn test(){ let w=W(|x| x+1); }", "cannot infer closure parameter type"),
    "shadow_variant": ("fn f(){match Some(1){None @ _=>{}}}", "cannot shadow variant"),
    "shadow_constant": ("const K:i32=1; fn f(){match 2{K @ 2=>{},_=>{}}}", "cannot shadow constant"),
    "move_twice": ("fn f(x:Option<String>){match x{a @ Some(b)=>{},_=>{}}}", "cannot move both"),
    "borrow_during_move": ("fn f(x:Option<String>){match x{a @ Some(ref b)=>{},_=>{}}}",
                           "cannot borrow a field"),
    "duplicate_whole": ("fn f(){match Some(1){a @ Some(a)=>{},_=>{}}}", "duplicate pattern binding"),
    "missing_whole": ("fn f(){match Some(1){a @ Some(_) | None=>{}}}", "inconsistent or-pattern"),
    "moved_whole": ("struct A(i32);fn f(x:A){match x{y @ A(a)=>{}} let _n=x.0;}",
                    "refused"),
    "option_without_eq": ("struct A;fn f(x:Option<A>)->bool{x==None}", "requires PartialEq"),
    "short_range": ("fn f(x:u8){let 0..=254=x;}", "refutable upper bound"),
    "short_lower": ("fn f(x:i8){let -127..=127=x;}", "refutable lower bound"),
    "reversed_alternative": ("fn f(x:u8){match x{1 | 8..=2=>(),_=>()}}", "empty or reversed"),
    "mixed_limits": ("fn f(x:u8){match x{u16::MAX=>(),_=>()}}", "expected u8"),
    "integer_suffix_conflict": ("fn f(){let n= -128i16;let _m:i8 = n;}", "expected i8, found i16"),
    "negative_overflow": ("fn f(){let n= -129;let _m:i8 = n;}", "out of range for 'i8'"),
    "opaque_hidden_bound": (WIDTH + "const fn make()->impl Copy{0u8} const N:usize=width(make());",
                            "opaque argument does not expose"),
    "opaque_integer": ("const fn make()->impl Sized{2usize} const N:usize=make();", "concrete integer"),
    "opaque_pointer": ("fn make()->impl Sized{2usize} const fn size(_:fn()->usize)->usize{1} "
                       "const N:usize=size(make);", "opaque"),
    "opaque_distinct": ("const fn a()->impl Copy{2u8} const fn b()->impl Copy{2u8} "
                        "const fn pair<T:Copy>(_:T,_:T)->usize{2} const N:usize=pair(a(),b());",
                        "distinct"),
    "const_call_overflow": ("const fn plus(n:usize)->usize{n+1} const N:usize=plus(usize::MAX);", "overflow"),
    "const_pattern_gap": ("const fn key()->u8{1} const K:u8=key(); fn f(n:u8){match n{K=>(),1.. =>()}}",
                             "exhaustive"),
    "cell_short_region": (
        "use std::cell::Cell; fn hide<'a:'b,'b>(x:Cell<&'a u8>)->impl Sized + 'b {x}",
        "unlisted lifetime"),
    "discard_loop_move": (
        "struct Token; fn f(mut t:Token) {loop { || { &mut t; t; }; }}",
        "cannot move a captured value"),
    "discard_bad_body": ("fn f() { |x: i32| -> bool { x }; }", "expected bool"),
    "discard_inference": ("fn f() { drop(|x| x); }", "cannot infer closure parameter"),
    "discard_shared": ("fn f() { let n = 0; || n += 1; }", "writable capture"),
    "discard_loan": ("fn f() { let mut n = 0; let r = &n; || n += 1; println!(\"{}\", r); }", "writable capture"),
    "move_update": (DROP + "fn take(g:Guard){let _x=Guard{n:1,..g};}", "implementing Drop"),
    "move_field": (DROP + "fn take(g:Guard){let _x=Guard{n:1,value:g.value};}", "cannot move"),
    "opaque_wrap_mismatch": (OUTPUT + "fn wrap<T:Family>()->impl Like<Output=T::Item>{Wrap(())}",
                             "does not implement"),
    "bad_transparent": ("#[repr(transparent)] struct Pair(i32,i32);", "transparent layout"),
    "borrowed_destructor": ("struct Guard<'a>(&'a i32); impl Drop for Guard<'_>{fn drop(&mut self){}} "
                            "fn bad(){let mut x=0;let guard=Guard(&x);x=1;}", "mutable binding"),
    "exclusive_destructor": ("struct Guard<'a>(&'a mut i32); impl Drop for Guard<'_>{fn drop(&mut self){}} "
                             "fn bad(){let mut x=0;let guard=Guard(&mut x);let y=x;}", "exclusively borrowed"),
    "specialized_lifetime": ("struct Tag<'a>(&'a i32);impl Drop for Tag<'static>{fn drop(&mut self){}}",
                             "specialize a lifetime"),
    "equated_lifetime": ("struct Pair<'a,'b>(&'a i32,&'b i32);"
                         "impl<'a> Drop for Pair<'a,'a>{fn drop(&mut self){}}", "distinct lifetimes"),
    "missing_projection": ("use std::marker::PhantomData; trait Family{type Item;} "
                           "struct Marker<T:Family>(PhantomData<T::Missing>);", "unknown associated type"),
    "array_impl_length": ("trait A{} impl<T> A for [T;2]{} fn require<T:A>(_:T){} "
                          "fn bad(){require([0i32;3]);}", "unsatisfied bound"),
    "bad_hash": ("use std::hash::{Hash,Hasher}; struct Key; "
                 "impl Hash for Key {fn hash<H:Hasher>(&self,h:&H){}}", "invalid Hash signature"),
    "marker_invariant": ("use std::marker; struct P<'a>(marker::PhantomData<*mut &'a ()>); "
                         "fn bad<'a,'b:'a>(p:P<'b>)->P<'a>{p}", "borrowed field"),
    "marker_reverse": ("use std::marker; struct P<'a>(marker::PhantomData<fn(&'a ())>); "
                       "fn bad<'a,'b:'a>(p:P<'b>){let _:P<'a>=p;}", "borrowed field"),
    "partial_ord_no_eq": ("struct X; impl PartialOrd for X {"
                          "fn partial_cmp(&self,_:&Self)->Option<std::cmp::Ordering>{None}}",
                          "PartialOrd requires PartialEq"),
    "ord_no_partial": ("#[derive(PartialEq,Eq)] struct X; impl Ord for X {"
                       "fn cmp(&self,_:&Self)->std::cmp::Ordering{std::cmp::Ordering::Equal}}",
                       "Ord requires Eq and PartialOrd"),
    "partial_ord_bad_result": ("#[derive(PartialEq)] struct X; impl PartialOrd for X {"
                               "fn partial_cmp(&self,_:&Self)->bool{false}}", "invalid comparison signature"),
    "eq_overlap": ("struct K<T>(T); impl<T> PartialEq for K<T>{fn eq(&self,_:&Self)->bool{true}} "
                   "impl PartialEq for K<u8>{fn eq(&self,_:&Self)->bool{true}}", "overlapping"),
    "eq_no_debug": ("struct A; impl PartialEq for A{fn eq(&self,_:&Self)->bool{true}} "
                    "fn check(){assert_eq!(A,A);}", "requires Debug"),
    "eq_without_partial": ("struct A; impl Eq for A {}", "Eq requires PartialEq"),
    "partial_bad_result": ("struct A; impl PartialEq for A { fn eq(&self, x:&A)->i32 { 0 } }", "invalid comparison signature"),
    "drop_stricter_bound": ("struct X<T>(T);impl<T:Copy> Drop for X<T>{fn drop(&mut self){}}",
                            "bound absent"),
    "drop_specialized": ("struct X<T>(T); impl Drop for X<i32>{fn drop(&mut self){}}", "cannot specialize"),
    "static_capture": ("fn call<F:FnOnce()+'static>(f:F){f()} "
                       "fn go(){let n=3; call(|| println!(\"{}\",n));}", "'static bound"),
    "static_where": ("fn call<F>(f:F) where F:FnOnce()+'static {f()} "
                     "fn go(){let n=3; call(|| println!(\"{}\",n));}", "'static bound"),
    "non_exhaustive": ("fn go(){match 1 { x => {} } const x:i32=4;}", "non_exhaustive_match"),
    "impl_hole": ("struct Item<T>(T); impl Item<_> {}", "placeholder in impl signature"),
    "unused_impl": ("struct Item; impl<T> Item {}", "unconstrained impl parameter"),
    "impl_module": ("mod m {} trait Marker {} impl Marker for m {}", "expected a type"),
    "constructor": ("struct x(u8); fn f(){let (x, y) = (1, 2);}", "cannot shadow"),
    "unit_mismatch": ("fn unit((): (i32, i32)) {}", "mismatched tuple argument pattern"),
    "elided_path": (LEASE + "async fn read(x:Lease){}", "elided lifetime"),
    "bounds_last": ("fn id<T,'r>(n:&'r T)->&'r T{n}", "lifetime parameters"),
    "borrow_pattern": ("fn inspect(n:&Option<String>){ match n { &Some(k) => (), &None => () } }",
                       "borrowed pattern"),
    "move_array": (ITEM + "fn take(v:[Item;2])->Item{return v[1];}", "indexed collection"),
    "move_vec": (ITEM + "fn take(v:Vec<Item>){let x=v[0];}", "indexed collection"),
    "field_elided": (SLOT + "fn set(mut s:Slot, x:&i32){s.value=x;}", "does not live long enough"),
    "field_declared": (SLOT + "fn set<'a,'b>(mut s:Slot<'a>, x:&'b i32){s.value=x;}",
                       "does not live long enough"),
    "return_reverse": (SLOT + "fn grow<'a,'b:'a>(s:Slot<'a>)->Slot<'b>{return s;}",
                       "does not live long enough"),
    "return_static": (LEASE + "fn grow<'a>(s:Lease<'a>)->Lease<'static>{s}", "does not live long enough"),
    "reverse_comparison": ("fn f(){let v=vec![1,2];assert!([1,2] == v);}", "expected"),
    "nested_mutation": ("fn f(){let mut v=vec![7]; v.push(v.pop().unwrap());}", "reserved collection"),
    "closure_arity": ("fn f(){let n=(|| || 8)()(4);}", "expected ')'"),
}
DROP = """
struct Meter(i32);
impl Drop for Meter { fn drop(&mut self){ println!("close {}",self.0); } }
fn main(){
    let last = [Meter(8), Meter(5)];
    let rows = vec![vec![Meter(4),Meter(7)],vec![Meter(1)]];
    std::mem::drop(rows);
    println!("between");
}
"""
INFERENCE = """
fn main(){
    let n=4;
    let a=(|| || || n*3)()()();
    let b=(|v:i32| v*2)(a);
    let c=(move || b+1)();
    let mut values=vec![2,3];
    values.push(values.len());
    assert_eq!(values, [2,3,2]);
    assert_ne!(values, [2usize,1]);
    assert!(values != [3,4]);
    let x=4u16;
    let mut other=vec![0,1];
    other.push(x);
    assert!(other == [0u16,1,4]);
    println!("{} {} {}",a,b,c);
}
"""


BOXED = """
#[derive(Debug)]
struct Packet(#[allow(dead_code)] Box<[u16]>);
fn sum(values: &[isize]) -> isize {
    let mut total = 0;
    for n in values { total += *n; }
    total
}
fn consume(v: Box<Vec<isize>>) -> isize { (*v)[1] }
fn main() {
    let input = Box::new(vec![3, 20, 5]);
    println!("{}", consume(input));
    println!("{:?}", Packet(Box::new([12, 300, 9])));
    let xs: Vec<isize> = vec![3, 4, 5];
    println!("{}", sum(&xs));
}
"""


def run(driver, work):
    runtime = {"drop_order": DROP, "inference": INFERENCE, "boxed": BOXED}
    runtime["reborrow_mutable_capture"] = """
struct Value(i32);
fn reborrow<T>(_: &mut T) {}
fn bump(value: &mut Value) { value.0 += 21; }
fn twice(mut work: impl FnMut()) { work(); work(); }
fn main() {
    let mut pair = (Value(3), Value(0));
    let (ref first, ref mut second) = pair;
    let callback = || {
        drop::<&Value>(first);
        std::mem::drop::<&mut Value>(second);
        reborrow(second);
        bump(second);
    };
    twice(callback);
    println!("{} {}", first.0, pair.1.0);
    let mut last = 7;
    let reference = &mut last;
    drop::<&mut i32>(reference);
    *reference = 11;
    drop(reference);
    println!("{}", last);
}
"""
    runtime["borrowed_projection_abi"] = """
use std::cell::Cell;
struct Slot(Cell<i32>);
struct Fallback(i32);
static INITIAL: Fallback = Fallback(4);
fn fallback(flag: bool, value: &Fallback) -> &Fallback {
    if flag { value } else { &INITIAL }
}
fn keep(value: &Fallback) -> &Fallback { value }
fn choose<'a>(first: bool, a: &'a (Slot,[i32;4]), b: &'a (Slot,[i32;4])) -> &'a Slot {
    let all @ (head, [_,middle @ ..,_]) = a;
    if first { return head; }
    &b.0
}
fn middle(a: &[i32;4]) -> &[i32;2] {
    let [_, middle @ .., _] = a;
    middle
}
fn whole(a: &(Slot,[i32;4])) -> &[i32;4] { &a.1 }
fn total<const N:usize>(a: &[i32;N]) -> i32 { a[0] + a[N-1] + N as i32 }
trait Read { fn read(&self, data: &[i32;2]) -> i32; }
struct Reader;
impl Read for Reader {
    fn read(&self, data: &[i32;2]) -> i32 { data[0] + data[1] }
}
fn read(reader: &dyn Read, data: &[i32;2]) -> i32 { reader.read(data) }
fn sum(data: &[i32;2]) -> i32 { data[0] + data[1] }
fn main() {
    let a = (Slot(Cell::new(3)), [4,5,6,7]);
    let b = (Slot(Cell::new(8)), [9,10,11,12]);
    let first = choose(true,&a,&b);
    let second = choose(false,&a,&b);
    first.0.set(21);
    second.0.set(34);
    let borrowed = middle(whole(&a));
    let callback: Box<dyn Fn(&[i32;2]) -> i32> = Box::new(sum);
    println!("{} {} {} {} {} {}", a.0.0.get(),b.0.0.get(),total(borrowed),total(whole(&b)),read(&Reader,borrowed),callback(borrowed));
    let value = Fallback(7);
    let kept: Box<dyn Fn(&Fallback) -> &Fallback> = Box::new(keep);
    println!("{} {} {}", fallback(true,&value).0,fallback(false,&value).0,kept(&value).0);
}
"""
    runtime["shared_fixed_non_copy_range"] = """
struct Value(i32);
fn middle(a: &(Value,[Value;4])) -> &[Value;2] {
    let all @ (first,[head,middle @ ..,last]) = a;
    middle
}
fn read<const N:usize>(a: &[Value;N]) -> i32 { a[0].0 + a[N-1].0 }
fn main() {
    let data = (Value(6), [Value(7),Value(8),Value(9),Value(10)]);
    let wrapped: Box<dyn Fn(&(Value,[Value;4])) -> &[Value;2]> = Box::new(middle);
    println!("{} {}", read(middle(&data)),read(wrapped(&data)));
}
"""
    runtime["nested_shared_whole_patterns"] = """
struct Value(i32);
fn total(ref all @ (ref first,[ref head,ref middle @ ..,ref last]):(Value,[Value;4])) -> i32 {
    all.0.0 + first.0 + head.0 + middle[0].0 + last.0
}
fn read_slice(xs: &[Value]) -> i32 { xs[0].0 }
fn main() {
    let mut value = Value(4);
    let ref a @ ref b = value;
    println!("{} {}", a.0, b.0);
    value.0 = 7;
    let input = (Value(5), [Value(1),Value(2),Value(3),Value(4)]);
    let whole @ (first, [head,middle @ ..,last]) = &input;
    println!("{} {} {} {} {}", whole.0.0,first.0,head.0,read_slice(middle),last.0);
    println!("{} {}", value.0, total(input));
}
"""
    runtime["shared_whole_drop_order"] = """
struct Value(i32);
impl Drop for Value { fn drop(&mut self) { println!("drop {}", self.0); } }
fn read(ref all @ (ref first, _): (Value,Value)) { println!("{} {}", all.0.0,first.0); }
fn main() {
    let ref a @ ref b = Value(1);
    println!("{} {}", a.0,b.0);
    let data = (Value(2), Value(3));
    read(data);
    let ref pointer @ &ref referent = &Value(4);
    println!("{} {}", pointer.0, referent.0);
}
"""
    runtime["infer_imported_enum_alternatives"] = """
use self::Either::{Left, Right};
enum Either<A, B> { Left(A), Right(B) }
fn fold(value: Either<u8, u8>) -> u8 {
    match value { Left(n) | Right(n) => n }
}
fn main() {
    let left: Either<u8, u8> = Left(2);
    let right = Right::<u8, u8>(3);
    let inferred = match Left(5i32) {
        Left(n) | Right(n) => n
    };
    let nested = match Right(&Left(&7i32)) {
        Left(Left(&n)) | Left(Right(&n)) | Right(Left(&n)) | Right(Right(&n)) => n
    };
    let paired = match Ok(11i32) {
        Ok(ref a @ b) | Err(b @ ref a) if *a == b => b,
        _ => 0,
    };
    println!("{} {} {} {}", fold(left) + fold(right), inferred, nested, paired);
}
"""
    runtime["whole_shared_reference_pattern"] = """
#[derive(Copy, Clone)]
struct Field(i32);
fn check(input: &(Field, &Field)) -> i32 {
    let whole @ &(Field(left), &Field(right)) = input;
    assert_eq!(whole.0.0, left);
    left + right
}
fn relay(input: &(i32, i32)) -> &(i32, i32) {
    let whole @ &(_, _) = input;
    whole
}
fn main() {
    println!("{} {}", check(&(Field(41), &Field(1))), relay(&(6, 7)).1);
}
"""
    runtime["recursive_enum_forward_borrow_alias"] = """
enum Node<'a> { Link(Link<'a>), End(i32) }
type Link<'a> = NodeRef<'a>;
type NodeRef<'a> = &'a Node<'a>;
fn relay<'a>(node: Link<'a>) -> Link<'a> { node }
fn score(node: Link) -> i32 {
    match *node {
        Node::Link(next) => score(next),
        Node::End(value) => value,
    }
}
struct Context<'a> { bias: &'a i32 }
impl<'a> Context<'a> {
    fn score(&mut self, node: Link) -> i32 { score(node) + *self.bias }
    fn short(&mut self, node: Link) -> i32 {
        let local = Node::Link(node);
        self.score(&local)
    }
}
fn main() {
    let leaf = Node::End(40);
    let chain = Node::Link(relay(&leaf));
    let bias = 2;
    let mut context = Context { bias: &bias };
    println!("{}", context.short(&chain));
}
"""
    runtime["explicit_generic_patterns"] = """
use std::default::Default;
#[derive(Default)]
struct Tuple<T>(T);
struct Record<T> { value: T }
trait Item { type Value; }
impl<T> Item for Tuple<T> { type Value = T; }
fn main() {
    let Tuple::<u16>(x) = Default::default();
    let input = Record { value: 42u8 };
    let crate::Record::<<Tuple<u8> as Item>::Value> { value } = input;
    if let Some::<u8> { .. } = Some(3) {
        println!("{x} {value}");
    }
}
"""
    runtime["explicit_generic_pattern_partial_move"] = """
struct Pair<T>(T, u8);
fn main() {
    let pair = Pair(String::from("one"), 42);
    let Pair::<String>(mut text, ..) = pair;
    text.push_str(" more");
    println!("{} {}", text, pair.1);
}
"""
    runtime["constant_path_callback"] = """
use std::path::Path;struct Factory{f:fn(Option<&Path>)->i32}
const MAKE:Factory=Factory{f:|b| if let Some(parent)=b.and_then(|p|p.parent()){ if parent.to_str()==Some("a"){1}else{2} }else{0}};
fn main(){let n=(MAKE.f)(Some(Path::new("a/b")));println!("{}",n);}
    """
    runtime["constant_callable_slice"] = """
trait Value{fn get(&self)->u32;} impl Value for u32{fn get(&self)->u32{*self}}
struct Exhibit { number:usize, factory:fn(&usize)->Box<dyn Value> }
const EXHIBITS:&[Exhibit]=&[Exhibit{number:2+3,factory:|n| Box::new(*n as u32)},Exhibit{number:"Hello world".len(),factory:|_| Box::new(7u32)}];
fn main(){let v=(EXHIBITS[0].factory)(&EXHIBITS[1].number);println!("{}",v.get());}
    """
    runtime["path_parent_components"] = """
        use std::path::Path;
        fn main() {
            for input in ["", "/", "./", "a", "a/.", "//a", "a//b", "a/../b", "a/./b", "a/b//.", "ñ/β"] {
                let parent = Path::new(input).parent();
                match parent {
                    Some(p) => println!("some:{:?}", p.display()),
                    None => println!("none"),
                }
            }
            let input = String::from("a/b");
            let parent = Path::new(&input).parent();
            println!("{}", parent.unwrap().display());
        }
    """
    runtime["standard_operator_items"] = """
        fn apply(op: &str, a: i32, b: i32) -> i32 {
            (match op {
                "+" => ::std::ops::Add::add,
                "-" => ::core::ops::Sub::sub,
                "<" => |x, y| (x < y) as i32,
                _ => unreachable!(),
            })(a, b)
        }
        fn main() {
            let mul: fn(i32, i32) -> i32 = std::ops::Mul::mul;
            let inferred = (match true {
                true => std::ops::Add::add,
                false => |a, b| a * b,
            })(6, 7u16);
            let float: f64 = (match true {
                true => std::ops::Add::add,
                false => std::ops::Sub::sub,
            })(6.5, 7.5);
            println!("{} {} {} {} {} {}", apply("+",8,3), apply("-",8,3),
                     apply("<",3,8), mul(6,7), inferred, float);
        }
    """
    runtime["discarded_async_macro_fragments"] = """
        macro_rules! choose {
            ($($x:expr),*) => {42};
            ($($x:tt)*) => {0};
        }
        macro_rules! erase {($x:block) => {}}
        fn main() {
            erase!({ absent; });
            println!("{}", choose!(async move || { missing }, (42), || {}));
        }
    """
    runtime["push_static"] = """
        fn main() {
            let mut out: Vec<&'static i32> = Vec::new();
            let mut put = |v: &'static i32| { out.push(v); };
            put(&3);
            println!("{}", out.len());
        }
    """
    runtime["opaque_callback"] = """
trait Label { fn value(&self) -> u8; }
trait Public: Label { fn again(self) -> Self; }
trait Other { fn value(&self) -> u8; }
struct Consumer<'a>(fn(&'a u8) -> u8);
impl<'a> Label for Consumer<'a> {
    fn value(&self) -> u8 { (self.0)(&5) }
}
impl<'a> Public for Consumer<'a> { fn again(self) -> Self { self } }
impl<'a> Other for Consumer<'a> { fn value(&self) -> u8 { 0 } }
fn pick<'a,'b>(x: Consumer<'a>, y: Consumer<'b>, first: bool) -> impl Public {
    if first { x } else { y }
}
fn one(n: &u8) -> u8 { *n + 1 }
fn two(n: &u8) -> u8 { *n + 2 }
fn main() {
    println!("{}", pick(Consumer(one), Consumer(two), true).again().value());
    println!("{}", pick(Consumer(one), Consumer(two), false).value());
}
"""
    runtime["item_lifetimes"] = """
fn read<'a:'a, T:Copy>(x:&'a T) -> T { *x }
fn call<'a>(x:&'a i32) -> i32 {
    let get = read::<'a, i32>;
    let copy = get;
    copy(x)
}
fn add<'a:'a>(v:i32) -> i32 { v+1 }
fn twice<F:Fn(i32)->i32>(f:F, x:i32) -> i32 { f(f(x)) }
fn main() {
    let x=4;
    let get=read::<'static, i32>;
    println!("{} {} {}", call(&x), get(&3), twice(add::<'static>, 5));
}
"""
    runtime["record_array_pattern"] = """
struct Point { x: i32, y: i32 }
fn ends(xs: &[Point]) -> i32 {
    match xs {
        [Point { x, .. }, .., Point { y, .. }] => *x + *y,
        _ => 0,
    }
}
fn main() {
    let mut a = [Point{x:1,y:2}, Point{x:3,y:4}, Point{x:5,y:6}];
    println!("{}", ends(&a));
    let [ref mut left, mid, ref right] = a;
    left.x += mid.x;
    println!("{} {}", left.x, right.y);
    let [first, _, last] = a;
    println!("{} {}", first.x, last.y);
}
"""
    runtime["tuple_rest_move"] = """
fn main() {
    let mut t = (String::from("a"), String::from("b"), String::from("c"));
    let (ref x, y, ..) = t;
    let (_, _, ref mut z) = t;
    z.push_str("!");
    println!("{} {} {}", x, y, z);
    let (a, ..) = t;
    println!("{} {}", a, t.2);
}
"""
    runtime["array_capture_swap"] = """
fn rotate(x: &mut [String]) {
    let mut f = || {
        if let [left, middle @ .., right] = x {
            std::mem::swap(right, &mut middle[0]);
            std::mem::swap(left, right);
        }
    };
    f();
    f();
}
fn main() {
    let mut x = [String::from("A"), String::from("B"), String::from("C")];
    rotate(&mut x);
    println!("{} {} {}", x[0], x[1], x[2]);
}
"""
    runtime["slice_field_write"] = """
struct Window<'a,T> { data: &'a mut [T] }
fn first<'a,T>(w: &'a Window<'a,T>) -> &'a T { &w.data[0] }
fn at(i: usize) -> usize { println!("{}", i); i }
fn main() {
    let mut a = vec![3, 5, 7, 9];
    let w = Window { data: &mut a[at(1)..at(3)] };
    let r = first(&w);
    println!("{}", *r);
    w.data[at(0)] += 6;
    w.data[1] = w.data[0];
    println!("{} {}", w.data.len(), w.data[1]);
    println!("{} {} {} {}", a[0], a[1], a[2], a[3]);
}
"""
    runtime["exclusive_record_write"] = """
#[derive(Debug)]
struct Point { x: i32 }
#[derive(Debug)]
struct Wrap<'a> { p: &'a mut Point }
fn main() {
    let mut a = Point { x: 1 };
    let w = Wrap { p: &mut a };
    w.p.x += 4;
    println!("{:?}", w);
    println!("{}", a.x);
}
"""
    runtime["borrowed_wrapper"] = """
fn wrap<'a, F: FnMut(i32) -> i32>(cb: &'a mut F, offset: i32) -> impl FnMut(i32) -> i32 + 'a {
    move |n| cb(n) + offset
}
fn main() {
    let mut x = 0;
    let mut cb = |n: i32| { x += n; x };
    {
        let mut f = wrap(&mut cb, 1);
        println!("{}", f(2));
        println!("{}", f(3));
    }
    println!("{}", cb(1));
}
"""
    runtime["temporary_wrapper"] = """
fn wrap(p: &mut impl FnMut() -> i32) -> impl FnMut() -> i32 + '_ { move || p() + 1 }
fn main() {
    let mut n = 2;
    wrap(&mut || { n += 1; n });
    println!("{}", n);
    println!("{}", wrap(&mut move || { n += 1; n })());
}
"""
    runtime["mutable_slot"] = """
fn set<'a>(x: &'a mut &'static i32, val: &'static i32) -> &'a mut &'static i32 {
    *x = val;
    x
}
fn get(x: &mut &'static i32) -> &'static i32 { *x }
static N: i32 = 5;
static M: i32 = 12;
fn main() {
    let mut v = &N;
    println!("{}", *get(&mut v));
    set(&mut v, &M);
    println!("{}", *get(&mut v));
}
"""
    runtime["mutable_input"] = """
fn update(n: i32, x: &mut i32) -> &mut i32 { *x += n; x }
fn same<T>(x: &mut T) -> &mut T { x }
fn main() {
    let mut n = 4;
    let first = update(2, &mut n);
    let second = same(first);
    *second += 5;
    println!("{}", n);
    *update(3, &mut n) = 10;
    println!("{}", n);
}
"""
    runtime["projected_debug"] = PROJECTED_DEBUG + 'fn main(){ println!("{}", Wrapper(Input).read()); }'
    runtime["tuple_debug"] = """
enum Event { Reading(i32, bool), Idle }
impl std::fmt::Debug for Event {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Reading(n, ok) => f.debug_tuple("Reading").field(&n).field(&ok).finish(),
            Self::Idle => f.debug_tuple("Idle").finish(),
        }
    }
}
fn main() {println!("{:?} {:?}", Event::Reading(7,true),Event::Idle);}
"""
    runtime["qualified_result"] = """
trait Report {
    type Value;
    fn report(self) -> core::option::Option<Self::Value>;
}
impl<T, E> Report for std::result::Result<T, E> where E: core::error::Error {
    type Value = T;
    fn report(self) -> Option<T> where Self: , {
        match self {
            Ok(value) => Some(value),
            Err(err) => { eprintln!("{}", err); None }
        }
    }
}
fn main() {
    let good: core::result::Result<u16, std::num::ParseIntError> = "17".parse();
    let bad = "x".parse::<u16>();
    println!("{:?}", good.report());
    println!("{:?}", bad.report());
}
"""
    runtime["unpolled_callback"] = """
fn invoke<T>(mut callback: impl FnMut() -> T) {
    println!("before");
    callback();
    callback();
    println!("after");
}
#[track_caller]
fn run(x: &u32) {
    invoke(async || { println!("{}", *x); });
}
fn main() { run(&7); }
"""
    runtime["projected_callback"] = """
trait Source<'a> { type Input; }
impl<F: Fn(u32)> Source<'_> for F { type Input = u32; }
trait Action: for<'a> Source<'a> + for<'a> Fn(<Self as Source<'a>>::Input) {}
impl<T> Action for T where T: for<'a> Fn(<Self as Source<'a>>::Input) + for<'a> Source<'a> {}
fn inherited<F: Action>(f: F, value: <F as Source<'static>>::Input) { f(value); }
fn direct<F: for<'a> Fn(<F as Source<'a>>::Input) + for<'a> Source<'a>>(
    f: F, value: <F as Source<'static>>::Input
) { f(value); }
fn main() {
    let offset = 7u32;
    inherited(|x| { println!("{}", x + offset); }, 42);
    direct(|x: u32| { println!("{}", x); }, 12u32);
}
"""
    runtime["mutable_record_array"] = """
struct Counter { value: i32 }
impl Counter { fn add(&mut self, n: i32) { self.value += n; } }
fn identity<T>(x: T) -> T { x }
fn main() {
    let mut a = Counter { value: 1 };
    let mut b = Counter { value: 3 };
    let refs = [&mut a, &mut b];
    refs[identity(1)].add(4);
    refs[0].add(10);
    println!("{} {}", a.value, b.value);
}
"""
    runtime["mutable_scalar_array"] = """
fn get(i: &mut usize) -> usize { *i += 1; *i }
fn add(x: &mut i32) { *x += 1; }
fn main() {
    let mut a = 1;
    let mut b = 2;
    let mut i = 0usize;
    loop {
        let refs = [&mut a, &mut b];
        *refs[get(&mut i)] += 5;
        add(refs[0]);
        add(refs[0]);
        break;
    }
    println!("{} {} {}", a, b, i);
}
"""
    runtime["double_ended"] = """
fn seq(v: Vec<i32>) -> impl DoubleEndedIterator<Item = i32> { v.into_iter() }
fn back<T: DoubleEndedIterator<Item = i32>>(mut it: T) -> i32 { it.next_back().unwrap() }
fn main() {
    let mut it = seq(vec![1, 2, 3, 4]);
    println!("{}", it.next_back().unwrap());
    println!("{}", it.next().unwrap());
    println!("{}", it.next_back().unwrap());
    println!("{}", it.next().unwrap());
    println!("{} {}", it.next().is_none(), it.next_back().is_none());
    println!("{}", back(seq(vec![3, 5])));
    let mut r = 1..4;
    println!("{} {} {}", r.next().unwrap(), r.next_back().unwrap(), r.next_back().unwrap());
    println!("{}", r.next().is_none());
}
"""
    runtime["reverse_pair"] = """
fn seq<'a>(v: Vec<(u32, &'a u32)>) -> impl DoubleEndedIterator<Item = (u32, &'a u32)> {
    v.into_iter()
}
fn main() {
    let mut n = 19u32;
    let mut it = seq(vec![(1u32, &n), (2u32, &n)]);
    let (i, v) = it.next_back().unwrap();
    println!("{} {}", i, *v);
    drop(it);
    n = 22;
    println!("{}", n);
}
"""
    runtime["constant_text"] = """
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash)]
struct Name<'a> { source: &'a str }
const JSON: Name = Name { source: "JSON" };
fn hit(n:Name)->bool {
    match (n,None) { (JSON,None) => true, (_,Some(JSON)) => false, _ => false }
}
fn main() {
    let other = Name{source:"text"};
    println!("{} {} {}", hit(JSON), hit(other), hit(other));
}
"""
    runtime["constant_pointer"] = """
#[derive(PartialEq, Eq)]
enum Tag { Empty, Ptr(*const u8) }
const NULL: Tag = Tag::Ptr(std::ptr::null());
fn hit(t:Tag)->bool { match t { NULL => true, _ => false } }
fn main() { println!("{} {}", hit(NULL), hit(Tag::Empty)); }
"""
    runtime["branch_loan"] = """
        fn pick(count:&mut i32)->bool{*count+=1;*count==1}
        fn add(p:&mut i32){*p+=2;}
        fn calc(first:bool)->(i32,i32,i32){
            let mut a=3;let mut b=6;let mut count=0;
            let p=if pick(&mut count){&mut a}else{&mut b};
            add(p);
            *p+=1;
            loop{let q=if first{&mut a}else{&mut b}; *q+=10;break;}
            (a,b,count)
        }
        fn main(){println!("{:?} {:?}",calc(true),calc(false));}
    """
    runtime["indexed_record"] = """
        use std::collections::HashMap;
        struct Pair(i32,i32);
        fn key(n:&mut i32)->i32{*n+=1;1}
        fn main(){
            let mut m=HashMap::new();m.insert(1,Pair(2,3));
            let mut n=0;
            let Pair(ref a,ref b)=m[&key(&mut n)];
            println!("{} {} {}",*a,*b,n);
            let (x,y)=match m[&key(&mut n)] { Pair(ref x,ref y)=>(x,y) };
            println!("{} {} {}",*x,*y,n);
            m.insert(1,Pair(4,5));
        }
    """
    runtime["boxed_borrow"] = """
        fn first<'a,'b>(x:&'a i32,_:&'b i32)->&'a i32{x}
        fn main(){
            let f:Box<dyn for<'a,'b> Fn(&'a i32,&'b i32)->&'a i32>=Box::new(first);
            let mut g:Box<dyn FnMut(&i32)->&i32>=Box::new(|x|x);
            let h:Box<dyn Fn(&i32)->Option<&i32>>=Box::new(|x|Some(x));
            let n=9;
            println!("{} {} {}",*f(&7,&8),*g(&n),*h(&12).unwrap());
        }
    """
    runtime["boxed_field_elision"] = """
        struct Reader(Box<dyn Fn(&i32)->i32>);
        fn main(){
            let r=Reader(Box::new(|x|*x+1));
            let f:Box<dyn Fn(&'static i32)->&'static i32>=Box::new(|x|x);
            let n=7;
            println!("{} {}",(r.0)(&n),*f(&13));
        }
    """
    runtime["static_field_capture"] = """
        struct Int(i32);
        const I:Int=Int(7);
        const R:&Int=&I;
        struct Pair<'a>{x:&'static Int,y:&'a i32}
        fn f(p:&Pair)->impl Fn()->i32+'static {||p.x.0}
        fn main(){let n=5;let p=Pair{x:R,y:&n};let read=f(&p);println!("{}",read());}
    """
    runtime["ref_constant"] = """
        const FOO: &&&u32 = &&&42;
        fn f(x:&&&u32)->u32 {match x { &&&41=>1, FOO=>2, _=>3 }}
        fn main(){println!("{} {} {}",f(&&&41),f(FOO),f(&&&43));}
    """
    runtime["array_constant"] = """
        const A:&[Option<u8>;1]=&[Some(2)];
        fn f(x:&[Option<u8>;1])->u8{ match x { &[None]=>{0} A=>{9} &[Some(n)]=>n } }
        fn main(){println!("{} {} {}",f(&[None]),f(A),f(&[Some(4)]));}
    """
    runtime["opaque_array"] = """
        fn make()->[impl Copy + PartialOrd + std::fmt::Display;2]{[3u8,4u8]}
        fn main(){let a=make();println!("{} {} {} {}",a.len(),a[1],a[0]!=a[1],a[0]<a[1]);}
    """
    runtime["wrapped_array"] = """
        struct Row<T:?Sized>(T);
        fn make()->Row<[impl Copy + std::fmt::Display;2]>{Row([3u8,4u8])}
        fn main(){
            let a=make();
            let b=Row([5u8,7]);
            let view:&Row<[u8]>=&b;
            println!("{} {} {} {}",a.0.len(),a.0[0],view.0.len(),view.0[1]);
        }
    """
    runtime["opaque_bits"] = """
        use std::mem::transmute as cast;
        fn number() -> impl Sized {
            0x80000000u32
        }
        fn main() {
            unsafe {
                let a: f32 = cast(number());
                let b = cast::<f32, i32>(a);
                let c = core::mem::transmute::<_, f64>(0x3ff0000000000000u64);
                let d = std::mem::transmute::<_, usize>(-1isize);
                println!("{} {} {} {}", a.to_bits(), b, c.to_bits(), d);
            }
        }
    """
    runtime["copy_bits"] = """
        fn source() -> impl Copy {
            65u32
        }
        fn main() {
            let x = source();
            unsafe {
                let a = std::mem::transmute::<_, char>(x);
                let b = std::mem::transmute::<_, i32>(x);
                let c = std::mem::transmute::<u8, bool>(1);
                println!("{} {} {}", a, b, c);
            }
        }
    """
    runtime["scalar_bits"] = """
        use core::mem::transmute;
        fn main() {
            unsafe {
                let a = transmute::<u32, f32>(0x7fc00011u32);
                let b = transmute::<f32, u32>(a);
                let c = transmute::<i8, u8>(-2);
                let d = transmute::<i128, u128>(-1);
                let e = transmute::<bool, u8>(true);
                let f = transmute::<char, u32>('Z');
                println!("{} {} {} {} {}", b, c, d, e, f);
            }
        }
    """
    runtime["boxed_find"] = """
        struct Item {
            n: i32,
        }
        fn main() {
            let items = vec![
                Box::new(Item { n: 2 }),
                Box::new(Item { n: 5 }),
                Box::new(Item { n: 7 }),
            ];
            let hit = items
                .iter()
                .find(|x| {
                    let y: &&Box<Item> = unsafe { std::mem::transmute(x) };
                    println!("{}", y.n);
                    y.n == 5
                })
                .is_some();
            let miss = items.iter().find(|x| x.n == 11).is_none();
            println!("{} {} {}", hit, miss, items.len());
        }
    """
    runtime["record_predicates"] = """
        struct Item {
            n: i32,
        }
        fn main() {
            let values = vec![Item { n: 2 }, Item { n: 3 }];
            let position = values.iter().position(|x| x.n == 3);
            let all = values.iter().all(|x| x.n > 0);
            let any = values.iter().any(|x| x.n == 8);
            values.iter().find(|x| {
                println!("{}", x.n);
                x.n == 2
            });
            println!("{} {} {} {}", position.unwrap(), all, any, values[1].n);
        }
    """
    runtime["matches_scope"] = """
        fn main() {
            let mut n = 0;
            let hit = matches!({ n+=1; Some(n) }, Some(x) if x==1,);
            let miss = matches!(Some(2), None);
            println!("{} {} {} {}", n, hit, miss, matches!(3, 1 | 3,));
            let owned = Some(String::from("value"));
            println!("{} {}", matches!(owned, Some(_)), owned.unwrap());
            { macro_rules! matches { ($v:expr) => { $v+1 }; } println!("{}", matches!(3)); }
        }
    """
    runtime["nested_filter"] = """
        struct P { n:i32 }
        fn check(n:i32) -> i32 {
            let p = Some(P{n});
            if let Some(x @ P{n:2}) = p { x.n } else { 10 }
        }
        fn main() { println!("{} {}", check(2), check(3)); }
    """
    runtime["nested_copy"] = """
        #[derive(Copy, Clone)] struct C { v:i32 }
        struct Pair { c:C, n:i32 }
        fn main() {
            let p = Some(Pair { c:C{v:4}, n:3 });
            if let Some(whole @ Pair { c:mut field @ C{v}, .. }) = p {
                field.v = 20;
                println!("{} {} {}", whole.c.v, field.v, v);
            }
            match (Pair { c:C{v:1}, n:5 }) {
                mut z @ Pair { n, .. } => { z.n = 7; println!("{} {}", z.n, n); }
            }
        }
    """
    runtime["statement_forward"] = """
        macro_rules! choose { ($pat:pat) => {1}; ($s:stmt) => {2}; }
        macro_rules! relay { ($s:stmt) => {choose!($s)}; }
        fn main() { println!("{} {}", relay!(let n=2), relay!(3)); }
    """
    runtime["pattern_attribute"] = """
        struct Point { #[deprecated] x:i32, y:i32 }
        fn main() {
            let p = Point { x:10, y:20 };
            let Point { #[expect(deprecated)] x, .. } = p;
            println!("{} {}", x, p.y);
        }
    """
    runtime["local_lengths"] = """
        fn main() {
            let a: [u8; { let n=3usize; let k:&'_ usize=&n; *k+1 }] = [5; match || 9 { _f => 4 }];
            let b: [u8; { struct Local { #[rustfmt::skip] n:u16 } std::mem::size_of::<Local>() }] =
                [7; { let _ = || 12; let n=1usize; let n=n+1; ({let n=0usize; n})+n }];
            println!("{} {}", a.len(), b.len());
        }
    """
    runtime["temporary_variant_order"] = """
        fn note(n: i32) -> i32 { print!("{} ", n); n }
        fn change(a: i32, b: &mut Option<i32>, c: i32) -> i32 {
            match *b { Some(ref mut x) => { *x += a + c; *x }, None => 0 }
        }
        fn main() {
            let result = change(note(1), &mut Some(note(2)), note(3));
            println!("{}", result);
        }
    """
    runtime["copy_capture"] = """
        struct User { x:i32, y:i32, label:String }
        impl Drop for User {fn drop(&mut self){println!("drop {}",self.label);}}
        fn main(){
         let mut u=User{x:2,y:3,label:"hi".to_string()};
         let mut f=move||{u.x+=1;u.x+u.y};
         u.x=12;
         println!("{} {} {} {}", f(),f(),u.x,u.label);
        }
    """
    runtime["capture_release"] = """
        use std::rc::Rc;
        struct Owner(Rc<i32>);
        impl Drop for Owner {fn drop(&mut self){println!("dropped");}}
        fn main(){
         let f=Owner(Rc::new(8));
         { let c=move||println!("{:?}",f.0); c(); c(); }
         println!("after");
        }
    """
    runtime["tuple_eq"] = """
        fn make(i:i32)->(i32,i32,i32,i32,i32){println!("make {}",i);(1,2,3,4,i)}
        fn main(){
         assert_ne!(make(5),make(6));
         let a=("alpha","b","c","d","e");
         let b=("alpha","b","c","d","e");
         assert!(a==b);println!("{} {}",a.0,b.4);
         assert_eq!(((1,2),3),((1,2),3));
        }
    """
    runtime["field_drop"] = """
        struct Tag(i32);
        impl Drop for Tag{fn drop(&mut self){println!("drop {}",self.0);}}
        struct Pair(Tag,Tag);
        fn main(){
         let p=Pair(Tag(1),Tag(2));
         let f=||{let t=p.1;println!("{}",t.0);};
         f();
         println!("{}",p.0.0);
        }
    """
    runtime["pointer_method"] = """
        struct S(i32);
        fn add(x:i32) -> i32 { x+3 }
        fn neg(x:i32) -> i32 { -x }
        impl S {
            fn eval(&self, f:fn(i32)->i32) -> i32 { f(self.0)+f(1) }
            fn twice(&self, f:fn(i32)->i32) -> i32 { self.eval(f)+self.eval(f) }
            fn apply<T>(&self, f:fn(T)->T, x:T) -> T { f(x) }
            fn update(&mut self, f:fn(i32)->i32) { self.0=f(self.0); }
        }
        fn main() {
            let mut s=S(7);
            let f:fn(i32)->i32=match s.0 { 7=>add, _=>neg };
            println!("{} {} {}",s.twice(f),s.eval(|x|x*2),s.apply(add,39));
            s.update(neg);
            println!("{}",s.0);
        }
    """
    runtime["variant_constructor"] = """
enum Pair { Forward(String, String), Back(String, String) }
fn show(flag: bool) {
    let ctor = match flag { true => Pair::Forward, false => Pair::Back };
    let item = ctor(String::from("one"), String::from("two"));
    match item {
        Pair::Forward(a,b) => println!("{} {}",a,b),
        Pair::Back(a,b) => println!("{} {}",b,a),
    }
}
fn main() { show(true); show(false); }
"""
    runtime["typed_constructor"] = """
enum X { A(i32), B(i32) }
fn main() {
    let mut c: fn(i32)->X = X::A;
    if let X::A(n) = c(11) { println!("{}",n); }
    c = X::B;
    if let X::B(n) = c(17) { println!("{}",n); }
}
"""
    runtime["pointer_index"] = """
        use std::ops::Index;
        struct Slot<T>(T);
        fn add(x:i32)->i32{x+1}
        impl<T: Copy> Index<fn(T)->T> for Slot<T> {
            type Output=T;
            fn index(&self, f:fn(T)->T)->&T { let _=f(self.0); &self.0 }
        }
        struct Number(i32);
        impl Index<u8> for Number {
            type Output=i32;
            fn index(&self, key:u8)->&i32 { assert_eq!(key,42); &self.0 }
        }
        fn main(){
            let s=Slot(17);
            let n=Number(19);
            println!("{} {} {}",s[add],s[|x|x*3],n[42]);
        }
    """
    runtime["slice_ranges"] = """
        #![deny(unreachable_patterns)]
        const ZERO: &[u8] = b"\\x00";
        fn classify(s: &[u8]) -> i32 {
            match s {
                [] => 0,
                [1..128] if s[0] == 9 => 1,
                [1..128] => 2,
                ZERO => 3,
                [128..=255] => 4,
                [1..=4, .., 7..=9] => 5,
                [_, _, ..] => 6,
            }
        }
        fn main() {
            println!("{} {} {} {}", classify(&[]), classify(&[0]), classify(&[9]), classify(&[127]));
            println!("{} {} {} {}", classify(&[128]), classify(&[255]), classify(&[1,9]), classify(&[4,10]));
        }
    """
    runtime["option_layout"] = """
        use std::mem::{size_of, align_of, MaybeUninit};
        struct Wrap<T>(T);
        #[repr(align(8))]
        struct Aligned(bool);
        fn main() {
            println!("{} {} {} {}", size_of::<Option<()>>(), size_of::<Option<Option<()>>>(),
                size_of::<Option<Option<u32>>>(), align_of::<Option<u32>>());
            println!("{} {} {} {}", size_of::<Option<&u8>>(), size_of::<Option<Option<&u8>>>(),
                size_of::<Option<Wrap<bool>>>(), size_of::<Option<*const u8>>());
            println!("{} {} {} {}", size_of::<Option<MaybeUninit<bool>>>(), size_of::<Option<Aligned>>(),
                size_of::<Option<[bool; 4]>>(), size_of::<Option<[bool; 0]>>());
            println!("{} {} {} {}", size_of::<Option<String>>(), size_of::<Option<Option<Vec<i32>>>>(),
                size_of::<Option<&str>>(), size_of::<Option<Option<&str>>>());
        }
    """
    runtime["generic_path"] = """
        struct Foo<T> { x: T }
        struct S<T>(T);
        fn main() {
            let f = Some(Foo { x: 42 }).map(|a| a as Foo::<i32>);
            let g: Foo::<i32> = f.unwrap();
            let s: S::<i32> = S::<i32>(g.x);
            println!("{}", s.0);
        }
    """
    runtime["enum_last_use"] = """
        #[derive(Debug)]
        enum Pair { Both(u16, u16) }
        fn update(mut c: Pair) -> Pair {
            let Pair::Both(ref mut x, ref mut y) = c;
            *x += 3;
            let Pair::Both(ref mut a, _) = c;
            let r = &mut *a;
            *r += 7;
            *y = 19;
            println!("{:?}", c);
            let Pair::Both(ref mut n, _) = c;
            let mut inc = || { *n += 3; };
            inc();
            inc();
            c
        }
        fn main() {
            let mut c = update(Pair::Both(1, 2));
            let Pair::Both(ref mut x, _) = c;
            let x = { *x += 4; *x };
            println!("{} {:?}", x, c);
            for i in 0..4 {
                let Pair::Both(ref mut a, _) = c;
                if i == 2 { *a += 5; continue; }
                *a += 1;
                println!("{:?}", c);
            }
            println!("{:?}", c);
        }
    """
    runtime["enum_field_captures"] = """
        #[derive(Debug)]
        enum Pair<T> { Both(T, T) }
        fn main() {
            let mut c = Pair::Both(1u16, 2u16);
            let mut right = || { let Pair::Both(_, ref mut b) = c; *b += 20; };
            let mut left = |x| { let Pair::Both(ref mut a, _) = c; *a = x; right(); };
            left(10);
            left(380);
            println!("{:?}", c);
            {
                let Pair::Both(ref a, ref mut b) = c;
                *b += *a;
            }
            println!("{:?}", c);
        }
    """
    runtime["struct_parameters"] = """
        struct Pair<'a, 'b> { left: &'a i32, right: &'b i32 }
        fn pick<'a, 'b>(Pair { left: x, .. }: Pair<'a, 'b>) -> &'a i32 { x }
        struct Point<T> { x: T, y: T }
        fn sum(Point::<i32> { x: mut a, y }: Point<i32>) -> i32 { a += 1; a + y }
        struct Pt(i32, i32);
        struct Line { a: Pt, b: Pt }
        fn add(&Line { a: Pt(x, y), b: Pt(z, ..) }: &Line) -> i32 { x + y + z }
        fn main() {
            let a = 9;
            let b = 10;
            println!("{}", *pick(Pair { left: &a, right: &b }));
            println!("{}", sum(Point { x: 4, y: 6 }));
            println!("{}", add(&Line { a: Pt(1, 2), b: Pt(3, 4) }));
        }
    """
    runtime["block_module"] = """
        mod t { pub fn get() -> u32 { 99 } }
        fn main() {
            println!("{}", t::get());
            mod t {
                enum E { On(u32), Off }
                static C: E = E::On(7);
                pub fn get() -> u32 { match C { E::On(n) => n, E::Off => 0 } }
            }
            { mod t { pub fn get() -> u32 { 33 } } println!("{}", t::get()); }
            println!("{} {}", t::get(), crate::t::get());
        }
    """
    runtime["static_table"] = """
        enum Tag { Off, On(u32) }
        static TABLE: [(u8, Tag); 3] = [(1, Tag::Off), (2, Tag::On(9)), (3, Tag::On(12))];
        fn decode(i: usize) -> u32 {
            match TABLE[i] { (k, Tag::On(n)) => n + k as u32, _ => 0 }
        }
        fn fill(x: &mut Option<i32>) -> i32 { *x = Some(42); x.unwrap() }
        fn main() { println!("{} {} {} {}", decode(1), decode(0), decode(2), fill(&mut None)); }
    """
    runtime["guarded_variant_loans"] = """
        fn update(x: &mut Result<(u32, u32), (u32, u32)>) -> u32 {
            match *x {
                Ok((ref mut v, _)) | Err((_, ref mut v)) if *v > 0 => { *v += 10; *v }
                _ => 0
            }
        }
        fn main() {
            let mut a: Result<(u32, u32), (u32, u32)> = Ok((3, 4));
            let mut b: Result<(u32, u32), (u32, u32)> = Err((3, 4));
            let mut c: Result<(u32, u32), (u32, u32)> = Err((8, 0));
            println!("{} {} {}", update(&mut a), update(&mut b), update(&mut c));
            println!("{:?} {:?} {:?}", a, b, c);
            let mut z = Some(5);
            match z { Some(ref mut x) => { *x += 9; }, None => () }
            println!("{:?}", z);
        }
    """
    runtime["reordered_variant_loans"] = """
        fn edit(x: &mut Result<(i32, i32), (i32, i32)>) -> i32 {
            match *x {
                Ok((ref mut a, ref mut b)) | Err((ref mut b, ref mut a)) => {
                    *a += 4;
                    *b -= 1;
                    return *a;
                }
            }
        }
        fn main() {
            let mut x: Result<(i32, i32), (i32, i32)> = Err((2, 7));
            let n = edit(&mut x);
            println!("{} {:?}", n, x);
        }
    """
    runtime["recursive_callback"] = """
        fn apply<F: Fn(i32) -> i32>(n:i32, x:i32, f:F) -> i32 {
            if n == 0 { x } else { apply(n-1, f(x), f) }
        }
        fn double(x:i32) -> i32 { x * 2 }
        fn main() {
            let a = apply(4, 3, double);
            let b = apply(3, 4, |x| x + 1);
            println!("{} {}", a, b);
        }
    """
    runtime["loop_move_reinit"] = """
        struct S { n:i32 }
        impl Drop for S { fn drop(&mut self) { println!("{}", self.n); } }
        fn main() {
            let mut g = S { n:1 };
            let mut i = 0;
            loop {
                if i == 3 { break; }
                let h = g;
                i += 1;
                if i > 0 { g = S { n:i+1 }; continue; }
                loop {}
            }
            let last = g;
            g = last;
        }
    """
    runtime["divergent_write"] = """
        fn test(b:bool) {
            let v = 1;
            if b { loop { continue; } v = 2; }
            println!("{}", v);
        }
        fn main() { test(false); }
    """
    runtime["opaque_const"] = WIDTH + """
        trait Other { const N:usize; }
        impl Other for u8 { const N:usize=11; }
        const fn make()->impl Width { 9u8 }
        const fn twice(n:usize)->usize { n * 2 }
        const COUNT:usize = twice(width(make()));
        #[repr(usize)] enum Code { Start = width(make()), End }
        fn ratio()->&'static usize { &(100 / COUNT) }
        fn main() {
            let values = [3u8; width(make())];
            println!("{} {} {} {}", values.len(), COUNT, Code::End as usize, ratio());
        }
    """
    runtime["opaque_layout"] = """
        fn make()->impl Sized { 9u32 }
        struct Buffer { bytes:[u8; width(make)] }
        const fn width<T>(_:fn()->T)->usize { std::mem::size_of::<T>() }
        fn main(){ let b=Buffer {bytes:[0;4]}; println!("{}",b.bytes.len()); }
    """
    runtime["opaque_match"] = """
        trait Key:Copy { const N:u8; }
        impl Key for () { const N:u8=0; }
        const fn make()->impl Key {}
        const fn key<T:Key>(_:T)->u8 { <T as Key>::N }
        const ZERO:u8=key(make());
        fn classify(n:u8)->u8 { match n {ZERO=>3,1.. =>7} }
        fn main(){ println!("{} {}",classify(0),classify(255)); }
    """
    runtime["discard_closure"] = """
        fn main() {
            let mut values = Vec::new();
            |x: u8| values.push(x);
            let mut n = 1;
            drop(|| { n += 100; });
            if let text = "unused" { drop(|_: ()| drop(text)); }
            move || println!("{}", n);
            n += 2;
            println!("{} {}", values.len(), n);
        }
    """
    runtime["borrowed_drop"] = """
struct Watch<'a>(&'a i32);
impl Drop for Watch<'_> {fn drop(&mut self){println!("drop {}", *self.0);}}
fn main(){let mut x=3; let a=Watch(&x); drop(a); x=5; let b=Watch(&x);println!("end");}
"""
    runtime["replace_drop"] = """
struct Tag(i32);
impl Drop for Tag { fn drop(&mut self){println!("drop {}",self.0);} }
fn make()->Tag { println!("make"); Tag(2) }
fn main(){let mut t=Tag(1); t=make(); println!("live {}",t.0);}
"""
    runtime["loop_drop"] = """
struct Guard<'a>(&'a mut i32);
impl Drop for Guard<'_> { fn drop(&mut self){*self.0+=1;} }
fn main(){
    let mut n=0;
    {
        let mut guard=Guard(&mut n);
        for _ in 0..3 {
            drop(guard);
            println!("{}",n);
            n+=2;
            guard=Guard(&mut n);
        }
    }
    println!("{}",n);
}
"""
    runtime["array_bound"] = """
trait Array {type Item;fn size()->usize;}
impl<T> Array for [T;2]{type Item=T;fn size()->usize{2}}
fn count<A:Array>()->usize{ A::size() * std::mem::size_of::<A::Item>() }
fn main(){println!("{} {}",count::<[i32;2]>(),count::<[u16;2]>());}
"""
    runtime["generic_owner"] = """
trait Array {type Item;}
impl<T> Array for [T;2]{type Item=T;}
struct Store<A:Array>(A);
impl<A:Array> Store<A>{
    fn make()->usize{std::mem::size_of::<A>()}
    fn size<B>()->usize{std::mem::size_of::<B>()}
}
fn main(){println!("{} {}",Store::<[i32;2]>::make(),Store::<[i32;2]>::size::<u16>());}
"""
    runtime["generic_drop"] = """
use std::fmt::Display;
struct Tag<T: Display>(T);
impl<T: Display> Drop for Tag<T> {
    fn drop(&mut self) { println!("drop {}",self.0); }
}
fn main() {
    let a = Tag(1u32);
    let b = Tag(true);
    drop(a);
    println!("scope");
}
"""
    runtime["transparent"] = """
#[repr(transparent)] struct Word(u32);
fn main(){ println!("{} {}",std::mem::size_of::<Word>(),std::mem::align_of::<Word>()); }
"""
    runtime["custom_ordering"] = """
use std::cmp::Ordering;
#[derive(PartialEq,Eq)] struct Key(i32);
impl PartialOrd for Key {
    fn partial_cmp(&self, other:&Self)->Option<Ordering>{Some(self.cmp(other))}
    fn lt(&self, other:&Self)->bool{println!("lt");self.0>other.0}
}
impl Ord for Key {
    fn cmp(&self, other:&Self)->Ordering{other.0.cmp(&self.0)}
}
fn main(){
    let a=Key(2);let b=Key(1);
    println!("{} {} {} {}", a<b,a<=b,a>b,a>=b);
    println!("{}", a.cmp(&b)==Ordering::Less);
    println!("{}", (0.0f64/0.0f64).partial_cmp(&1.0f64).is_none());
}
"""
    runtime["unordered"] = """
use core::cmp;
#[derive(PartialEq)] struct X(i32);
impl PartialOrd for X {
    fn partial_cmp(&self,other:&Self)->Option<cmp::Ordering>{None}
}
fn main(){
    let a=X(1);let b=X(2);
    println!("{} {} {} {}",a<b,a<=b,a>b,a>=b);
}
"""
    runtime["custom_equality"] = """
#[derive(Debug)] struct Key<T>(T, i32);
impl<T: PartialEq> PartialEq for Key<T> {
    fn eq(&self, other:&Self)->bool { self.0 == other.0 }
}
impl<T: Eq> Eq for Key<T> {}
impl PartialEq<i32> for Key<i32> {
    fn eq(&self, other:&i32)->bool { self.0 == *other }
    fn ne(&self, other:&i32)->bool { println!("ne"); self.0 != *other }
}
fn same<T:Eq>(a:T,b:T)->bool { a==b }
fn main(){
    let a=Key(7i32,1);
    let b=Key(7i32,2);
    assert_eq!(a,b);
    assert_ne!(a,8i32);
    assert!(a!=8i32);
    println!("{} {} {}",a==7i32, a!=b, same(a,b));
}
"""
    runtime["generic_format"] = """
use std::fmt;
struct Wrap<T>(T);
impl<T: Default> Default for Wrap<T> {
    fn default()->Self { Wrap(T::default()) }
}
impl<T: fmt::Debug> fmt::Debug for Wrap<T> {
    fn fmt(&self, f:&mut fmt::Formatter<'_>)->fmt::Result { write!(f, "Wrap({:?})", self.0) }
}
impl<T: fmt::Display> fmt::Display for Wrap<T> {
    fn fmt(&self, f:&mut fmt::Formatter<'_>)->fmt::Result { write!(f, "show {}", self.0) }
}
fn main() {
    let x: Wrap<i32> = Default::default();
    println!("{} {:?} {:?}", x, x, Wrap(true));
}
"""
    runtime["integer_context"] = """
fn echo<T>(n:T)->T { n }
fn width<T>(_:T)->usize { 7 }
fn main() {
    let lo = -9223372036854775808;
    let mut n = 0;
    n = echo::<i64>(lo);
    let x = 5000000000;
    let y: i64 = -x;
    let mut z = 0;
    z += width(false);
    let v: Vec<_> = vec![5000000000];
    let w = echo::<Vec<u64>>(v);
    println!("{} {} {} {}", n, y, z, w[0]);
}
    """
    runtime["range_guards"] = """
        fn next(n:&mut i32)->i32 { *n += 1; *n }
        fn main(){
            let mut n=0;
            if let x @ 1..=2 = next(&mut n) { println!("{}", x); }
            while let 2..=3 = next(&mut n) { println!("{}", n); }
            let r = match 2 { 1..=3 | 2..=4 if next(&mut n)==6 => 7, _=>0 };
            println!("{} {}", n, r);
            let u8::MIN..=u8::MAX = 1u8;
            let v = match (0, 255) { (u16::MIN, u8::MAX)=>1, _=>0 };
            println!("{}",v);
        }
    """
    runtime["whole_patterns"] = """
        struct A(i32);
        fn main() {
            let x=A(1);
            match x { ref y @ A(a) => println!("{}",y.0+a) }
            println!("{}",x.0);
            let mut i=0;
            match {i+=1;Some(i)} {
                v @ Some(n) if n>0 => println!("{}",v.unwrap()+n),
                _=>{}
            }
            println!("{}",i);
            let mut pair @ (a,b)=(1,2);
            pair.0=9;
            println!("{} {} {}",pair.0,a,b);
            let item @ Some(n) = Some(3) else {return};
            println!("{} {}",item.unwrap(),n);
        }
    """
    runtime["variant_equality"] = """
        fn main() {
            let a=Some(4);
            let b:Result<i32,i32>=Ok(4);
            println!("{} {} {}",a==Some(4),a!=None,b!=Err(4));
        }
    """
    runtime["array_into"] = """
        struct Source;
        impl Into<[usize; 2]> for Source { fn into(self) -> [usize; 2] { [3, 7] } }
        impl Into<&'static [usize; 2]> for Source { fn into(self) -> &'static [usize; 2] { &[5, 9] } }
        struct Pair<T>(T);
        fn main() {
            let Pair([a, b]) = Pair(Source.into());
            let [x,y]: [usize; _] = Source.into();
            assert_eq!(x+y, 10);
            let &[c, d] = Source.into();
            let [e, f]: &[usize; _] = Source.into();
            let [g, h] = <Source as Into<&'static [usize; 2]>>::into(Source);
            println!("{} {} {} {} {} {} {} {}", a, b, c, d, *e, *f, *g, *h);
        }
    """
    runtime["record_array"] = """
        struct Data { a: [i32; 3], b: i32 }
        fn main() {
            let Data { a: [a, .., c], b } = Data { a: [4, 5, 6], b: 1 };
            println!("{} {} {}", a, b, c);
        }
    """
    runtime["arc_patterns"] = """
        use std::sync::Arc;
        fn dispose(_: Arc<i32>) {}
        fn pass(x: Arc<i32>) -> Arc<i32> { x }
        fn main() {
            let x = Arc::new(4);
            let o = Some(x.clone());
            match o { Some(ref z) => assert_eq!(**z,4), None => panic!() }
            match o { Some(_) => (), None => panic!() }
            assert_eq!(Arc::strong_count(&x),2);
            match o { Some(z) => dispose(z), None => panic!() }
            assert_eq!(Arc::strong_count(&x),1);
            let o = Some(pass(x.clone()));
            if let Some(z) = o { assert_eq!(*z,4); }
            assert_eq!(Arc::strong_count(&x),1);
            let o = Some(x.clone());
            let y = o.unwrap();
            drop(y);
            assert_eq!(Arc::strong_count(&x),1);
            { let unused = Some(x.clone()); }
            assert_eq!(Arc::strong_count(&x),1);
        }
    """
    runtime["arc_extraction"] = """
        use std::sync::Arc;
        fn borrowed(o: Option<Arc<i32>>) {
            match &o { Some(a) => assert_eq!(**a,3), None => () }
        }
        fn check(x: &Arc<i32>) {
            let o = Some(x.clone());
            let Some(ref z) = o else { return };
            assert_eq!(**z,3);
            drop(o);
        }
        fn main(){
            let x = Arc::new(3);
            check(&x);
            borrowed(Some(x.clone()));
            let mut o = Some(x.clone());
            while let Some(a) = o.take() { assert_eq!(*a,3); }
            assert_eq!(Arc::strong_count(&x),1);
            let o = Some(x.clone());
            let Some(a) = o else { return };
            drop(a);
            let o = Some(x.clone());
            let f = move || drop(o);
            f();
            assert_eq!(Arc::strong_count(&x),1);
        }
    """
    runtime["arc_print_drop"] = """
        use std::sync::Arc;
        fn show(){ println!("ready"); }
        fn main(){
            let x = Arc::new(3);
            let r = &*x;
            show();
            println!("{}", r);
            eprintln!("{}", r);
            drop(x);
        }
    """
    runtime["shared_capture"] = """
        use std::sync::Arc;
        fn once<F: FnOnce()>(f: F) { f() }
        fn twice<F: Fn()>(f: F) { f(); f() }
        fn ignore<F: FnOnce()>(_: F) {}
        fn main() {
            let x = Arc::new(17);
            let y = x.clone();
            once(move || { assert_eq!(*y,17); drop(y); });
            assert_eq!(Arc::strong_count(&x),1);
            let y = x.clone();
            twice(move || { assert_eq!(*y,17); });
            assert_eq!(Arc::strong_count(&x),1);
            let y = x.clone();
            ignore(move || drop(y));
            assert_eq!(Arc::strong_count(&x),1);
            let y = x.clone();
            let f = || drop(y);
            f();
            assert_eq!(Arc::strong_count(&x),1);
            {
                let y = x.clone();
                let read = move || *y;
                assert_eq!(read(),17);
                assert_eq!(Arc::strong_count(&x),2);
            }
            assert_eq!(Arc::strong_count(&x),1);
            let y = x.clone();
            std::thread::spawn(move || drop(y)).join().unwrap();
            assert_eq!(Arc::strong_count(&x),1);
        }
    """
    runtime["boxed_capture"] = """
        use std::sync::Arc;
        fn main() {
            let x = Arc::new(3);
            let y = x.clone();
            let f = Box::new(move || *y);
            let g = f;
            assert_eq!(g(),3);
            drop(g);
            assert_eq!(Arc::strong_count(&x),1);
            let inc = Box::new(|n| n+1);
            assert_eq!(inc(2),3);
        }
    """
    runtime["record_callbacks"] = """
        struct Pair<A,B> { left: A, right: B }
        struct Wrapper<F: Fn(i32) -> i32>(F);
        fn apply<F: Fn(i32) -> i32>(f: F) -> i32 { f(4) }
        fn main() {
            let left = |x, y| x + y;
            let p = Pair { left, right: |x| x * 2 };
            let Pair { left, right } = p;
            let w = Wrapper(|x| x + 3);
            let n = (w.0)(9);
            let Wrapper(g) = w;
            println!("{} {} {} {}", left(2u32, 6), right(4i32), n, apply(g));
        }
    """
    runtime["associated_patterns"] = """
        trait Zero { const ZERO: Self; }
        impl Zero for i32 { const ZERO: Self = 0; }
        trait Code { const N: usize; }
        impl<T> Code for T { const N: usize = 10; }
        fn small(n: i32) -> bool { match n { Zero::ZERO..=2 => true, _ => false } }
        fn hit<T>(n: usize) -> bool { match n { <T as Code>::N => true, _ => false } }
        fn main() {
            println!("{} {} {} {} {}", small(-1), small(0), small(3), hit::<u32>(10), hit::<bool>(12));
        }
    """
    runtime["shared_tuple_binding"] = """
        fn main() {
            let mut pair = (3, 4);
            let (a, b) = &pair;
            let (nested,) = &(&5,);
            println!("{} {} {}", *a, *b, **nested);
            pair.0 = 8;
            println!("{}", pair.0);
        }
    """
    runtime["alternative_bindings"] = """
        enum E { A(u8, i32), B(i32, u8) }
        fn unpack(x: E) -> i32 {
            let (E::A(a,b) | E::B(b,a)) = x;
            a as i32 + b
        }
        fn pick(x: (i32,i32)) -> i32 {
            let f = || { let ((0..5,a) | (a,_)) = x; a };
            f()
        }
        fn select(x: (&[u32],u32,u32)) -> u32 {
            let (([],a,_) | ([_,..],_,a)) = x;
            a
        }
        fn main() {
            println!("{} {}", unpack(E::A(2,3)), unpack(E::B(8,9)));
            println!("{} {}", pick((3,5)), pick((7,3)));
            println!("{} {}", select((&[],3,4)), select((&[1],3,4)));
            let x @ mut y = 42;
            y += 1;
            println!("{} {}", x, y);
            if let Some([b'@', tail @ ..]) = Some(b"@abc123") { println!("{}", tail.len()); }
        }
    """
    runtime["delayed_writes"] = """
        fn forward(v: &isize) -> &isize {
            let n;
            match v { x => { n = x; } }
            n
        }
        enum Wrap<'a> { V(&'a isize) }
        fn pick(b: bool) -> u32 {
            let n;
            match b { true => n = 3u32, false => { n = 8; } }
            n
        }
        fn main() {
            let mut n: u32;
            let source = 4;
            n = source;
            n += pick(true) + pick(false);
            let mut x = 3;
            let y = Wrap::V(&x);
            let z: &isize;
            match y { Wrap::V(a) => { z = a; } }
            println!("{} {}", n, *forward(z));
            x = 7;
            println!("{}", x);
        }
    """
    runtime["conditional_default"] = """
        trait Good {}
        impl Good for i32 {}
        trait Super<T> { fn run(&self) where T: Good { println!("called"); } }
        impl<T> Super<T> for i32 {}
        fn main() { let x: &dyn Super<i32> = &1; x.run(); }
    """
    runtime["typed_constant"] = """
        struct Wrapper<T>(T);
        struct Output;
        impl<T> From<Wrapper<T>> for Output { fn from(_: Wrapper<T>) -> Self { Output } }
        trait Value { const N: i32; }
        impl<T> Value for Wrapper<T> where Self: Into<Output> { const N: i32 = 37; }
        impl<T> Wrapper<T> { const RESULT: i32 = <Wrapper<T> as Value>::N; }
        fn main() { println!("{}", Wrapper::<u8>::RESULT); }
    """
    runtime["boxed_argument"] = """
fn apply<F:Fn(i32)->i32, G: Fn(Box<F>)->i32>(g:G, f:Box<F>)->i32 {g(f)}
fn main() {
   let n = apply(|f| (*f)(4), Box::new(|x| x+3));
   println!("{}",n);
}
"""
    runtime["callback_pair"] = """
fn pair<A: FnOnce() -> R + Send, B: FnOnce() -> S + Send, R: Send, S: Send>(a:A,b:B) -> (R,S) {
    (a(), b())
}
fn main() {
    let x = 40;
    let ((n, flag), c): (_, char) = pair(|| (x + 2, true), || 'Z');
    println!("{} {} {}",n,flag,c);
}
"""
    runtime["mixed_callbacks"] = """
fn run<F: Fn(i32)->i32, G: FnMut(bool)->i32>(f:F,mut g:G) -> i32 { f(1) + g(true) + f(2) + g(false) }
fn main() {
    let mut count=0;
    let offset=3;
    let n = run(|x| x+offset, |flag| {count+=1; if flag {10} else {20}});
    println!("{} {}",n,count);
}
"""
    runtime["match_inference"] = r"""
fn load<T:Default>() -> Option<T> { Some(T::default()) }
fn get<T:Default>() -> T { T::default() }
fn main(){
    if let Some(tag) = load() {
        match &tag { b"YES" => println!("yes"), b"\0\0\0" => println!("zero"), _ => {} }
    }
    let flag = get();
    match flag { true => println!("yes"), false => println!("no") }
}
"""
    runtime["integer_pair_ranges"] = """
fn classify(x:i8,y:i8)->i32 {
    match (x,y) {
        (0, _) => 1,
        (..=-1, ..=0) => 2,
        (1.., 0..) => 3,
        (1.., ..=-1) | (..=-1, 1..) => 4,
    }
}
fn main(){
    let mut i = -128i32;
    while i < 128 {
        let mut j = -128i32;
        while j < 128 {
            let n = classify(i as i8,j as i8);
            let expected = if i == 0 {1} else if i < 0 && j <= 0 {2} else if i > 0 && j >= 0 {3} else {4};
            assert_eq!(n, expected);
            j+=1;
        }
        i+=1;
    }
    println!("{}",i);
}
"""
    runtime["slice_variants"] = """
enum Event { Start, Data(i32), End }
fn score(events:&[Event]) -> i32 {
    match events {
        [Event::Start, .., Event::Data(n)] if *n > 0 => *n,
        [Event::Data(a), Event::Data(b), ..] => *a + *b,
        [Event::End | Event::Start] => -1,
        _ => 0
    }
}
fn last(v:&[Option<i32>])->i32 {
    let [.., Some(n)] = v else { return 0; };
    *n
}
fn main() {
    let values=vec![Event::Start,Event::End,Event::Data(7)];
    println!("{} {} {}", score(&values), score(&values[..1]), score(&values[..0]));
    println!("{} {}", score(&[Event::Data(3),Event::Data(5)]), score(&[Event::Start,Event::Data(-1)]));
    println!("{} {} {}", last(&[None, Some(9)]), last(&[None]), last(&[]));
}
"""
    runtime["associated_pattern"] = """
#![deny(dead_code)]
#[derive(PartialEq, Eq)]
pub enum State { Empty, Ready(u8), Pending(Vec<u8>) }
impl State {
    const OK: Self = Self::Ready(7);
    const OFF: State = State::Empty;
    const LOW: u16 = 2;
}
fn classify(s:State)->i32 {
    match s { State::OK => 1, State::OFF => 2, _ => 3 }
}
fn main(){
    println!("{} {} {}", classify(State::OK), classify(State::OFF), classify(State::Ready(8)));
    println!("{}", match 3 { State::LOW..5 => 4, _ => 5 });
}
"""
    runtime["constant_pattern"] = """
        fn classify(i:i32)->i32 { match i { key => 2, _ => 1 } }
        const key:i32=4;
        fn main() { println!("{} {}", classify(4), classify(0)); }
    """
    for name, source in {**VALID, **{k: v[0] for k, v in INVALID.items()}, **runtime}.items():
        execute = name in runtime
        path = work / f"{name}.rs"
        path.write_text(source if execute else source + " fn main(){}", encoding="utf-8")
        outputs = []
        for candidate in (False, True):
            binary = work / ("translated" if candidate else "rust")
            if candidate:
                cmd = [driver, "build" if execute else "check", path]
            else:
                cmd = ["rustc", "--edition=2021", "-Awarnings", path]
                if not execute:
                    cmd.append("--emit=metadata")
            if execute:
                cmd.extend(["-o", binary])
            check = subprocess.run(cmd, cwd=work, capture_output=True, timeout=60)
            if check.returncode != int(name in INVALID) or (
                    candidate and name in INVALID and INVALID[name][1].encode() not in check.stderr):
                raise AssertionError((name, cmd[0], check.returncode, check.stderr))
            if execute:
                native = subprocess.run([binary], cwd=work, capture_output=True, timeout=5, check=True)
                outputs.append((native.stdout, native.stderr))
        if outputs and outputs[0] != outputs[1]:
            raise AssertionError((name, outputs))
    print(f"upstream regressions: {len(VALID)} valid, {len(INVALID)} invalid, {len(runtime)} runtime matches")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tetanus-upstream-cases-") as tmp:
        run(args.driver.resolve(), Path(tmp))
