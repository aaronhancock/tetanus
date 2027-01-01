"""Check trait resolution before specialization and at integer call sites."""

import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

# Every pair differs in one obligation that rustc checks even if no
# concrete caller instantiates the function.
BUILD = """
trait Build<T> { fn build<U>(n:T, other: U) -> Self; }
struct A(u32);
impl Build<u32> for A { fn build<U>(n:u32, _: U) -> Self { A(n) } }
"""

RECURSIVE = """
unsafe impl<T: Send> Send for Link<T>{}
struct Link<T>{ptr:*const T}
struct Node<V>{val:V, next:Link<Node<V>>}
fn check<T:Send>(){}
"""

INDEX_ROW = """
struct Row([i32;2]);
impl std::ops::Index<usize> for Row {
    type Output=i32;
    fn index(&self,i:usize)->&i32 { &self.0[1-i] }
}
trait Read<T>: core::ops::Index<usize, Output=T> {
    fn read_at(&self,i:usize)->&T { &self[i] }
}
"""

CALLBACK_OUTPUT = """
trait Source { type Item; fn take(self) -> Self::Item; }
struct Middle(u32);
impl Source for Middle {
    type Item = u32;
    fn take(self) -> Self::Item { self.0 }
}
trait Callback { type Out; fn run(self) -> Self::Out; }
impl<T, S, F> Callback for F where S: Source<Item = T>, F: FnOnce() -> S {
    type Out = T;
    fn run(self) -> Self::Out { self().take() }
}
fn factory() -> Middle { Middle(42) }
fn run<F: Callback<Out = u32>>(f: F) -> u32 { f.run() }
"""

CONDITIONAL_UNPIN = """
struct Wrap<T>(T);
struct Origin<T>(T);
impl<T: Copy> Unpin for Origin<T> {}
trait Pick { type Actual; }
struct Helper<T>(T);
impl<T> Pick for Helper<T> { type Actual = T; }
impl<T> Unpin for Wrap<T> where <Helper<Origin<T>> as Pick>::Actual: Unpin {}
fn need<T: Unpin>(_: T) {}
"""

SHARED_UNPIN = """
use std::sync::Arc;
struct Origin<T>(T);
impl<T: Copy> Unpin for Origin<T> {}
"""

PAIRS = {
    "explicit_type_argument_must_outlive_named_lifetime": (
        "fn require<'a, T: 'a>() {} "
        "fn direct<'a, T: 'a>() { require::<'a, T>(); } "
        "fn implied<'a, T>(_: &'a T) { require::<'a, T>(); } "
        "fn returned<'a, T>() -> &'a T { require::<'a, T>(); loop {} }",
        "fn require<'a, T: 'a>() {} fn missing<'a, T>() { require::<'a, T>(); }",
        "type argument 'T' must outlive 'a",
    ),
    "grouped_self_import_selects_type_namespace": (
        "mod parent { pub mod both { pub fn work() {} } pub fn both() {} } "
        "use parent::both::{self}; fn use_path() { both::work(); }",
        "mod parent { pub mod both {} pub fn both() {} } "
        "use parent::both::{self}; fn use_path() { both(); }",
        "unknown function 'both'",
    ),
    "grouped_self_import_excludes_tuple_constructor": (
        "mod parent { pub struct Entry(pub u8); } "
        "use parent::Entry::{self}; fn check() { let _: Option<Entry> = None; }",
        "mod parent { pub struct Entry(pub u8); } "
        "use parent::Entry::{self}; fn check() { let _ = Entry(1); }",
        "constructor is unavailable through a type-only import",
    ),
    "explicit_mutable_argument_overlaps_next_argument": (
        "use std::ops::AddAssign; fn f<T: AddAssign + Copy>(mut x: T, y: T) { "
        "<T as AddAssign>::add_assign(&mut x, y); x += x; }",
        "use std::ops::AddAssign; fn f<T: AddAssign + Copy>(mut x: T) { "
        "<T as AddAssign>::add_assign(&mut x, x); }",
        "while an explicit mutable call argument is live",
    ),
    "explicit_mutable_receiver_overlaps_next_argument": (
        "use std::ops::AddAssign; fn f<T: AddAssign + Copy>(mut x: T, y: T) { (&mut x).add_assign(y); }",
        "use std::ops::AddAssign; fn f<T: AddAssign + Copy>(mut x: T) { (&mut x).add_assign(x); }",
        "while an explicit mutable call argument is live",
    ),
    "trait_pattern_requires_body": (
        "trait Sum { fn sum((x, y): (u8, u8)) -> u8 { x + y } }",
        "trait Sum { fn sum((x, y): (u8, u8)) -> u8; }",
        "patterns require a trait method body",
    ),
    "conditional_unpin": (
        CONDITIONAL_UNPIN + "fn check() { need(Wrap(42u32)); }",
        CONDITIONAL_UNPIN + "fn check() { need(Wrap(String::new())); }",
        "Unpin",
    ),
    "unpin_owner": (
        "struct Local; impl core::marker::Unpin for Local {}",
        "impl core::marker::Unpin for i32 {}",
        "expected local type",
    ),
    "unpin_safety": (
        "struct Local; impl Unpin for Local {}",
        "struct Local; unsafe impl Unpin for Local {}",
        "does not allow unsafe impl",
    ),
    "unpin_shared_owner": (
        SHARED_UNPIN + "fn check() where Arc<Origin<String>>: Unpin {}",
        SHARED_UNPIN + "fn check() where Vec<Origin<String>>: Unpin {}",
        "unsatisfied where clause",
    ),
    "projected_default": (
        "struct Owner; trait Source<'a>{type Item;} impl<'a> Source<'a> for Owner{type Item=i32;}"
        "fn f(){let _:i32=<Owner as Source>::Item::default();}",
        "struct Owner; struct Item; trait Source<'a>{type Item;} impl<'a> Source<'a> for Owner{type Item=Item;}"
        "fn f(){let _=<Owner as Source>::Item::default();}",
        "unknown associated item",
    ),
    "projected_undeclared_lifetime": (
        "struct Owner; trait Source<'a>{type Item;} impl<'a> Source<'a> for Owner{type Item=i32;}"
        "fn f<'a>(){let _:i32=<Owner as Source<'a>>::Item::default();}",
        "struct Owner; trait Source<'a>{type Item;} impl<'a> Source<'a> for Owner{type Item=i32;}"
        "fn f(){let _:i32=<Owner as Source<'a>>::Item::default();}",
        "undeclared lifetime",
    ),
    "transitive_callback_output": (
        CALLBACK_OUTPUT + "fn check() { let _ = run(factory); }",
        CALLBACK_OUTPUT.replace("u32", "u8", 2) +
        "fn check() { let _ = run(factory); }",
        "unsupported or unsatisfied bound",
    ),
    "index_output": (
        INDEX_ROW + "impl Read<i32> for Row {}",
        INDEX_ROW + "impl Read<u8> for Row {}",
        "implement Index",
    ),
    "index_associated_name": (
        "trait Read: std::ops::Index<usize,Output=i32>{}",
        "trait Read: std::ops::Index<usize,Item=i32>{}",
        "unknown associated type",
    ),
    "index_default_method": (
        "trait Read:std::ops::Index<usize,Output=i32>{fn at(&self,i:usize)->&i32{&self[i]}}",
        "trait Read{fn at(&self,i:usize)->&i32{&self[i]}}",
        "indexing requires Self",
    ),
    "index_key": (
        "fn get<T:std::ops::Index<u8,Output=i32>>(x:&T,i:u8)->i32{x[i]}",
        "fn get<T:std::ops::Index<u8,Output=i32>>(x:&T,i:usize)->i32{x[i]}",
        "indexing requires T",
    ),
    "index_assignment": (
        "fn set<T:std::ops::IndexMut<usize,Output=i32>>(x:&mut T,i:usize){let v=x[i];x[i]=v+1;}",
        "fn set<T:std::ops::Index<usize,Output=i32>>(x:&mut T,i:usize){let v=x[i];x[i]=v+1;}",
        "IndexMut",
    ),
    "index_shared_write": (
        "fn set<T:std::ops::IndexMut<usize,Output=i32>>(x:&mut T,i:usize){x[i]=3;}",
        "fn set<T:std::ops::IndexMut<usize,Output=i32>>(x:&T,i:usize){x[i]=3;}",
        "shared reference",
    ),
    "recursive_marker": (
        RECURSIVE + "fn f(){check::<Node<i32>>();}",
        RECURSIVE + "fn f(){check::<Node<*const u8>>();}",
        "unsatisfied bound",
    ),
    "assign_receiver": (
        "use std::ops::SubAssign; struct X; impl SubAssign for X{fn sub_assign(&mut self,x:X){}}",
        "use std::ops::SubAssign; struct X; impl SubAssign for X{fn sub_assign(self,x:X){}}",
        "expected fn sub_assign",
    ),
    "assign_bound": (
        "use std::ops::AddAssign;fn update<T:AddAssign>(mut x:T,y:T){x+=y;}",
        "use std::ops::Add;fn update<T:Add>(mut x:T,y:T){x+=y;}",
        "requires T: AddAssign",
    ),
    "operator_output": (
        "use std::ops::Mul; struct X; impl Mul for X {type Output=u8; fn mul(self,x:X)->u8{1}}",
        "use std::ops::Mul; struct X; impl Mul for X {type Output=u8; fn mul(self,x:X)->u16{1}}",
        "expected fn mul",
    ),
    "operator_locality": (
        "use std::ops::Sub; struct X; impl Sub<X> for i32{type Output=i32;fn sub(self,x:X)->i32{self}}",
        "use std::ops::Sub; impl Sub<u8> for i32{type Output=i32;fn sub(self,x:u8)->i32{self}}",
        "requires a local operand",
    ),
    "operator_overlap": (
        "use std::ops::Mul; struct X; impl Mul for X{type Output=X;fn mul(self,x:X)->X{x}}",
        "use std::ops::Mul; struct X; impl Mul for X{type Output=X;fn mul(self,x:X)->X{x}}"
        "impl Mul<X> for X{type Output=X;fn mul(self,x:X)->X{x}}",
        "overlapping implementations",
    ),
    "shift_bound": (
        "use std::ops::Shl; trait A<T:Shl<u16,Output=T>>{} impl A<i32> for (){}",
        "use std::ops::Shl; trait A<T:Shl<u16,Output=T>>{} impl A<f32> for (){}",
        "unsatisfied trait parameter bound",
    ),
    "dynamic_rhs": (
        "struct X; struct Y; trait A:PartialEq<X>{} fn f(a:&dyn A)->bool{*a==X}",
        "struct X; struct Y; trait A:PartialEq<X>{} fn f(a:&dyn A)->bool{*a==Y}",
        "trait object lacks PartialEq<Y>",
    ),
    "later_marker": (
        "unsafe impl Send for Local {} struct Local;",
        "unsafe impl Send for u32 {} struct Local;",
        "expected local type for marker impl",
    ),
    "nested_receiver": (
        "trait Read {fn read(&self){}} struct Wrap<T>(T); impl Read for Wrap<u16>{}"
        "fn f(){let w=Wrap(7); w.read();}",
        "trait Read {fn read(&self){}} struct Wrap<T>(T); impl Read for Wrap<u16>{}"
        "fn f(){let w=Wrap(7u32); w.read();}",
        "unsupported method",
    ),
    "constant_range": (
        "const LO:char='a';const HI:char='z';fn test(c:char){match c{LO..=HI=>(),_=>()}}",
        "const LO:char='a';const HI:char='z';fn test(c:char){match c{HI..=LO=>(),_=>()}}",
        "empty or reversed pattern range"),

    "trait_and_method_arguments": (
        BUILD + "fn check(){let a: A = Build::<u32>::build::<bool>(3, true);}",
        BUILD + "fn check(){let a: A = Build::<u16>::build::<bool>(3, true);}",
        "no matching implementation of 'build'",
    ),
    "ambiguous_vector_element": (
        "trait A{fn a(&self){}} impl A for Vec<u32>{} impl A for Vec<u64>{} "
        "fn check(){vec![1u64].a();}",
        "trait A{fn a(&self){}} impl A for Vec<u32>{} impl A for Vec<u64>{} "
        "fn check(){vec![1].a();}",
        "unsupported method",
    ),
    "explicit_option_element": (
        "trait A{fn a(&self){}} impl A for Option<u64>{} fn check(){Some(1).a();}",
        "trait A{fn a(&self){}} impl A for Option<u64>{} fn check(){Some(1u32).a();}",
        "unsupported method",
    ),
    "add_associated_output": (
        "use std::ops::Add; trait Sum<T:Add<Output=T>> {} impl Sum<u32> for () {}",
        "use std::ops::Add; trait Sum<T:Add<Output=i64>> {} impl Sum<u32> for () {}",
        "unsatisfied trait parameter bound",
    ),
    "different_interfaces": (
        "trait A{fn f(&self,n:i32){}} trait B{fn f(&self,n:u8){}} impl A for i32{} "
        "impl B for i32{} fn test(){A::f(&1i32,2i32);}",
        "trait A{fn f(&self,n:i32){}} trait B{fn f(&self,n:u8){}} impl A for i32{} "
        "impl B for i32{} fn test(){1i32.f(2i32);}",
        "ambiguous method",
    ),
    "move_borrowed_generic": (
        "fn get<T: Copy>(n:&T)->T{*n}",
        "fn get<T: Clone>(n:&T)->T{*n}",
        "without Copy",
    ),
    "copy_field": (
        "#[derive(Clone)] struct W<T>(T); impl<T: Copy> Copy for W<T> {}",
        "#[derive(Clone)] struct W<T>(T); impl<T: Clone> Copy for W<T> {}",
        "Copy requires copyable fields",
    ),
    "record_borrow_elision": (
        "struct R<'a>{x:&'a i32} fn make(x:&i32)->R{R{x}} fn f<'a>(n:&'a i32)->R<'a>{make(n)}",
        "struct R<'a>{x:&'a i32} fn make(x:&i32)->R{R{x}} fn f<'a>()->R<'a>{let n=1; make(&n)}",
        "borrowed value does not live long enough",
    ),
    "closure_box_replacement": (
        "struct S(i32); fn f(){let mut x=Box::new(S(1)); let mut g=|_:&S|{x=Box::new(S(x.0+1));}; g(&S(2));}",
        "struct S(i32); fn f(){let mut x=Box::new(S(1)); let mut g=|_:&S|{x=Box::new(S(x.0+1));}; g(&*x);}",
        "exclusive capture",
    ),
    "invariant_upcast": (
        "trait A<'a>{} trait B<'a>:A<'a>{} fn f<'a>(x:&dyn B<'a>){let _ = x as &dyn A<'a>;}",
        "trait A<'a>{} trait B<'a>:A<'a>{} fn f<'a>(x:&dyn B<'a>){let _ = x as &dyn A<'static>;}",
        "incompatible lifetime arguments",
    ),
    "unrelated_upcast": (
        "trait A{} trait B:A{} fn f(x:&dyn B){let y:&dyn A=x;}",
        "trait A{} trait B{} fn f(x:&dyn B){let y:&dyn A=x;}",
        "is not a supertrait",
    ),
    "super_projection": (
        "trait A{type X;} trait B:A{fn f()-><Self as A>::X;} impl A for (){type X=u8;} impl B for (){fn f()->u8{1}}",
        "trait A{type X;} trait B:A{fn f()-><Self as A>::X;} impl A for (){type X=u8;} impl B for (){fn f()->u32{1}}",
        "wrong signature",
    ),
    "enum_turbofish": (
        "enum E<T>{A(T)} fn f(x:E<i32>){match x{E::A::<i32>(_)=>()}}",
        "enum E<T>{A(T)} fn f(x:E<i32>){match x{E::A::<u32>(_)=>()}}",
        "expected E<u32>",
    ),
    "normalized_impl": (
        "trait F{type I;} trait G<T>{} struct S; impl F for S{type I=u8;} impl G<<S as F>::I> for S{}",
        "trait F{type I;} trait G<T>{} struct S; impl G<<S as F>::I> for S{}",
        "no matching associated type",
    ),
    "projection_moves": (
        "trait A{type I: Copy;fn get(&self)->Self::I;} fn use_it<T>(_:T){} fn f<T:A>(t:T){let x=t.get();use_it(x);use_it(x);}",
        "trait A{type I;fn get(&self)->Self::I;} fn use_it<T>(_:T){} fn f<T:A>(t:T){let x=t.get();use_it(x);use_it(x);}",
        "moved associated value",
    ),
    "boxed_argument_default": (
        "trait A{} impl<T> A for T{} fn sink(_:Box<dyn A>){} fn f(){sink(Box::new(3));}",
        "trait A{} impl<T> A for T{} fn sink(_:Box<dyn A>){} fn f(){let x=3; sink(Box::new(&x));}",
        "does not live long enough",
    ),
    "boxed_return_borrow": (
        "trait A{} impl<T> A for T{} fn f<'a>(n:&'a i32)->Box<dyn A+'a>{Box::new(n)}",
        "trait A{} impl<T> A for T{} fn f()->Box<dyn A>{let n=0; Box::new(&n)}",
        "does not live long enough",
    ),
    "boxed_relay": (
        "trait A{} impl<T> A for T{} fn sink(_:Box<dyn A>){} fn f<'a:'static>(v:Box<dyn A+'a>){sink(v);}",
        "trait A{} impl<T> A for T{} fn sink(_:Box<dyn A>){} fn f<'a>(v:Box<dyn A+'a>){sink(v);}",
        "does not live long enough",
    ),
    "boxed_factory": (
        "trait A{} impl<T> A for T{} fn sink(_:Box<dyn A>){} fn make<'a>(v:&'a i32)->Box<dyn A+'a>{Box::new(v)} fn f(){sink(make(&1));}",
        "trait A{} impl<T> A for T{} fn sink(_:Box<dyn A>){} fn make<'a>(v:&'a i32)->Box<dyn A+'a>{Box::new(v)} fn f(){let n=1; sink(make(&n));}",
        "does not live long enough",
    ),
    "boxed_record_cast": (
        "trait A{} impl<T> A for T{} struct R<'a>{x:&'a i32} fn sink(_:Box<dyn A>){} fn f(){let b=Box::new(R{x:&1});sink(b as Box<dyn A>);}",
        "trait A{} impl<T> A for T{} struct R<'a>{x:&'a i32} fn sink(_:Box<dyn A>){} fn f(){let n=1;let b=Box::new(R{x:&n});sink(b as Box<dyn A>);}",
        "does not live long enough",
    ),
    "boxed_projection": (
        "trait A{} trait S {type I:A; fn get(self)->Self::I;} fn f<T:S>(t:T)->Box<dyn A> where T::I:'static {let v=t.get(); Box::new(v)}",
        "trait A{} trait S {type I:A; fn get(self)->Self::I;} fn f<T:S>(t:T)->Box<dyn A> {let v=t.get(); Box::new(v)}",
        "associated type does not outlive",
    ),
    "generic_object_bounds": (
        "trait A{} impl<T: Copy> A for T{} fn f(){let x:Box<dyn A>=Box::new(3);}",
        "trait A{} impl<T: Copy> A for T{} fn f(){let x:Box<dyn A>=Box::new(String::new());}",
        "does not implement",
    ),
    "concrete_bound": (
        "trait A{} fn f() where ():A {} impl A for (){}",
        "trait A{} fn f() where ():A {} impl A for bool{}",
        "unsatisfied where clause",
    ),
    "generic_push": (
        "fn f<'a,T>(x:&mut Vec<&'a T>,v:&'a T){x.push(v);}",
        "fn f<'a,T>(x:&mut Vec<&'a T>,v:&T){x.push(v);}",
        "vector element lifetime",
    ),
    "generic_argument": (
        "trait A{} impl A for (){} fn need(_:impl A){} fn f<T>(){need(());}",
        "trait A{} impl A for u32{} fn need(_:impl A){} fn f<T>(){need(());}",
        "unit argument",
    ),
    "owner_region": (
        "trait A{} struct S<'a>(&'a u8); impl<'a> A for S<'a>{}",
        "trait A{} struct S<'a>(&'a u8); impl<'a> A for S<'b>{}",
        "undeclared owner lifetime",
    ),
    "boxed_object_outlives": (
        "trait A{} fn f<'a,T:A+'a>(x:T)->Box<dyn A+'a>{Box::new(x)}",
        "trait A{} fn f<'a,T:A>(x:T)->Box<dyn A+'a>{Box::new(x)}",
        "boxed parameter does not outlive",
    ),
    "boxed_static_object": (
        "trait A{} fn f<T:A+'static>(x:T)->Box<dyn A>{Box::new(x)}",
        "trait A{} fn f<T:A>(x:T)->Box<dyn A>{Box::new(x)}",
        "boxed parameter does not outlive",
    ),
    "associated_object": (
        "trait Read {type Item: Copy;} fn t<T:Read+?Sized>(_:&T){} fn f(x:&dyn Read<Item=u8>){t(x);}",
        "trait Read {type Item: Copy;} fn t<T:Read+?Sized>(_:&T){} fn f(x:&dyn Read<Item=String>){t(x);}",
        "does not satisfy",
    ),
    "missing_object_argument": (
        "trait Read {type Item;} fn f(_: &dyn Read<Item=i32>){}",
        "trait Read {type Item;} fn f(_: &dyn Read){}",
        "missing associated type",
    ),
    "marker_owner_parameter": (
        "struct Foo<T>(T,*const ()); unsafe impl<T> Send for Foo<T>{}",
        "struct Foo<T>(T,*const ()); unsafe impl Send for Foo<T>{}",
        "unsupported type 'T'",
    ),
    "marker_coercion": (
        "trait A{} fn f(_:Box<dyn A>){} fn g(x:Box<dyn A+Send>){f(x);}",
        "trait A{} fn f(_:Box<dyn A+Send>){} fn g(x:Box<dyn A>){f(x);}",
        "expected",
    ),
    "associated_equality": (
        "trait Db {type Id;} trait Ext:Db<Id=u8>{} fn t<T:Ext+?Sized>(_:&T){} fn f(x:&dyn Ext<Id=u8>){t(x);}",
        "trait Db {type Id;} trait Ext:Db<Id=u8>{} fn t<T:Ext+?Sized>(_:&T){} fn f(x:&dyn Ext<Id=i8>){t(x);}",
        "conflicting associated type",
    ),
    "projection_region": (
        "trait A{type X;} fn check<T>(){} fn f<'a,T:A>(_:&'a T){check::<&'a T::X>();}",
        "trait A{type X;} fn check<T>(){} fn f<'a,T:A>(_:&'a T::X){check::<&'a T>();}",
        "projection does not prove",
    ),
    "binder_scope": (
        "fn f<F:for<'a> Fn(&'a u8)>(_:F, x:&u8){}",
        "fn f<F:for<'a> Fn(&'a u8)>(_:F, x:&'a u8){}",
        "undeclared lifetime",
    ),
    "binder_shadow": (
        "fn f<'a,F:for<'b> Fn(&'b u8)>(_:F, x:&'a u8){}",
        "fn f<'a,F:for<'a> Fn(&'a u8)>(_:F, x:&'a u8){}",
        "shadows",
    ),
    "binder_result": (
        "fn f<F>(_:F) where for<'a> F:Fn(&'a u8)->&'a u8 {}",
        "fn f<F>(_:F) where for<'a> F:Fn(u8)->&'a u8 {}",
        "not constrained",
    ),
    "binder_where": (
        "trait A<'a>{} trait B<T> where T: for<'a> A<'a> + 'static {}",
        "trait A<'a>{} trait B<T> where T: for<'a> A<'a> + 'a {}",
        "undeclared lifetime",
    ),
    "binder_static": (
        "fn keep<T>(_:T) where for<'a> T:'a {} fn f(){keep(4u8);}",
        "fn keep<T>(_:T) where for<'a> T:'a {} fn f(){let n=4u8; keep(&n);}",
        "does not live long enough",
    ),
    "member_bound": (
        "trait A { type Item: Copy; } impl A for () { type Item = u32; }",
        "trait A { type Item: Copy; } impl A for () { type Item = String; }",
        "does not satisfy",
    ),
    "member_region": (
        "trait A<'a> {type X:'a;} impl<'x:'y,'y> A<'y> for &'x u32 {type X=&'x u8;}",
        "trait A<'a> {type X:'a;} impl<'x,'y> A<'y> for &'x u32 {type X=&'x u8;}",
        "does not outlive",
    ),
    "member_projection": (
        "trait A{type X:Copy;} trait B{type Y:Copy;} impl<T:A> B for T {type Y=<T as A>::X;}",
        "trait A{type X;} trait B{type Y:Copy;} impl<T:A> B for T {type Y=<T as A>::X;}",
        "does not satisfy",
    ),
    "member_sized": (
        "trait A{type X:?Sized;} impl A for () {type X=[u8];}",
        "trait A{type X:Sized;} impl A for () {type X=[u8];}",
        "must be Sized",
    ),
    "relaxed_size": (
        "use std::mem; fn bytes<T>() {mem::size_of::<T>();}",
        "use std::mem; fn bytes<T:?Sized>() {mem::size_of::<T>();}",
        "requires 'T' to be Sized",
    ),
    "generic_size": (
        "fn sink<T:?Sized>(){} fn probe<T:?Sized>() {sink::<T>();}",
        "fn sink<T>(){} fn probe<T:?Sized>() {sink::<T>();}",
        "requires 'T' to be Sized",
    ),
    "by_value": (
        "fn borrowed<T:?Sized>(_:&T){}",
        "fn owned<T:?Sized>(_:T){}",
        "by-value parameter",
    ),
    "before_definition": (
        "impl Score for i32 {fn score(&self) {}} trait Score {fn score(&self);}",
        "impl Score for i32 {} trait Score {fn score(&self);}",
        "missing trait method",
    ),
    "operand_name": (
        "fn inspect<V: PartialEq>(v: V){ let _ok = v == v; }",
        "fn inspect<V: PartialEq>(v: V){ let _ok = missing == v; }",
        "cannot find value",
    ),
    "path_import": (
        "use std::path::Path; fn path<T: AsRef<Path>>(_:T) {}",
        "fn path<T: AsRef<Path>>(_:T) {}",
        "not in scope",
    ),
    "default_self": (
        "trait A {fn item(&self)->i32;} trait B:A {fn get(&self)->i32 { self.item() }}",
        "trait A {fn item(&self)->i32;} trait B {fn get(&self)->i32 { self.item() }}",
        "no method",
    ),
    "transitive": (
        "trait A:Copy{} trait B:A{} impl<T:B> A for T{} impl<T:Copy> B for T{}",
        "trait A:Copy{} trait B:A{} impl<T:B> A for T{} impl<T> B for T{}",
        "implement Copy",
    ),
    "callback_regions": (
        "trait A{} impl<'a,'b,T> A for T where T:FnMut(&'a i32), T:FnMut(&'a i32) {}",
        "trait A{} impl<'a,'b,T> A for T where T:FnMut(&'a i32), T:FnMut(&'b i32) {}",
        "callback lifetime",
    ),
    "callback_inline": (
        "fn read<'a,'b,F:Fn(&'a i32)+Fn(&'b u32)>(_: F) {}",
        "fn read<'a,'b,F:Fn(&'a i32)+Fn(&'b i32)>(_: F) {}",
        "callback lifetime",
    ),
    "operator": (
        "use std::ops::Mul; fn product<T:Mul<u32, Output=u32>>(a:T,b:u32)->u32 {a*b}",
        "trait Other {fn mul(self,b:u32)->u32;} fn product<T:Other>(a:T,b:u32)->u32 {a*b}",
        "requires T: Mul",
    ),
    "borrowed_operator": (
        "use std::ops::Mul; fn f<'a,T>(v:&'a T,n:u32)->u32 where &'a T:Mul<u32,Output=u32>{v*n}",
        "use std::ops::Mul; fn f<'a,T:Mul<u32,Output=u32>>(v:&'a T,n:u32)->u32{v*n}",
        "requires &T: Mul",
    ),
    "where_self": (
        "trait A{} trait B where Self:A {} impl A for i32 {} impl B for i32 {}",
        "trait A{} trait B where Self:A {} impl B for i32 {}",
        "implement A",
    ),
    "explicit_suffix": (
        "trait A{fn a(&self){}} impl A for u16 {} fn run(){1u16.a();}",
        "trait A{fn a(&self){}} impl A for u16 {} fn run(){1u32.a();}",
        "unsupported method",
    ),
}

RUNTIME = {
    "normal_import_can_select_either_namespace": """
mod parent {
    pub mod both { pub fn work() -> u8 { 9 } }
    pub fn both() -> u8 { 7 }
}
use parent::both;
use parent::both::{self as alias};
fn alias() -> u8 { 4 }
fn main() { println!("{} {} {} {}", both(), both::work(), alias(), alias::work()); }
""",
    "default_method_uses_pattern_bindings": """
struct Example;
trait Sum {
    fn sum((x, y): (u8, u8)) -> u8 { x + y }
}
impl Sum for Example {}
fn main() { println!("{}", Example::sum((2, 3))); }
""",
    "module_callback_and_local_shadow": """
fn transform(value: i32) -> i32 { value - 10 }
mod nested {
    fn transform(value: i32) -> i32 { value + 10 }
    fn call<F: FnOnce(i32) -> i32>(f: F, value: i32) -> i32 { f(value) }
    pub fn run() -> i32 { call(transform, 2) }
    pub fn shadow() -> i32 {
        let transform = |value: i32| value + 20;
        call(transform, 2)
    }
}
fn main() { println!("{} {} {}", transform(2), nested::run(), nested::shadow()); }
""",
    "projected_associated_items": """
trait Source<'a> { type Item; }
struct Owner;
struct Value<T>(T);
impl<T> Value<T> {
    const FLAG: usize = 7;
    fn get(value: T) -> T { value }
}
impl<'a> Source<'a> for Owner { type Item = Value<i32>; }
trait Defaults { type Item; }
impl Defaults for Owner { type Item = u32; }
fn main() {
    let value = <Owner as Source>::Item::get(42);
    let flag = <Owner as Source>::Item::FLAG;
    let zero = <Owner as Defaults>::Item::default();
    println!("{} {} {}", value, flag, zero);
}
""",
    "index_default": INDEX_ROW + """
impl Read<i32> for Row {}
fn main(){let row=Row([3,7]);println!("{}",*row.read_at(0));}
""",
    "index_projection": """
fn get<T:std::ops::Index<usize>>(x:&T,i:usize)->&T::Output{&x[i]}
fn main(){let a=[1,2];let v=vec![3,4];println!("{} {}",*get(&a,1),*get(&v,0));}
""",
    "index_distinct_keys": """
struct A; struct B;struct Row([i32;2]);
impl std::ops::Index<A> for Row{type Output=i32;fn index(&self,_:A)->&i32{&self.0[0]}}
impl std::ops::Index<B> for Row{type Output=i32;fn index(&self,_:B)->&i32{&self.0[1]}}
trait Both:std::ops::Index<A,Output=i32>+std::ops::Index<B,Output=i32>{}
impl Both for Row{}
fn sum<T:Both>(a:&T)->i32{a[A]+a[B]}
fn main(){println!("{}",sum(&Row([2,3])));}
""",
    "index_mut_before_index": """
struct Row([i32;2]);
impl core::ops::IndexMut<usize> for Row {fn index_mut(&mut self,i:usize)->&mut i32{&mut self.0[1-i]}}
impl core::ops::Index<usize> for Row {type Output=i32;fn index(&self,i:usize)->&i32{&self.0[1-i]}}
trait Edit:core::ops::IndexMut<usize,Output=i32>{}
impl Edit for Row{}
fn edit<T:Edit>(x:&mut T,i:usize){let n=x[i];x[i]=n+3;}
fn main(){let mut r=Row([1,4]);edit(&mut r,0);println!("{}",r[0]);}
""",
    "operator_output_projection": """
use std::ops::{Mul, Sub};
struct Factor(i32);
impl Mul<Factor> for i32 {
    type Output = i64;
    fn mul(self, f:Factor)->i64 { (self*f.0) as i64 }
}
impl Sub<u8> for Factor {
    type Output = i32;
    fn sub(self, n:u8)->i32 { println!("subtract"); self.0 - n as i32 }
}
fn scale<T:Mul<Factor,Output=i64>>(x:T)->i64{x*Factor(3)}
fn product<T:Mul>(x:T,y:T)->T::Output{x*y}
fn difference(x:Factor)->i32{x-2}
fn main(){
    println!("{} {} {}",scale(5),product(3,4),difference(Factor(8)));
}
""",
    "assignment_operators": """
use std::ops::{AddAssign, ShlAssign};
struct Score<T>(T);
impl<T:AddAssign> AddAssign for Score<T> {
    fn add_assign(&mut self, n: Self) { self.0 += n.0; }
}
impl ShlAssign<u8> for Score<i32> {
    fn shl_assign(&mut self, n:u8) { self.0 <<= n; }
}
fn update<T:AddAssign>(mut x:T,y:T)->T{x+=y;x}
fn main(){
    let mut x=Score(2);
    x+=Score(3);
    x<<=2u8;
    println!("{} {} {}", x.0, update(Score(2u16),Score(7u16)).0, update(2,3));
}
""",
    "operator_specialization": """
use std::ops::{Mul, Sub, Shl};
struct Wrap<T>(T);
impl<T: Mul<Output=T>> Mul for Wrap<T> {
    type Output = T;
    fn mul(self, rhs: Self) -> T { self.0 * rhs.0 }
}
impl Sub<i32> for Wrap<i32> {
    type Output = i32;
    fn sub(self, rhs:i32) -> i32 { self.0 - rhs }
}
impl Shl<u8> for Wrap<i32> {
    type Output = i32;
    fn shl(self, rhs:u8) -> i32 { self.0 << rhs }
}
fn product<T:Mul<Output=T>>(a:T,b:T)->T {a*b}
fn main(){
    println!("{} {} {} {}", Wrap(3u16)*Wrap(8u16), Wrap(9)-2, Wrap(2)<<3u8, product(4,7));
}
""",
    "dynamic_record_equality": """
#[derive(Debug)] struct Left(i32);
#[derive(Debug)] struct Right(i32);
#[derive(Debug)] struct Value(i32);
trait Both: PartialEq<Left> + PartialEq<Right> + std::fmt::Debug {}
impl PartialEq<Left> for Value {
    fn eq(&self, other:&Left)->bool { self.0 == other.0 }
}
impl PartialEq<Right> for Value {
    fn eq(&self, other:&Right)->bool { self.0 + 1 == other.0 }
    fn ne(&self, other:&Right)->bool { self.0 + 1 != other.0 }
}
impl Both for Value {}
fn compare(x:&dyn Both) {
    let r=Right(4);
    println!("{} {} {} {}", *x==Left(4), *x==r, *x!=r, r.0);
    assert_ne!(*x, r);
}
fn main(){let v=Value(4);compare(&v);}
""",
    "numeric_wrapper": """
trait Read {fn read(&self)->u16;}
struct Wrap<T>{v:T}
impl Read for u16 {fn read(&self)->u16{*self}}
impl<T:Read> Read for Wrap<T>{fn read(&self)->u16{self.v.read()}}
fn main(){
    let w=Wrap{v:Wrap{v:7}};
    w.read();
    println!("{} {}", w.read(), Wrap{v:9}.read());
}
""",
    "range_endpoints": """
#![deny(dead_code)]
const LOW:i32 = -4;
const START:u8=2;
const END:u8=4;
fn classify(n:u8)->i32 { match n { START..END => 1, END.. => 2, _ => 0 } }
fn main(){
    println!("{} {} {} {}",classify(1),classify(2),classify(3),classify(4));
    println!("{}", match -1 { LOW..=0 => true, _ => false });
}
""",
    "sibling": """
trait Pick<T:Default>{fn value(&self)->T{T::default()} fn other(&self)->T{ self.value() }}
struct S;
impl<U:Default> Pick<U> for S{}
fn main(){println!("{} {}",Pick::<u32>::other(&S),<S as Pick<bool>>::other(&S));}
""",
    "dispatch": """
trait Kind<T: Default + ToString> {
    fn label(&self)->String { T::default().to_string() }
}
struct S;
impl Kind<bool> for S {}
impl Kind<u32> for S {}
fn pair<X: Kind<bool>, Y: Kind<u32>>(x:X, y:Y){
    println!("{} {}", x.label(), y.label());
}
fn main(){
    pair(S,S);
    println!("{} {}", Kind::<bool>::label(&S), <S as Kind<u32>>::label(&S));
}
""",
    "integer_container_bounds": """
        trait Read { fn read(&self) -> u64; }
        impl Read for Vec<u64> { fn read(&self) -> u64 { self[0] } }
        impl Read for Option<Option<u64>> { fn read(&self) -> u64 { self.unwrap().unwrap() } }
        fn get<T: Read>(v: T) -> u64 { v.read() }
        fn main() {
            println!("{} {}", get(vec![5000000000, 1]), Some(Some(6000000000)).read());
        }
    """,
    "numeric_bound_families": """
        trait Label { fn label(&self) -> &'static str; }
        impl Label for u32 { fn label(&self) -> &'static str { "integer" } }
        impl Label for f32 { fn label(&self) -> &'static str { "float" } }
        fn value<T: Label>(x: T) -> &'static str { x.label() }
        fn borrowed<T: Label>(x: &T) -> &'static str { x.label() }
        fn main() {
            println!("{} {} {} {}", value(2), value(2.5), borrowed(&3), borrowed(&3.25));
        }
    """,
    "infer_trait_arguments": """
struct Wrap<T>(T);
trait Factory<T,U> { fn make(n:T)->Self; }
impl<T> Factory<T,Option<T>> for Wrap<T> {fn make(n:T)->Self{Wrap(n)}}
fn main(){let x:Wrap<i32>=Factory::make(17); println!("{}",x.0);}
""",
    "inherited_dispatch": """
trait Offset<T> {fn add(&self, n:T)->i64;}
trait Both: Offset<u64> + Offset<u32> + Offset<i64> {}
impl Offset<u32> for i64 {fn add(&self,n:u32)->i64{*self * n as i64}}
impl Offset<u64> for i64 {fn add(&self,n:u64)->i64{*self - n as i64}}
impl Offset<i64> for i64 {fn add(&self,n:i64)->i64{*self + n}}
impl Both for i64 {}
fn via_object(x:&dyn Both)->i64 { x.add(2i64) + 2*x.add(2u64) + x.add(2u32) }
fn via_generic<T:Both>(x:&T)->i64 { Offset::add(x,1u64) + <dyn Both>::add(x,2i64) }
fn main(){ println!("{} {} {}",via_object(&5),via_generic(&5),5i64.add(2i64)); }
""",
    "borrowed_context": """
trait Make: Sized { fn new() -> Self; fn sum(&self, other:&Self) -> i32; }
impl Make for i32 { fn new()->Self { 3 } fn sum(&self, other:&Self)->i32 { *self+*other } }
impl Make for u8 { fn new()->Self { 5 } fn sum(&self, other:&Self)->i32 { (*self+*other) as i32 } }
fn both<T:Make>(x:T)->i32 { let y=Make::new(); x.sum(&y) }
fn main(){ println!("{} {}",both(1i32),both(2u8)); }
""",
    "reference_receiver": """
struct Token(i32);
trait Read { fn read(self) -> i32; }
impl<'a> Read for &'a Token { fn read(self) -> i32 { self.0 } }
trait Twice: Sized { fn twice(self) -> i32; }
impl<T: Read> Twice for T { fn twice(self) -> i32 { self.read() * 2 } }
fn main(){let t=Token(11); println!("{} {} {}",t.read(),t.twice(),(&t).twice());}
""",
    "project_callback": """
struct Token(i32);
trait Read { type Value; fn read(self) -> Self::Value; }
impl<'a> Read for &'a Token { type Value=i32; fn read(self) -> i32 { self.0 } }
fn apply<F: Fn(<&Token as Read>::Value) -> i32>(f:F)->i32 { let t=Token(5); f(t.read()) }
fn main(){println!("{}",apply(|n|n+4));}
""",
    "wrapped_self": """
trait Make: Sized { fn make(n:i32) -> Option<Self>; }
impl Make for i32 { fn make(n:i32)->Option<Self>{Some(n)} }
impl Make for bool { fn make(n:i32)->Option<Self>{Some(n!=0)} }
fn choose<T:Make>()->T { Make::make(5).unwrap() }
fn main(){ let x:Option<bool>=Make::make(0); println!("{} {} {}",choose::<i32>(),choose::<bool>(),x.unwrap()); }
""",
    "conditional_copy": """
struct Pair<T>(T);
impl<T: Clone> Clone for Pair<T> {fn clone(&self) -> Self {Pair(self.0.clone())}}
impl<T: Copy> Copy for Pair<T> {}
fn twice<T: Copy>(v:T)->(T,T){(v,v)}
fn main(){let a=Pair(5i32); let (x,y)=twice(a); let z=a.clone(); println!("{} {} {}",x.0,y.0,z.0);}
""",
    "infer_default": """
trait IntoValue<T> { fn value(&self) -> T; }
impl IntoValue<u32> for i16 { fn value(&self) -> u32 { 42 } }
fn choose<S: IntoValue<T>, T>(s: S, fallback: T) -> (T, T) { (s.value(), fallback) }
fn main() {
    let x = choose(1i16, Default::default());
    let y: bool = Default::default();
    println!("{} {} {}", x.0, x.1, y);
}
""",
    "impl_equalities": """
trait Source {type Item;}
impl<T> Source for T {type Item=T;}
trait Output {type Value;}
impl<S: Source<Item=T>, T> Output for S {type Value=T;}
struct Wrap<T: Output>(T) where T::Value: Clone;
fn main(){let x=Wrap(41i32); println!("{}",x.0+1);}
""",
    "default_callee": """
trait Get<T> {
    fn get(&self)->T;
    fn via_default(&self)->T {self.get()}
}
struct Wrap<T>(T);
impl<T: Copy> Get<T> for Wrap<T> {
    fn get(&self)->T {self.0}
}
fn main(){println!("{}",Wrap(123u32).via_default());}
""",
    "diamond_equality": """
trait Base: std::fmt::Debug+PartialEq<i32> {fn value(&self)->i32;}
trait A:Base {} trait B:Base {} trait C:A+B {}
impl Base for i32 {fn value(&self)->i32{*self}}
impl A for i32 {} impl B for i32 {} impl C for i32 {}
fn main(){
    let a:&dyn C=&23;
    let b:&dyn B=a;
    let simple:&dyn Base=b;
    assert_eq!(*simple,23);
    let shown:&dyn std::fmt::Debug=a;
    println!("{:?} {} {}", shown,b.value(), *a!=20);
}
""",
    "ordered_markers": """
use std::fmt::Display;
static N:u8=3;
fn main(){
    let x:&(dyn 'static + Send + Display)=&N;
    let y:Box<dyn Sync + Display> = Box::new(42i32);
    let _: &dyn Send=x;
    println!("{} {}",x,y);
}
""",
    "upcast_dispatch": """
trait Value { fn value(&self) -> i32; }
trait Other { fn other(&self) -> i32; }
trait Both: Value + Other {}
struct A(i32);
impl Value for A {fn value(&self)->i32{self.0}}
impl Other for A {fn other(&self)->i32{self.0+1}}
impl Both for A {}
fn read(x:&dyn Other)->i32 {Other::other(x)}
fn through(x:&dyn Both)->i32 {let y:&dyn Value=x; y.value()+read(x)}
fn main() {let a=&A(3); println!("{} {}",through(a),read(a as &dyn Other));}
""",
    "default_generic_arguments": """
struct Pair<T, U=T>(T,U);
enum Wrapped<T> { Value(#[allow(dead_code)] T) }
fn main() {
    let pair: Pair<u8> = Pair(3,4);
    let value = Wrapped::Value::<u8>(pair.1);
    match value { Wrapped::Value::<u8>(v) => println!("{}",v) }
}
""",
    "blanket_dispatch": """
trait Value { fn value(&self) -> i32; }
trait Score { fn score(&self) -> i32; }
impl<T:Value> Score for T { fn score(&self)->i32 {self.value()+1} }
struct A(i32);
struct B(i32);
impl Value for A {fn value(&self)->i32{self.0}}
impl Value for B {fn value(&self)->i32{self.0*2}}
fn go(v:&dyn Score)->i32 {v.score()}
fn main() {let b=Box::new(B(5)) as Box<dyn Score>; println!("{} {}",go(&A(4)),b.score());}
""",
    "multiple_object_instances": """
trait Read<T> { fn get(&self)->T; }
struct Item<T>(T);
impl<T:Copy> Read<T> for Item<T> {fn get(&self)->T{self.0}}
fn make<T:Copy+'static>(v:T)->Box<dyn Read<T>> { Box::new(Item(v)) }
fn main() {let a=make(false); let b=make(9u32); println!("{} {}",a.get(),b.get());}
""",
    "projected_predicate": """
trait Key {type Value;}
impl Key for bool {type Value = i32;}
fn get<T:Key>(v:<T as Key>::Value)-><T as Key>::Value where <T as Key>::Value: Copy {v}
fn main() {println!("{}",get::<bool>(8i32));}
""",
    "generic_objects": """
trait Read<T> { type Item; fn get(&self, value:T) -> Self::Item; }
struct S;
impl Read<i32> for S {type Item=u8; fn get(&self, n:i32)->u8 {n as u8}}
impl Read<bool> for S {type Item=bool; fn get(&self, b:bool)->bool {!b}}
fn go(v:&dyn Read<i32,Item=u8>)->u8 {v.get(8)}
fn main() {let a:Box<dyn Read<bool,Item=bool>>=Box::new(S); println!("{} {}",go(&S),a.get(false));}
""",
    "higher_ranked": """
fn choose(f:impl for<'a> Fn(&'a u32)->&'a u32)->u32 { f(&1)+f(&10) }
fn main(){println!("{}",choose(|x|x));}
""",
    "where_callback": """
fn total<F>(f:F)->i32 where for<'a> F:Fn(&'a i32)->i32 {f(&1)+f(&7)}
fn main(){println!("{}",total(|x|*x*2));}
""",
    "forward_blanket": """
impl<T: Size> HasSize for T {}
trait Size {fn size(&self)->u32;}
trait HasSize where Self:Size {}
impl Size for i32 {fn size(&self)->u32 { 13 }}
fn count<T: HasSize>(n:T)->u32 { n.size() }
fn main() { println!("{}", count(3i32)); }
""",
    "receiver": """
trait Score {fn score(self) -> i32;}
impl Score for u16 { fn score(self) -> i32 { self as i32 + 2 } }
fn main() { println!("{}", 60000.score()); }
""",
    "argument": """
trait Count {fn count(&self)->usize { 7 }}
impl Count for usize {}
fn n<T: Count>(v:T)->usize { v.count() }
fn main() { println!("{}", n(9)); }
""",
    "related": """
trait Reduce<T> {fn lower(&self, n:T)->T {n}}
impl Reduce<isize> for u8 {}
fn f<T,V:Reduce<T>>(v:V,n:T)->T { v.lower(n) }
fn main(){println!("{}", f(5, 42));}
""",
    "transitive_callback_output": CALLBACK_OUTPUT + """
fn main() { println!("{}", run(factory)); }
""",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    driver = parser.parse_args().driver.resolve()
    with tempfile.TemporaryDirectory(prefix="tetanus-resolution-") as tmp:
        for name, (valid, invalid, diagnostic) in PAIRS.items():
            path = Path(tmp) / f"{name}.rs"
            for status, program in enumerate((valid, invalid)):
                path.write_text(program + "\nfn main() {}\n", encoding="utf-8")
                for cmd in (["rustc", "--edition=2021", "--emit=metadata", "-Awarnings", path],
                            [driver, "check", path]):
                    result = subprocess.run(cmd, cwd=tmp, capture_output=True, timeout=30)
                    if result.returncode != status or (status and cmd[0] == driver
                                                       and diagnostic.encode() not in result.stderr):
                        raise AssertionError((name, cmd[0], status, result.returncode, result.stderr))
        for name, program in RUNTIME.items():
            path = Path(tmp) / f"{name}.rs"
            path.write_text(program, encoding="utf-8")
            outputs = []
            for cmd in (["rustc", "--edition=2021"], [driver, "build"]):
                binary = Path(tmp) / f"{name}_{len(outputs)}"
                subprocess.run([*cmd, path, "-o", binary], check=True, cwd=tmp, timeout=60)
                run = subprocess.run([binary], cwd=tmp, capture_output=True, check=True, timeout=5)
                outputs.append((run.stdout, run.stderr))
            if outputs[0] != outputs[1]:
                raise AssertionError((name, outputs))
    print(f"Trait resolution matched Rust on {len(PAIRS)} pairs and {len(RUNTIME)} runtime cases")


if __name__ == "__main__":
    main()
