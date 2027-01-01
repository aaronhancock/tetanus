"""Compare valid and invalid region constraints against rustc, including unused bodies."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REF = "struct View<'v>{x:&'v u32}"
PAIR = "struct Pair<'x,'y>{a:&'x i32,b:&'y i32}"
WRITER = REF + "impl<'x> View<'x>{fn touch(&'x mut self){}}"

# Each row changes the constraint that makes the first program legal.
TREE = "enum Tree<'a>{Leaf(i32),Pair(&'a Tree<'a>,&'a Tree<'a>)}"
ALIASED_TREE = """
enum Node<'a> { Link(Link<'a>), End(i32) }
type Link<'a> = NodeRef<'a>;
type NodeRef<'a>=&'a Node<'a>;
"""
ALIAS_RECEIVER = """
struct Context<'a> { data: &'a i32 }
impl<'a> Context<'a> {
    fn take(&mut self, _: Link) {}
    fn shorter(&mut self, node: Link) {
        let local = Node::Link(node);
        self.take(&local);
    }
}
"""
ALIAS_CONTEXT = "struct Context<'a>{data:&'a i32} impl<'a> Context<'a>{fn take(&mut self, _: Link<'a>){}}"
CASES = {
    "forward_borrow_alias_return": (
        ALIASED_TREE + "fn f<'a>(node: Link<'a>) -> Link<'a> { node }",
        ALIASED_TREE + "fn f<'a>(node: Link<'a>) -> Link<'static> { node }",
    ),
    "forward_borrow_alias_static_argument": (
        ALIASED_TREE + "fn accept(_: Link<'static>) {} fn f(x: Link<'static>) { accept(x); }",
        ALIASED_TREE + "fn accept(_: Link<'static>) {} fn f(x: Link) { accept(x); }",
    ),
    "forward_borrow_alias_outlives": (
        ALIASED_TREE + "fn f<'a: 'b, 'b>(node: Link<'a>, _: Link<'b>) -> Link<'b> { node }",
        ALIASED_TREE + "fn f<'a, 'b>(node: Link<'a>, _: Link<'b>) -> Link<'b> { node }",
    ),
    "forward_borrow_alias_elision": (
        ALIASED_TREE + "fn f(node: Link) -> Link { node }",
        ALIASED_TREE + "fn f(node: Link, _: Link) -> Link { node }",
    ),
    "forward_borrow_alias_mutable_receiver": (
        ALIASED_TREE + ALIAS_RECEIVER,
        ALIASED_TREE + ALIAS_RECEIVER.replace("self, _: Link)", "self, _: Link<'a>)"),
    ),
    "forward_borrow_alias_local_receiver": (
        ALIASED_TREE + ALIAS_CONTEXT
        + "fn f(){let bias=1;let mut ctx=Context{data:&bias};let outer=Node::End(0);ctx.take(&outer);}",
        ALIASED_TREE + ALIAS_CONTEXT
        + "fn f(){let bias=1;let mut ctx=Context{data:&bias};let outer=Node::End(0);"
        "{let inner=Node::End(1);ctx.take(&inner);}ctx.take(&outer);}",
    ),
    "forward_borrow_alias_returned_receiver": (
        ALIASED_TREE + ALIAS_CONTEXT
        + "fn f<'a>(bias:&'a i32,node:Link<'a>)->Context<'a>{let mut ctx=Context{data:bias};ctx.take(node);ctx}",
        ALIASED_TREE + ALIAS_CONTEXT
        + "fn f<'a>(bias:&'a i32)->Context<'a>{let mut ctx=Context{data:bias};"
        "let node=Node::End(0);ctx.take(&node);ctx}",
    ),
    "trait_object_outlives": (
        "trait A<'a>:'a{} struct Wrap<'a,'b:'a>{x:Box<dyn A<'a>+'b>}",
        "trait A<'a>:'a{} struct Wrap<'a,'b>{x:Box<dyn A<'a>+'b>}",
    ),
    "impl_trait_lifetime_declaration": (
        "trait A<'a>:'a{} trait B<'a>{} impl<'a,T:A<'a>> B<'a> for T{}",
        "trait A<'a>:'a{} trait B<'a>{} impl<T:A<'a>> B<'a> for T{}",
    ),
    "generic_call_outlives": (
        "trait Outlives<'a>:'a{} struct Invariant<'a>{x:Option<&'a mut &'a i32>} "
        "fn require<'a,T:'a>(x:Invariant<'a>,v:T){} "
        "fn f<'a,T:Outlives<'a>>(x:Invariant<'a>,v:T){require(x,v)}",
        "trait Outlives<'a>:'a{} struct Invariant<'a>{x:Option<&'a mut &'a i32>} "
        "fn require<'a,T:'a>(x:Invariant<'a>,v:T){} "
        "fn f<'a,'b,T:Outlives<'b>>(x:Invariant<'a>,v:T){require(x,v)}",
    ),
    "default_call_outlives": (
        "trait Outlives<'a>:'a{} struct Invariant<'a>{x:Option<&'a mut &'a i32>} "
        "fn require<'a,T:'a>(x:Invariant<'a>,v:T){} "
        "trait Parent<'a>:Sized+Outlives<'a>{fn f(self,x:Invariant<'a>){require(x,self)}}",
        "struct Invariant<'a>{x:Option<&'a mut &'a i32>} "
        "fn require<'a,T:'a>(x:Invariant<'a>,v:T){} "
        "trait Parent<'a>:Sized{fn f(self,x:Invariant<'a>){require(x,self)}}",
    ),
    "raw_lifetime_alias": (
        "fn f<'a>(x:&'r#a i32)->&'a i32{x}",
        "fn f<'a,'r#a>(x:&'a i32)->&'a i32{x}",
    ),
    "destructured_parameter": (
        PAIR + "fn pick<'x,'y>(Pair{a:n,..}:Pair<'x,'y>)->&'x i32{n}",
        PAIR + "fn pick<'x,'y>(Pair{b:n,..}:Pair<'x,'y>)->&'x i32{n}",
    ),
    "variant_promotion": (
        TREE + "fn f<'a,T>(n:i32,t:T)->&'a Tree<'a>{&Tree::Leaf(3)}",
        TREE + "fn f<'a,T>(n:i32,t:T)->&'a Tree<'a>{&Tree::Leaf(n)}",
    ),
    "child_outlives_tree": (
        TREE + "fn f<'a,'b:'a>(x:&'a Tree<'a>,y:&'b Tree<'b>)->Tree<'a>{Tree::Pair(x,y)}",
        TREE + "fn f<'a,'b>(x:&'a Tree<'a>,y:&'b Tree<'b>)->Tree<'a>{Tree::Pair(x,y)}",
    ),
    "child_projection": (
        TREE + "fn f<'a>(x:&Tree<'a>)->&'a Tree<'a>{match x{&Tree::Pair(a,_)=>a,_=>panic!()}}",
        TREE + "fn f<'a,'b>(x:&Tree<'a>)->&'b Tree<'b>{match x{&Tree::Pair(a,_)=>a,_=>panic!()}}",
    ),
    "local_parent": (
        TREE + "fn f<'a>(x:&'a Tree<'a>)->Tree<'a>{let n=Tree::Pair(x,x);n}",
        TREE + "fn f<'a>(x:&'a Tree<'a>)->Tree<'a>{let n=Tree::Pair(x,x);Tree::Pair(&n,x)}",
    ),
    "borrowed_tuple_copy": (
        "fn f(x:&(i32,i32))->i32{let &(n,_)=x;n}",
        "fn f(x:&(String,i32))->String{let &(n,_)=x;n}",
    ),
    "wrapped_pointer": (
        "struct A<'a>(&'a ()); struct S<T>(T);"
        "fn f<'s>(v:&mut S<fn(A<'s>)>,y:S<for<'b> fn(A<'b>)>){*v=y;}",
        "struct A<'a>(&'a ()); struct S<T>(T);"
        "fn f<'s>(v:&mut S<for<'b> fn(A<'b>)>,y:S<fn(A<'s>)>){*v=y;}",
    ),
    "borrowed_inherent_receiver": (
        "#[derive(Copy,Clone)] struct W<T>(T);impl<T> W<T>{fn consume(self){}}"
        "fn f<T:Copy>(w:&W<T>){w.consume();}",
        "#[derive(Copy,Clone)] struct W<T>(T);impl<T> W<T>{fn consume(self){}}"
        "fn f<T>(w:&W<T>){w.consume();}",
    ),
    "closure_binder": (
        "fn f(x:Box<dyn for<'r> FnMut(&'r usize)>){ }",
        "fn f(x:Box<dyn for<'r> FnMut(&'s usize)>){ }",
    ),
    "pointer_binder": (
        "type Handler = for<'r> fn(&'r i32);",
        "type Handler = for<'r,'r> fn(&'r i32);",
    ),
    "transitive_call": (
        "fn take<'a:'b,'b,T:'a>(_:T){} fn f<'b>(x:&'b mut u32){take::<'_,'b,_>(x);}",
        "fn take<'a:'b,'b,T:'a>(_:T){} fn f<'b>(){take::<'_,'b,_>(&mut 1u32);}",
    ),
    "reserved": (
        "fn look<'x>(p:&'x i32){}",
        "fn look<'let>(p:&'let i32){}",
    ),
    "tuple_variant": (
        "enum V<'x>{X(&'x i32)}",
        "enum V{X(&i32)}",
    ),
    "named_variant": (
        "enum V<'x>{X{n:&'x i32}}",
        "enum V<'x>{X{n:&'y i32}}",
    ),
    "vector": (
        "fn put<'a>(v:&mut Vec<&'a i32>, x:&'a i32){v.push(x);}",
        "fn put(v:&mut Vec<&i32>, x:&i32){v.push(x);}",
    ),
    "vector_record": (
        REF + "fn put<'a,'b:'a>(mut v:Vec<View<'a>>, x:View<'b>){v.push(x);}",
        REF + "fn put<'a,'b>(mut v:Vec<View<'a>>, x:View<'b>){v.push(x);}",
    ),
    "nested": (
        "fn f<'a:'b,'b>(){let x:Option<&'b &'a u32>=None;}",
        "fn f<'a,'b>(){let x:Option<&'b &'a u32>=None;}",
    ),
    "implied": (
        "fn f<'a,'b>(p:&'b &'a u32){let x:Option<&'b &'a u32>=None;}",
        "fn f<'a,'b>(p:&'a &'b u32){let x:Option<&'b &'a u32>=None;}",
    ),
    "generic": (
        "fn f<'a:'b,'b,T>(p:T){let x:Option<&'b &'a u32>=None;}",
        "fn f<'a,'b,T>(p:T){let x:Option<&'b &'a u32>=None;}",
    ),
    "covariance": (
        PAIR + "fn f<'a:'b,'b>(x:Pair<'a,'b>){let _:Pair<'b,'b>=x;}",
        PAIR + "fn f<'a:'b,'b>(x:Pair<'a,'b>){let _:Pair<'a,'a>=x;}",
    ),
    "return_record": (
        REF + "fn f<'a>(x:&'a u32)->View<'a>{View{x:x}}",
        REF + "fn f<'a>(x:&u32)->View<'a>{View{x:x}}",
    ),
    "projection": (
        REF + "fn f<'a>(v:&View<'a>)->View<'a>{View{x:v.x}}",
        REF + "fn f<'a,'b>(v:&View<'a>)->View<'b>{View{x:v.x}}",
    ),
    "indexed": (
        "fn f<'a>(v:&mut Vec<&'a str>){v.push(v[0]);}",
        "fn f<'a,'b>(v:&mut Vec<&'a str>,w:&Vec<&'b str>){v.push(w[0]);}",
    ),
    "receiver": (
        WRITER + "fn f<'a>(x:&'a mut View<'a>){x.touch();}",
        WRITER + "fn f(x:&mut View){x.touch();}",
    ),
    "branch": (
        "trait T{fn choose<'a>(x:&'a i32,y:&'a i32)->&'a i32{if x>y{x}else{y}}}",
        "trait T{fn choose<'a>(x:&i32,y:&'a i32)->&'a i32{if x>y{x}else{y}}}",
    ),
    "static_argument": (
        "fn g<T>(x:&'static i32)->&'static i32{f(x)}fn f(x:&'static i32)->&'static i32{x}",
        "fn g<T>(x:i32)->&'static i32{f(&x)}fn f(x:&'static i32)->&'static i32{x}",
    ),
    "self_return": (
        REF + "impl<'x> View<'x>{async fn get(x:&'x u32)->Self{View{x:x}}}"
        "async fn f(){let n=3u32;let v={View::get(&n).await};drop(v);}",
        REF + "impl<'x> View<'x>{async fn get(x:&'x u32)->Self{View{x:x}}}"
        "async fn f(){let v={let n=3u32;View::get(&n).await};drop(v);}",
    ),
    "propagate_error": (
        "async fn f<'a>(s:&'a str)->Result<(),&'a str>{Err(s)?;Ok(())}",
        "async fn f<'a>()->Result<(),&'a str>{let s=String::new();let a=&s[..];Err(a)?;Ok(())}",
    ),
    "returned_error": (
        "fn f<'a>(s:&'a str)->Result<(),&'a str>{Err(s)}",
        "fn f<'a>(s:&str)->Result<(),&'a str>{Err(s)}",
    ),
    "static_field": (
        "struct View<T:'static>{x:&'static T}",
        "struct View<T>{x:&'static T}",
    ),
    "projection_after_binding": (
        "struct Ref<'a,T>{v:&'a T} fn f<'a>(x:Ref<'a,i32>,v:&mut Vec<Ref<'a,i32>>){let a=Ref{v:x.v};v.push(a);}",
        "struct Ref<'a,T>{v:&'a T} fn f<'a>(x:Ref<i32>,v:&mut Vec<Ref<'a,i32>>){let a=Ref{v:x.v};v.push(a);}",
    ),
    "bound_result": (
        "trait Get<'a>{fn get(&self)->&'a i32;}fn f<'a:'b,'b,T:Get<'a>>(v:T)->&'b i32{v.get()}",
        "trait Get<'a>{fn get(&self)->&'a i32;}fn f<'a,'b,T:Get<'a>>(v:T)->&'b i32{v.get()}",
    ),
    "supertrait_regions": (
        "trait A<'a>{}trait B<'a,'b>:A<'a>{} struct S<'a,'b>(&'a u8,&'b u8);"
        "impl<'a,'b>A<'a> for S<'a,'b>{} impl<'x,'y>B<'x,'y> for S<'x,'y>{}",
        "trait A<'a>{}trait B<'a,'b>:A<'a>{} struct S<'a,'b>(&'a u8,&'b u8);"
        "impl<'a,'b>A<'b> for S<'a,'b>{} impl<'x,'y>B<'x,'y> for S<'x,'y>{}",
    ),
    "default_method": (
        "trait T<'a>{fn use_it(&'a self);fn call(&'a self){self.use_it();}}",
        "trait T<'a>{fn use_it(&'a self);fn call(&self){self.use_it();}}",
    ),
}


def run(driver, work):
    for name, pair in CASES.items():
        for expected, source in enumerate(pair):
            path = work / f"{name}.rs"
            path.write_text(source + " fn main(){}")
            for command in (["rustc", "--edition=2021", "--emit=metadata", "-Awarnings", path],
                            [driver, "check", path]):
                result = subprocess.run(command, cwd=work, capture_output=True, timeout=30)
                if result.returncode != expected or b"blood trap:" in result.stderr:
                    raise AssertionError((name, expected, command[0], result.returncode, result.stderr))
    print(f"regions: {len(CASES)} paired acceptances and rejections match rustc")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tetanus-regions-") as tmp:
        run(args.driver.resolve(), Path(tmp))
