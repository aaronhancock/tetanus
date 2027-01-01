"""Differential compile and execution checks for anonymous and opaque types."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

# Test each distinction without specializing the unused generic bodies.
PAIRS = {
    "recursive_opaque_object_no_witness": (
        "trait Trait<T> {} impl<T> Trait<T> for () {} fn infer() -> &'static dyn Trait<impl Sized> { let value: &'static dyn Trait<()> = &(); value }",
        """
trait Trait<T> {}
impl<T> Trait<T> for () {}
fn infer() -> &'static dyn Trait<impl Sized> {
    if false {
        let value = infer();
        let _ = value;
    }
    todo!()
}
""",
        "cannot infer borrowed opaque result",
    ),
    "recursive_opaque_object_outside": (
        "trait Trait<T> {} impl<T> Trait<T> for () {} fn infer() -> &'static dyn Trait<impl Sized> { let value: &'static dyn Trait<()> = &(); value }",
        """
trait Trait<T> {}
impl<T> Trait<T> for () {}
fn infer() -> &'static dyn Trait<impl Sized> {
    let value: &'static dyn Trait<()> = &();
    value
}
fn reject() {
    let _: &'static dyn Trait<()> = infer();
}
""",
        "is not a supertrait",
    ),
    "recursive_opaque_object_add_marker": (
        "trait Trait<T> {} impl<T> Trait<T> for () {} fn infer() -> &'static dyn Trait<impl Sized> { let value: &'static dyn Trait<()> = &(); value }",
        """
trait Trait<T> {}
impl<T> Trait<T> for () {}
fn infer() -> &'static dyn Trait<impl Sized> {
    if false {
        let value = infer();
        let _: &'static (dyn Trait<()> + Send) = value;
    }
    todo!()
}
""",
        "trait object requires Send",
    ),
    "recursive_opaque_object_conflict": (
        "trait Trait<T> {} impl<T> Trait<T> for () {} fn infer() -> &'static dyn Trait<impl Sized> { let value: &'static dyn Trait<()> = &(); value }",
        """
trait Trait<T> {}
impl<T> Trait<T> for () {}
fn infer() -> &'static dyn Trait<impl Sized> {
    if false {
        let value = infer();
        let _: &'static dyn Trait<()> = value;
        let _: &'static dyn Trait<i32> = infer();
    }
    todo!()
}
""",
        "expected Trait<()>",
    ),
    "borrowed_opaque_result_lifetime": (
        "fn bar(x: &str) -> &impl Copy { &42i32 }",
        "fn bar(x: &str) -> &impl Copy { let local = 42; &local }",
        "borrow escapes a local binding",
    ),
    "borrowed_opaque_caller_lifetime": (
        "fn bar(x: &str) -> &impl Copy { &42i32 } fn pass(x: &str) -> &impl Copy { bar(x) }",
        "fn bar(x: &str) -> &impl Copy { &42i32 } fn pass() -> &'static impl Copy { let x = String::new(); bar(x.as_str()) }",
        "borrow escapes a local binding",
    ),
    "operator_glob_ambiguity": (
        "use std::ops::*; fn calc(x: i32) -> i32 { x.add(1) }",
        "use std::ops::*; trait Other { fn add(self, x: i32) -> i32; } "
        "impl Other for i32 { fn add(self, x: i32) -> i32 { self + x } } "
        "fn calc(x: i32) -> i32 { x.add(1) }",
        "ambiguous method",
    ),
    "generic_opaque_default_checks_declaration": (
        "fn make<T:Default + std::fmt::Debug>()->impl std::fmt::Debug{T::default()} "
        "fn call(){let _=make::<u32>();}",
        "fn make<T:Default>()->impl std::fmt::Debug{T::default()} "
        "fn call(){let _=make::<u32>();}",
        "does not implement 'Debug'",
    ),
    "opaque_receiver_loan_prevents_mutation": (
        "trait Snapshot{fn snapshot(&self)->impl std::fmt::Debug + '_;} "
        "impl Snapshot for String{fn snapshot(&self)->impl std::fmt::Debug + '_{(self,)}} "
        'fn call(){let mut s=String::new();let v=s.snapshot();drop(v);s.push_str("!");}',
        "trait Snapshot{fn snapshot(&self)->impl std::fmt::Debug + '_;} "
        "impl Snapshot for String{fn snapshot(&self)->impl std::fmt::Debug + '_{(self,)}} "
        'fn call(){let mut s=String::new();let v=s.snapshot();println!("{:?}",v);s.push_str("!");}',
        "mutable binding",
    ),
    "opaque_receiver_temporary": (
        "trait Snapshot{fn snapshot(&self)->impl std::fmt::Debug + '_;} "
        "impl Snapshot for String{fn snapshot(&self)->impl std::fmt::Debug + '_{(self,)}} "
        "fn call(){drop(String::new().snapshot());}",
        "trait Snapshot{fn snapshot(&self)->impl std::fmt::Debug + '_;} "
        "impl Snapshot for String{fn snapshot(&self)->impl std::fmt::Debug + '_{(self,)}} "
        "fn call(){let v=String::new().snapshot();drop(v);}",
        "temporary string dropped while borrowed",
    ),
    "generic_unit_pattern_requires_unit": (
        "trait T {fn read(self)->impl std::fmt::Debug;} "
        "struct S; impl S {fn read(self){}} "
        "fn check<A:T>(t:A){let (t,)=(S,); let ()=t.read();}",
        "trait T {fn read(self)->impl std::fmt::Debug;} "
        "fn check<A:T>(t:A){let ()=t.read();}",
        "expected (), found an opaque trait method result",
    ),
    "nested_deref_slice_is_not_copy": (
        "use std::{fmt::Debug,ops::Deref}; "
        "trait A {fn value()->impl Deref<Target=impl Debug + ?Sized>;} "
        "impl A for () {fn value()->&'static [u8]{&[1u8,2]}}",
        "use std::ops::Deref; "
        "trait A {fn value()->impl Deref<Target=impl Copy + ?Sized>;} "
        "impl A for () {fn value()->&'static [u8]{&[1u8,2]}}",
        "opaque Deref target",
    ),
    "opaque_deref_does_not_expose_target": (
        "use std::{fmt::Display,ops::Deref}; "
        "fn value()->impl Deref<Target=impl Display>{Box::new(3u32)} "
        "fn call(){println!(\"{}\",&*value());}",
        "use std::{fmt::Display,ops::Deref}; "
        "fn value()->impl Deref<Target=impl Display>{Box::new(3u32)} "
        "fn call(){let _: &u32=&*value();}",
        "expected &u32",
    ),
    "opaque_deref_relaxed_size_at_call": (
        "use std::{fmt::Display,ops::Deref}; "
        "fn value()->impl Deref<Target=impl Display>{Box::new(3u32)} "
        "fn need<T>(_:&T){} fn call(){need(&*value());}",
        "use std::{fmt::Display,ops::Deref}; "
        "fn value()->impl Deref<Target=impl Display + ?Sized>{Box::new(3u32)} "
        "fn need<T>(_:&T){} fn call(){need(&*value());}",
        "must be Sized",
    ),
    "nested_deref_target_size": (
        "use std::{fmt::Display,ops::Deref}; trait T { "
        "fn show(self)->impl Deref<Target=impl Display + ?Sized>;} "
        "impl T for () {fn show(self)->&'static str { \"text\" }}",
        "use std::{fmt::Display,ops::Deref}; trait T { "
        "fn show(self)->impl Deref<Target=impl Display>;} "
        "impl T for () {fn show(self)->&'static str { \"text\" }}",
        "opaque Deref target",
    ),
    "nested_deref_target_bound": (
        "use std::ops::Deref; trait T {fn show(self)->impl Deref<Target=impl Copy>;} "
        "impl T for () {fn show(self)->Box<u32>{Box::new(3)}}",
        "use std::ops::Deref; trait T {fn show(self)->impl Deref<Target=impl Copy>;} "
        "impl T for () {fn show(self)->Box<String>{Box::new(String::new())}}",
        "opaque Deref target",
    ),
    "generic_factory_nominal_identity": (
        "fn make<T>(_:T)->impl Fn()->u8{||1} fn same<T>(_:T,_:T){} "
        "fn call(){same(make(1u8),make(2u8));}",
        "fn make<T>(_:T)->impl Fn()->u8{||1} fn same<T>(_:T,_:T){} "
        "fn call(){same(make(1u8),make(2u16));}",
        "expected #Hidden",
    ),
    "generic_factory_moving_capture": (
        "fn make<T:Copy>(x:T)->impl Fn()->T{move||x} fn call(){make(1u8)();}",
        "fn make<T>(x:T)->impl Fn()->T{move||x} fn call(){make(1u8)();}",
        "reusable callback cannot move a captured value",
    ),
    "generic_factory_unsatisfied_bound": (
        "fn make<T:Copy>(x:T)->impl Fn()->T{move||x} fn call(){make(1u8)();}",
        "fn make<T:Copy>(x:T)->impl Fn()->T{move||x} fn call(){make(String::new())();}",
        "unsatisfied bound",
    ),
    "closure_propagation_boundary": (
        "fn make()->impl Fn()->Option<u8>{||{let n=Some(3u8)?;Some(n)}} "
        "fn call(){make()();}",
        "fn make()->impl Fn()->Result<u8,()>{||{let n=Some(3u8)?;Ok(n)}} "
        "fn call(){make()();}",
        "closure propagation requires the same result family",
    ),
    "nominal_opaque_identity": (
        "struct Wrap<T>(T); fn make()->Wrap<impl Sized>{Wrap(42)} "
        "fn accept<T>(_:T,_:T){} fn use_value(){accept(make().0,make().0);}",
        "struct Wrap<T>(T); fn make()->Wrap<impl Sized>{Wrap(42)} "
        "fn use_value(){let _:i32=make().0;}",
        "expected i32",
    ),
    "nominal_opaque_branch_agreement": (
        "enum Either<L,R>{Left(L),Right(R)} "
        "fn make(b:bool)->Either<impl Copy,impl Copy>{"
        "if b {Either::Left(1)} else {Either::Right(true)}}",
        "enum Either<L,R>{Left(L),Right(R)} "
        "fn make(b:bool,c:bool)->Either<impl Copy,impl Copy>{"
        "if b {Either::Left(1)} else if c {Either::Left(true)} else {Either::Right(2)}}",
        "expected i32, found bool",
    ),
    "nominal_opaque_bound": (
        "struct Wrap<T>(T); fn make()->Wrap<impl Copy>{return Wrap(42);}",
        "struct Wrap<T>(T); fn make()->Wrap<impl Copy>{return Wrap(String::new());}",
        "does not implement",
    ),
    "ranked_outlives": (
        "trait Outlives<'a>:'a {} impl<'a,T:'a> Outlives<'a> for T {} "
        "fn make()->impl for<'a> Outlives<'a>{()}",
        "trait Outlives<'a>:'a {} impl Outlives<'static> for () {} "
        "fn make()->impl for<'a> Outlives<'a>{()}",
        "does not implement",
    ),
    "self_outlives": (
        "trait Outlives<'a> where Self:'a {} impl<'a,T:'a> Outlives<'a> for T {}",
        "trait Outlives<'a> where Self:'a {} impl<'a,T> Outlives<'a> for T {}",
        "trait requires a 'a type parameter",
    ),
    "ranked_outlives_no_borrow": (
        "trait Outlives<'a>:'a {} impl<'a,T:'a> Outlives<'a> for T {} "
        "fn make(_: &i32)->impl for<'a> Outlives<'a>{()}",
        "trait Outlives<'a>:'a {} impl<'a,T:'a> Outlives<'a> for T {} "
        "fn make(x:&i32)->impl for<'a> Outlives<'a>{x}",
        "hidden type captures an unlisted lifetime",
    ),
    "associated_outlives_elision": (
        "trait Source {type Item;} impl Source for (){type Item=();} "
        "fn f(_: &i32)->impl Source<Item:'_>{()}",
        "trait Source {type Item;} impl Source for (){type Item=();} "
        "fn f(_: &i32, _: &i32)->impl Source<Item:'_>{()}",
        "associated outlives bound requires a supported lifetime",
    ),
    "associated_outlives_static": (
        "trait Source{type Item;} impl Source for (){type Item=&'static u32;} "
        "fn require<T:Source<Item:'static>>(_:T){} fn run(){require(());}",
        "trait Source{type Item;} struct Wrap<'a>(&'a i32); "
        "impl<'a> Source for Wrap<'a>{type Item=&'a i32;} "
        "fn require<T:Source<Item:'static>>(_:T){} fn run(){let n=1;require(Wrap(&n));}",
        "unsupported or unsatisfied bound",
    ),
    "block_initialization_lifetime": (
        "fn f(n:&mut i32)->impl Sized + 'static {*n} "
        "fn run(){let x;{let mut n=4;x=f(&mut n);}drop(x);}",
        "fn f(n:&mut i32)->impl Sized + '_ {n} "
        "fn run(){let x;{let mut n=4;x=f(&mut n);}drop(x);}",
        "delayed initialization requires an owned value",
    ),
    "typed_none_iterator": (
        "fn f()->Option<impl Iterator>{None::<std::slice::Iter<()>>}",
        "fn f()->Option<impl Iterator>{None::<u8>}",
        "does not implement 'Iterator'",
    ),
    "inferred_iterator_contract": (
        "trait T{fn f(&self)->impl Iterator<Item=impl Sized> + '_;} "
        "impl T for (){fn f(&self)->impl Iterator + '_{vec![()].into_iter()}}",
        "trait T{fn f(&self)->impl Iterator<Item=impl std::fmt::Display> + '_;} "
        "impl T for (){fn f(&self)->impl Iterator + '_{vec![()].into_iter()}}",
        "wrong item type",
    ),
    "opaque_into_inference": (
        "fn f()->impl Into<i32>{1i32} fn g(){let v=f().into();}",
        "fn f()->impl Into<i32>+Into<i64>{1i32} fn g(){let v=f().into();}",
        "ambiguous opaque conversion",
    ),
    "payload_bound": (
        "#[derive(Debug)] struct A; fn f()->Option<impl std::fmt::Debug>{Some(A)}",
        "struct A; fn f()->Option<impl std::fmt::Debug>{Some(A)}",
        "does not implement 'Debug'",
    ),
    "payload_identity": (
        "fn f()->Option<impl Copy>{Some(42)} fn test(){let mut a=f();a=f();}",
        "fn f()->Option<impl Copy>{Some(42)} fn g()->Option<impl Copy>{Some(42)} fn test(){let mut a=f();a=g();}",
        "expected Option<#Hidden",
    ),
    "payload_conversion": (
        "fn g()->Result<(),u8>{Err(1)} fn f()->Result<(),impl Copy>{g()?;Ok::<_,u16>(())}",
        "fn g()->Result<(),u16>{Err(1)} fn f()->Result<(),impl Copy>{g()?;Ok::<_,u8>(())}",
        "no supported from conversion",
    ),
    "payload_item": (
        "fn f(v:Vec<i32>)->Option<impl Iterator<Item=i32>>{Some(v.into_iter())}",
        "fn f(v:Vec<i32>)->Option<impl Iterator<Item=u8>>{Some(v.into_iter())}",
        "wrong item type",
    ),
    "recursive_reference": (
        "fn f<'a:'a>()->impl Sized {let _:&'a i32=f::<'a>();loop{}}",
        "fn f<'a:'a>()->impl Sized {let _:&'a i32=f::<'a>();let n=1;&n}",
        "borrow escapes",
    ),
    "recursive_array": (
        "fn f()->impl Copy {let _: [i32;2]=f(); loop{}}",
        "fn f()->impl Copy {let _: [String;2]=f(); loop{}}",
        "does not implement",
    ),
    "recursive_composite": (
        "fn f()->impl Copy {let _: (i32, u8)=f(); loop{}}",
        "fn f()->impl Copy {let _: (String, u8)=f(); loop{}}",
        "does not implement",
    ),
    "recursive_invariant": (
        "fn f<'a:'a>()->impl Sized+'a {let _: *mut &'a ()=f::<'a>(); loop{}}",
        "fn f<'a:'a>()->impl Sized {let _: *mut &'a ()=f::<'a>(); loop{}}",
        "unlisted lifetime",
    ),
    "recursive_static": (
        "fn f<'a:'static>()->impl Sized+'static {let _: *mut &'a ()=f::<'a>(); loop{}}",
        "fn f<'a:'a>()->impl Sized+'static {let _: *mut &'a ()=f::<'a>(); loop{}}",
        "must outlive",
    ),
    "function_item_bound": (
        "fn f()->impl Copy {f}",
        "fn f()->impl std::fmt::Debug {f}",
        "does not implement",
    ),
    "function_item_visibility": (
        "fn f()->impl Copy {f} fn use_it(){let item=f; item();}",
        "fn f()->impl Copy {f} fn use_it(){let item=f(); item();}",
        "unknown function",
    ),
    "iterable_item": (
        "fn f(xs:impl IntoIterator<Item=impl std::fmt::Display>){} fn run(){f(&[1]);}",
        "fn f(xs:impl IntoIterator<Item=impl std::fmt::Display>){} fn run(){f(&[()]);}",
        "unsatisfied bound",
    ),
    "iterable_compound": (
        "fn f(xs:impl IntoIterator<Item=impl std::fmt::Display+Copy>){} fn run(){f(&[String::new()]);}",
        "fn f(xs:impl IntoIterator<Item=impl std::fmt::Display+Copy>){} fn run(){f(vec![String::new()]);}",
        "unsatisfied bound",
    ),
    "iterable_static": (
        "fn f(xs:impl IntoIterator<Item=&'static i32>){} fn run(){f(&[1,2]);}",
        "fn f(xs:impl IntoIterator<Item=&'static i32>){} fn run(){let a=[1,2]; f(&[1,2]); f(&a);}",
        "does not live long enough",
    ),
    "iterable_declaration": (
        "fn f(xs:impl IntoIterator<Item=impl Copy>){}",
        "fn f(xs:impl IntoIterator<Item=impl Missing>){}",
        "unknown associated type bound",
    ),
    "recursive_fallback_bound": (
        "fn f()->impl Sized {f()}",
        "use std::fmt::Display; fn f()->impl Display {f()}",
        "does not implement 'Display'",
    ),
    "branch_obligation": (
        "fn f(c:bool)->impl Copy {if c {1u32} else {2u32}}",
        "fn f(c:bool)->impl Copy {if c {String::new()} else {String::new()}}",
        "does not implement 'Copy'",
    ),
    "generic_reference_origin": (
        "fn id<T>(v:T)->T{v} fn f(v:&'static u32)->&'static u32{id(v)}",
        "fn id<T>(v:T)->T{v} fn f<'a>(v:&'a u32)->&'static u32{id(v)}",
        "does not live long enough",
    ),
    "return_bound": (
        "trait A{fn f()->impl Copy;} impl A for (){fn f()->i32{7}}",
        "trait A{fn f()->impl Copy;} impl A for (){fn f()->String{String::new()}}",
        "does not implement",
    ),
    "return_wrapper": (
        "trait A{fn f()->Box<impl Copy>;} impl A for (){fn f()->Box<u8>{Box::new(2)}}",
        "trait A{fn f()->Box<impl Copy>;} impl A for (){fn f()->Option<u8>{Some(2)}}",
        "wrong signature",
    ),
    "nested_return_bound": (
        "struct W<T>(T); trait A{fn f()->W<impl Copy>;} impl A for (){fn f()->W<i32>{W(4)}}",
        "struct W<T>(T); trait A{fn f()->W<impl Copy>;} impl A for (){fn f()->W<String>{W(String::new())}}",
        "does not implement",
    ),
    "return_late_impl": (
        "trait Tag{} struct S; trait A{fn f()->impl Tag;} impl A for (){fn f()->S{S}} impl Tag for S{}",
        "trait Tag{} struct S; trait A{fn f()->impl Tag;} impl A for (){fn f()->S{S}}",
        "does not implement",
    ),
    "return_generic_visibility": (
        "trait A{fn f(&self)->impl Copy;} impl A for i32{fn f(&self)->i32{*self}} "
        "fn g<T:A>(x:T){let _=x.f();} fn use_it(){g(5);}",
        "trait A{fn f(&self)->impl Copy;} impl A for i32{fn f(&self)->i32{*self}} "
        "fn g<T:A>(x:T){let _:i32=x.f();} fn use_it(){g(5);}",
        "expected i32",
    ),
    "return_projection": (
        "trait X{type Out;} trait A{fn f()->impl Sized;} impl<T:X> A for T where <T as X>::Out:Sized {fn f(){}}",
        "trait X{type Out;} trait A{fn f()->impl Sized;} impl<T> A for T where <T as X>::Out:Sized {fn f(){}}",
        "projection requires",
    ),
    "nested_display": (
        "fn show(v:&Vec<impl std::fmt::Display>){} fn probe(){show(&vec![2]);}",
        "fn show(v:&Vec<impl std::fmt::Display>){} fn probe(){show(&vec![()]);}",
        "unsatisfied bound",
    ),
    "precise_capture": (
        "fn f<'a,T>(x:&'a T)->impl Sized+use<'a,T>{x}",
        "fn f<'a,T>(x:&'a T)->impl Sized+use<T>{x}",
        "unlisted lifetime",
    ),
    "trait_capture": (
        "trait A<'a>{fn f()->impl Sized+use<'a,Self>;}",
        "trait A<'a>{fn f()->impl Sized+use<Self>;}",
        "missing precise capture",
    ),
    "associated_opaque": (
        "trait A{type X;} impl A for (){type X=i32;} fn f()->impl A<X=impl Copy>{}",
        "trait A{type X;} impl A for (){type X=String;} fn f()->impl A<X=impl Copy>{}",
        "does not implement",
    ),
    "all_return_bounds": (
        "fn f<T:Copy>(x:T)->impl Clone+Copy {x}",
        "fn f<T:Clone>(x:T)->impl Clone+Copy {x}",
        "does not implement",
    ),
    "borrow_outlives": (
        "fn f<'a,'b>(x:&'a u32)->impl Sized+'b where 'a:'b {x}",
        "fn f<'a,'b>(x:&'a u32)->impl Sized+'b {x}",
        "does not outlive",
    ),
    "static_borrow": (
        "fn f<'a:'static>(x:&'a u32)->impl Sized+'static {x}",
        "fn f<'a>(x:&'a u32)->impl Sized+'static {x}",
        "does not outlive",
    ),
    "unsized_ref": (
        "fn f<T:?Sized>(_:impl AsRef<T>){} fn g(){f::<str>(String::new());}",
        "fn f<T:?Sized>(_:impl AsRef<T>){} fn g(){f::<str>(1u8);}",
        "unsatisfied bound",
    ),
    "static_argument": (
        "fn f(x:impl Copy+'static){} fn g(){let n=7;f(n);}",
        "fn f(x:impl Copy+'static){} fn g(){let n=7;f(&n);}",
        "does not live long enough",
    ),
    "conversion": (
        "struct R{v:String} impl R {fn new(x:impl Into<String>)->Self{Self{v:x.into()}}}",
        "struct R{v:String} impl R {fn new(x:impl ToString)->Self{Self{v:x.into()}}}",
        "missing an Into",
    ),
    "anonymous_unit": (
        "fn receive<T>(value: impl FnOnce() -> T) { let _ = value; }",
        "fn receive<T>(value: impl FnOnce() -> T) { let () = value; }",
        "anonymous argument",
    ),
    "anonymous_result": (
        "fn capture(v:impl Copy) -> impl Copy {v}",
        "fn capture(v:impl Copy) -> i32 {v}",
        "expected i32",
    ),
    "default_target": (
        "use std::ops::Deref; trait A {fn x() -> impl Deref<Target=u8> {&2u8}}",
        "use std::ops::Deref; trait A {fn x() -> impl Deref<Target=u16> {&2u8}}",
        "Deref target",
    ),
    "async_static": (
        "trait A{} trait T {async fn value() -> &'static (impl A + 'static);}",
        "trait A{} trait T {async fn value() -> &'static impl A;}",
        "'static opaque bound",
    ),
    "callback_capture": (
        "trait A {fn cb() -> impl Fn() + 'static;} fn get<T:A>() -> Box<dyn Fn()> {Box::new(<T as A>::cb())}",
        "trait A {fn cb() -> impl Fn();} fn get<T:A>() -> Box<dyn Fn()> {Box::new(<T as A>::cb())}",
        "opaque callback",
    ),
    "capture_bound": (
        "fn capture<T:'static>(x:T) -> impl Sized + 'static {x}",
        "fn capture<T>(x:T) -> impl Sized + 'static {x}",
        "'static type parameter",
    ),
    "required_bound": (
        "fn capture<T:Copy>(v:T) -> impl Copy {v}",
        "fn capture<T>(v:T) -> impl Copy {v}",
        "does not implement",
    ),
    "impl_shadow": (
        "struct A<'a>(&'a u8); impl<'a> A<'a> { fn x<'b>()->impl Sized {} }",
        "struct A<'a>(&'a u8); impl<'a> A<'a> { fn x<'a>()->impl Sized {} }",
        "shadows",
    ),
    "recursive_input": (
        "fn f<T>(x:T) -> impl Sized {if false {return f(x);} ()}",
        "fn f<T>(x:T) -> impl Sized {if false {return f(Some(x));} ()}",
        "cannot resolve opaque",
    ),
    "discarded_call": (
        "fn f<T>(x:T) -> impl Sized {let _=f::<u8>(2); x}",
        "fn f<T>(x:T) -> impl Sized {let _:u8=f::<u8>(2); x}",
        "cannot resolve opaque",
    ),
    "permutation": (
        "fn f<X,Y>() -> impl Sized {let _:X=f::<X,Y>(); let _:Y=f::<Y,X>(); loop{}}",
        "fn f<X,Y>() -> impl Sized {let _:X=f::<X,Y>(); let _:X=f::<Y,X>(); loop{}}",
        "inconsistent defining",
    ),
    "wrapped_closure": (
        "fn wrap(f: impl Fn()) -> impl Fn(){move || f()} fn make()->impl Fn(){wrap(||{})}",
        "fn wrap(f: impl Fn()) -> impl Fn(){move || f()} fn make()->impl Fn(){wrap(make())}",
        "recursive opaque callback",
    ),
    "hidden_assignment": (
        "fn n()->impl Copy {3} fn get(){let _=n();}",
        "fn n()->impl Copy {3} fn get(){let _:i32=n();}",
        "expected i32",
    ),
    "different_factories": (
        "fn a()->impl Copy {3} fn b()->impl Copy {7} fn get(x:bool){let y=if x {a()} else {a()};}",
        "fn a()->impl Copy {3} fn b()->impl Copy {7} fn get(x:bool){let y=if x {a()} else {b()};}",
        "expected",
    ),
    "hidden_format": (
        'use std::fmt::Debug; fn v()->impl Debug {4} fn show(){println!("{:?}",v());}',
        'use std::fmt::Debug; fn v()->impl Debug {4} fn show(){println!("{}",v());}',
        "does not expose",
    ),
    "explicit_arguments": (
        "fn take<T>(x:T,v:impl Copy){} fn entry(){take::<i32>(1,true);}",
        "fn take<T>(x:T,v:impl Copy){} fn entry(){take::<i32,bool>(1,true);}",
        "type parameters",
    ),
}

RUNTIME = {
    "recursive_opaque_object_assignment": """
trait Trait<T> { fn value(&self) -> i32; }
impl Trait<()> for () { fn value(&self) -> i32 { 37 } }
fn test(recurse: bool) -> &'static dyn Trait<impl Sized> {
    if recurse {
        let mut x = test(false);
        let y: &'static (dyn Trait<()> + Send) = &();
        x = y;
        println!("{} {}", x.value(), y.value());
    }
    let out: &'static dyn Trait<()> = &();
    out
}
fn main() { println!("{}", test(true).value()); }
""",
    "recursive_opaque_object_upcast": """
trait Trait<T> { fn value(&self) -> i32; }
impl Trait<()> for () { fn value(&self) -> i32 { 37 } }
fn test(recurse: bool) -> &'static (dyn Trait<impl Sized> + Send) {
    if recurse {
        let x = test(false);
        let _: &'static dyn Trait<()> = x;
    }
    let out: &'static (dyn Trait<()> + Send) = &();
    out
}
fn main() { println!("{}", test(true).value()); }
""",
    "operator_glob_local_shadow": """
use std::ops::*;
trait Add { fn add(self, x: i32) -> i32; }
impl Add for i32 { fn add(self, x: i32) -> i32 { self + x + 100 } }
fn main() { println!("{}", 5i32.add(2)); }
""",
    "scoped_operator_glob": """
mod scoped {
    use core::{ops::*};
    pub fn value(x: i32) -> i32 { x.add(2).mul(3) }
}
fn main() { println!("{}", scoped::value(5)); }
""",
    "borrowed_opaque_result": """
trait Read { fn number(&self) -> i32; }
impl Read for i32 { fn number(&self) -> i32 { *self } }
fn bar(_: &str) -> &impl Read { &42i32 }
fn unit() -> &'static () { &() }
fn main() {
    let text = String::from("input");
    println!("{}", bar(text.as_str()).number());
    let _ = unit();
}
""",
    "generic_trait_opaque_result": """
use std::fmt::Debug;
trait Factory { fn make<T: Default + Debug>(&self) -> impl Debug; }
impl Factory for () {
    fn make<T: Default + Debug>(&self) -> impl Debug { T::default() }
}
trait Describe { fn name<T>(&self) -> impl Debug; }
impl Describe for () {
    fn name<T>(&self) -> impl Debug { format!("type {}", std::any::type_name::<T>()) }
}
fn main() {
    println!("{:?} {:?}", ().make::<u32>(), ().make::<bool>());
    println!("{:?}", ().name::<Vec<(Option<String>, &str)>>());
}
    """,
    "opaque_return_borrows_receiver": """
trait Snapshot { fn snapshot(&self) -> impl std::fmt::Debug + '_; }
impl Snapshot for String {
    fn snapshot(&self) -> impl std::fmt::Debug + '_ { (self,) }
}
fn id<T>(x:T)->T{x}
fn main() {
    let mut s = String::from("yes");
    let value = id(s.snapshot());
    println!("{:?}", value);
    drop(value);
    s.push_str("!");
    println!("{}", s);
    println!("{:?}", String::from("temporary").snapshot());
}
    """,
    "nested_deref_target": """
use std::{fmt::Display, ops::Deref};
trait Read {
    fn text(self) -> impl Deref<Target = impl Display + ?Sized>;
}
struct Label;
struct Number;
impl Read for Label {
    fn text(self) -> &'static str { "sample" }
}
impl Read for Number {
    fn text(self) -> Box<u32> { Box::new(23) }
}
fn require(_: impl Deref<Target = impl Display + ?Sized>) {}
fn label() -> impl Deref<Target = impl Display + ?Sized> { "opaque" }
fn number() -> impl Deref<Target = impl Display> { Box::new(7) }
fn debug_label() -> impl Deref<Target = impl std::fmt::Debug + ?Sized> { "debug" }
fn main() {
    println!("{:?} {:?}", &*Label.text(), &*Number.text());
    println!("{} {} {:?}", &*label(), &*number(), &*debug_label());
    require(Label.text());
    require(Number.text());
}
    """,
    "higher_order_closure_factory": """
struct State;
fn bind<T, U, A, B, F>(mut a: A, mut f: F)
    -> impl FnMut(&mut State) -> Result<U, ()>
where A: FnMut(&mut State) -> Result<T, ()>,
      F: FnMut(T) -> B,
      B: FnMut(&mut State) -> Result<U, ()>
{
    move |state| { let r = a(state)?; f(r)(state) }
}
fn atom<T>(x:T) -> impl FnMut(&mut State) -> Result<T, ()> {
    let mut x = Some(x);
    move |_| x.take().map_or(Err(()), Ok)
}
fn compare(x:i32) -> bool { println!("map {}", x); x > 4 }
fn main() {
    let mut f = bind(atom(5), |x| atom(compare(x)));
    println!("{:?}", f(&mut State));
    println!("{:?}", f(&mut State));
    println!("done");
}
    """,
    "owned_mutable_callback_copied_by_value": """
fn wrap<F: FnMut() -> i32>(mut f:F) -> impl FnMut() -> i32 { move || f() }
fn main() {
    let mut state = 0;
    let mut source = move || { state += 1; state };
    let mut a = wrap(source);
    let mut b = wrap(source);
    println!("{} {} {} {}", a(), a(), b(), source());
}
    """,
    "generic_closure_factory": """
fn make<T: Copy>(value: T) -> impl FnMut() -> T {
    let mut calls = 0;
    move || {
        let copy: T = value;
        calls += 1;
        assert!(calls < 3);
        copy
    }
}
fn main() {
    let mut a = make(17i32);
    let mut b = make(false);
    println!("{} {} {}", a(), b(), a());
    println!("{}", make(9u8)());
}
    """,
    "result_from_generic_factory": """
struct State;
fn atom<T>(value: T) -> impl FnMut(&mut State) -> Result<T, ()> {
    let mut value = Some(value);
    move |_| value.take().map_or(Err(()), Ok)
}
fn main() {
    let mut state = State;
    let mut atom = atom(5u32);
    println!("{:?} {:?}", atom(&mut state), atom(&mut state));
}
    """,
    "closure_propagation_returns_locally": """
fn keep(value: i32) -> impl FnMut() -> Result<i32, i32> {
    let mut value = Some(value);
    move || { let n = value.take().ok_or(7)?; println!("body"); Ok(n + 1) }
}
fn main() {
    let mut f = keep(10);
    println!("{:?}", f());
    println!("{:?}", f());
    let pick = |x:Option<u8>| -> Option<u8> { Some(x? + 1) };
    println!("{:?} {:?}", pick(Some(3)), pick(None));
    println!("done");
}
    """,
    "nominal_opaque_generic_enum": """
use std::ops::Add;
trait Take<T> { fn take(self) -> T; }
struct Value<T>(T);
impl<T> Take<T> for Value<T> { fn take(self) -> T { self.0 } }
enum Either<L,R> { Left(L), Right(R) }
impl<L,R> Either<L,R> {
    fn converge<T>(self) -> T where L:Take<T>, R:Take<T> {
        match self { Either::Left(x)=>x.take(), Either::Right(x)=>x.take() }
    }
}
fn wrap(a:u32,left:bool) -> Either<impl Take<u32>, impl Take<u32>> {pick(a,2u32,left)}
fn pick<A:Add<B>, B>(a:A,b:B,left:bool)
    -> Either<impl Take<<A as Add<B>>::Output>, impl Take<<A as Add<B>>::Output>> {
    if left { Either::Left(Value(a+b)) } else { Either::Right(Value(a+b)) }
}
fn main(){println!("{} {}", wrap(40,true).converge(), wrap(7,false).converge());}
    """,
    "ranked_outlives_dispatch": """
trait Outlives<'a>: 'a {fn value(&self)->i32;}
impl<'a, T: 'a> Outlives<'a> for T {fn value(&self)->i32 {42}}
fn make(_: &i32) -> impl for<'a> Outlives<'a> {()}
fn require_static<T: 'static>(_:T) {}
fn main(){let x=make(&11); println!("{}", x.value());require_static(x);}
    """,
    "associated_outlives_dispatch": """
trait Source { type Item; fn value(&self)->u32; }
impl Source for () {type Item=u32; fn value(&self)->u32{42}}
trait Factory {fn build(&self)->impl Source<Item:'_>;}
impl Factory for () {fn build(&self)->impl Source<Item:'_>{()}}
fn read<T:Source<Item:'static>>(x:T)->u32 {x.value()}
fn main(){let f=().build(); println!("{} {}",f.value(),read(()));}
    """,
    "opaque_block_initialization": """
        struct Log;
        impl Drop for Log { fn drop(&mut self) { println!("drop"); } }
        fn f(n: &mut i32) -> impl std::fmt::Display + 'static {
            *n += 1;
            *n
        }
        fn main() {
            let value;
            {
                let log = Log;
                let mut n = 4;
                value = f(&mut n);
                // The assignment is the final statement in this block.
            }
            println!("{}", value);
        }
    """,
    "bare_iterator": """
        fn absent()->Option<impl Iterator>{None::<std::slice::Iter<u8>>}
        fn numbers()->impl Iterator{vec![1,2,3].into_iter()}
        fn units()->impl Iterator<Item=impl Sized>{vec![()].into_iter()}
        fn main(){println!("{} {} {}", absent().is_none(), numbers().count(), units().count());}
    """,
    "generic_array_into": """
        fn pair<T>(a:T,b:T)->impl Into<[T;2]>{[a,b]}
        fn bytes()->impl Into<[u8;2]>{[0,255]}
        fn main(){println!("{:?} {:?}",pair(3,5).into(),bytes().into());}
    """,
    "nested_iterator": """
        fn take(x: &mut Option<Vec<i32>>) -> Option<impl Iterator<Item=i32>> {
            x.take().map_or(None, |v| Some(v.into_iter()))
        }
        fn main() {
            let mut x = Some(vec![2,3,4]);
            let mut it = take(&mut x).unwrap();
            println!("{:?}", it.next());
            for n in it { println!("{}", n); }
            println!("{}", take(&mut x).is_none());
        }
    """,
    "nested_results": """
        use std::fmt::Debug;
        fn source(b: bool) -> Result<(), u8> { if b { Ok(()) } else { Err(11) } }
        fn convert(b: bool) -> Result<(), impl Debug> { source(b)?; Ok::<_,u16>(()) }
        fn pick(b: bool) -> Result<impl Debug, impl Debug> {
            if b { Ok(1) } else { Err(true) }
        }
        fn early(b: bool) -> Result<i32, impl Debug> {
            if b { return Err(3); }
            Ok(5)
        }
        fn main() {
            println!("{:?} {:?}", convert(true), convert(false));
            println!("{:?} {:?}", pick(true), pick(false));
            println!("{:?} {:?}", early(true), early(false));
        }
    """,
    "function_item_layout": """
        fn hide() -> impl Copy { hide }
        fn inc(x: i32) -> i32 { x + 1 }
        fn main() {
            let a = hide();
            let b = a;
            let f = inc;
            let g = f;
            println!("{} {} {} {}", std::mem::size_of_val(&a), std::mem::align_of_val(&b), f(4), g(6));
        }
    """,
    "opaque_callback_choice": """
        fn inc(x: &i32) -> i32 { *x + 1 }
        fn dec(x: &i32) -> i32 { *x - 1 }
        fn select(x: fn(&i32)->i32, y: fn(&i32)->i32, b: bool) -> impl Copy {
            if b { x } else { y }
        }
        fn apply(f: fn(&i32)->i32) -> impl std::fmt::Display { f(&7) }
        fn main() {
            let item = select(inc, dec, false);
            println!("{} {} {}", std::mem::size_of_val(&item), apply(inc), apply(dec));
        }
    """,
    "iterable_sources": """
        use std::fmt::Display;
        fn show(xs: impl IntoIterator<Item = impl Display + Copy>) {
            for x in xs { println!("{}", x); }
        }
        fn main() {
            let a = [5, 6];
            show(&a);
            show(vec!["ab", "cd"]);
            show(1..4);
            show(a.iter());
            show(vec![7, 8].into_iter());
        }
    """,
    "conditional_and_recursive_results": """
        use std::fmt::Display;
        fn choose(c:bool)->impl Display {let y=3u32; if c {y} else {7u32}}
        fn count(n:u32)->impl Display {if n==0 {return count(1);} 42u32}
        fn main(){println!("{} {} {}", choose(true),choose(false),count(0));}
    """,
    "const_and_anonymous": """
        trait Size { fn size(self)->usize; }
        impl Size for u8 { fn size(self)->usize { self as usize } }
        fn sum<const N:usize>(v:impl Size)->usize { N + v.size() }
        fn main(){println!("{} {}", sum::<4>(16u8),sum::<5>(7u8));}
    """,
    "refined_return": """
        use std::fmt::Display;
        trait Show { fn value(&self) -> impl Display; }
        impl Show for i32 { fn value(&self) -> i32 { *self } }
        impl Show for &'static str { fn value(&self) -> &'static str { *self } }
        fn show<T: Show>(x: T) { println!("{}", x.value()); }
        fn main() {
            let n: i32 = 5i32.value();
            show(n + 1);
            println!("{}", "hello".value());
        }
    """,
    "nested_refined_return": """
        trait Make { fn make() -> Box<impl Sized>; }
        impl Make for () { fn make() -> Box<i32> { Box::new(11) } }
        fn main() { let x: Box<i32> = <() as Make>::make(); println!("{}", *x); }
    """,
    "nested_display": """
fn show(v: &Vec<impl std::fmt::Display>) {
    for item in v { println!("{}", item); }
}
fn main() { show(&vec![2,3]); show(&vec!["alpha","beta"]); }
""",
    "combined_bounds": """
        use std::fmt::{Display, Debug};
        fn hide(v:impl Clone+Display+Debug)->impl Debug+Display {v}
        fn main(){let x=hide(32); println!("{} {:?}",x,x);}
    """,
    "distinct_inputs": """
        use std::fmt::Debug;
        fn show(x:impl Debug, y:impl Debug) {println!("{:?} {:?}",x,y);}
        fn main(){show(17,true);show(false,23u64);}
    """,
    "opaque_dispatch": """
        use std::fmt::Display;
        fn number() -> impl Display {31u64}
        fn main(){let item=number();println!("{}",item);}
    """,
    "opaque_identity": """
        use std::fmt::Debug;
        fn hide(x:impl Debug)->impl Debug{x}
        fn main(){println!("{:?} {:?}",hide(9i32),hide(true));}
    """,
    "opaque_closure": """
        fn twice(f:impl Fn(&i32)->i32) -> i32 {f(&2)+f(&4)}
        fn main(){println!("{}",twice(|x| x*3));}
    """,
}


def exercise(driver, work, name, source, rejection="", execute=False):
    path = work / f"{name}.rs"
    path.write_text(source, encoding="utf-8")
    outputs = []
    for candidate in (False, True):
        exe = work / ("generated" if candidate else "reference")
        if candidate:
            cmd = [driver, "build" if execute else "check", path]
        else:
            cmd = ["rustc", "--edition=2021", "-Awarnings", path]
            if not execute:
                cmd += ["--emit=metadata"]
        if execute:
            cmd += ["-o", exe]
        result = subprocess.run(cmd, cwd=work, capture_output=True, timeout=60)
        if result.returncode != int(bool(rejection)) or (
                candidate and rejection and rejection.encode() not in result.stderr):
            raise AssertionError((name, cmd[0], rejection, result.returncode, result.stderr))
        if execute:
            binary = subprocess.run([exe], cwd=work, capture_output=True, check=True, timeout=5)
            outputs.append((binary.stdout, binary.stderr))
    if execute and outputs[0] != outputs[1]:
        raise AssertionError((name, outputs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    driver = args.driver.resolve()
    if (ROOT / ".toolchain/bin/blood").is_file():
        os.environ.setdefault("BLOOD", str(ROOT / ".toolchain/bin/blood"))
    with tempfile.TemporaryDirectory(prefix="tetanus-opaque-") as work:
        for name, (valid, invalid, reason) in PAIRS.items():
            exercise(driver, Path(work), name, valid + " fn main() {}")
            exercise(driver, Path(work), name, invalid + " fn main() {}", reason)
        for name, source in RUNTIME.items():
            exercise(driver, Path(work), name, source, execute=True)
    print(f"Opaque results matched Rust on {len(PAIRS)} pairs and {len(RUNTIME)} executions")


if __name__ == "__main__":
    main()
