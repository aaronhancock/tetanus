"""Check named borrows, loan duration and shared slice returns against rustc."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

BORROWED_SLICE_CALLBACK = """
enum Borrow<'a, 'b, T: ?Sized> { Input(&'a T), Other(&'b T) }
struct Reader<'a> { bytes: &'a [u8], end: usize }
impl<'a> Reader<'a> {
    fn narrow(&mut self) { self.bytes = &self.bytes[..self.end]; }
    fn project<'b, F>(&'b mut self, alt: &'b [u8], f: F) -> Result<Borrow<'a, 'b, str>, u8>
    where F: for<'c> FnOnce(&'c [u8]) -> Result<&'c str, u8> {
        if alt.is_empty() { return Err(1); }
        let slice = &self.bytes[1..];
        self.end += 1;
        return f(slice).map(Borrow::Input);
    }
}
struct Outer<'a> { child: Reader<'a> }
impl<'a> Outer<'a> {
    fn read<'b>(&'b mut self, alt: &'b [u8]) -> Result<Borrow<'a, 'b, str>, u8> {
        self.child.narrow();
        self.child.project(alt, |bytes| { Ok(unsafe { str::from_utf8_unchecked(bytes) }) })
    }
}
fn main() {
    let data = [65u8, 66, 67, 68];
    let alt = [88u8];
    let mut reader = Outer { child: Reader { bytes: &data, end: 3 } };
    match reader.read(&alt[..]).unwrap() {
        Borrow::Input(x) => println!("{}", x),
        Borrow::Other(x) => println!("{}", x),
    }
}
"""

FIRST = "fn first<'a,'b>(x:&'a str,y:&'b str)->&'a str{x}"
LONG = "fn choose<'a>(x:&'a str,y:&'a str,b:bool)->&'a str{if b{x}else{y}}"
DATA = 'let mut x=String::from("x"); let mut y=String::from("yy");'
VIEW = "fn view<T>(v:&[T])->&[T]{v} "
CONSTRUCTORS = "struct Pair<'a,'b>(&'a u8,&'b u8); enum Pick<'a,'b>{First(&'a u8),Last(&'b u8)} "
PINNED = """
mod shim { pub use std::pin::Pin as Held; }
mod data {
    use super::shim::Held;
    pub struct Input { pub bytes: [u8; 2] }
    impl Input {
        pub fn read(self: Held<&mut Self>, other: &[u8]) -> &[u8] {
            assert_eq!(other.len(), 1);
            &self.get_mut().bytes
        }
        pub fn explicitly<'a>(self: Held<&'a Self>, other: &[u8]) -> &'a [u8] {
            assert_eq!(other.len(), 1);
            &self.get_ref().bytes
        }
    }
}
fn main() {
    let mut input = data::Input { bytes: [4, 2] };
    let other = [0u8];
    let borrowed = data::Input::read(shim::Held::new(&mut input), &other);
    println!("{}{}", borrowed[0], borrowed[1]);
    let shared = shim::Held::new(&input).explicitly(&other);
    println!("{}{}", shared[0], shared[1]);
}
"""
LOCAL_PINNED = """
fn main() {
    struct PinnedValue {
        bytes: [u8; 2],
    }
    trait Read {
        fn read(self: Held<&mut Self>) -> &[u8];
    }
    impl Read for PinnedValue {
        fn read(self: Held<&mut Self>) -> &[u8] {
            &self.get_mut().bytes
        }
    }
    use core::pin::Pin as Held;

    let mut value = PinnedValue { bytes: [4, 2] };
    let bytes = Read::read(Held::new(&mut value));
    println!("{}{}", bytes[0], bytes[1]);
}
"""
ENUM_MAP_LOAN = """
use std::collections::BTreeMap;
struct Table<K, V> { inner: BTreeMap<K, V> }
impl Table<String, i32> {
    fn get_mut<Q>(&mut self, key: &Q) -> Option<&mut i32>
    where String: std::borrow::Borrow<Q>, Q: ?Sized + Ord {
        self.inner.get_mut(key)
    }
}
enum Data { Empty, Object(Table<String, i32>) }
fn element<'a>(key: &str, data: &'a mut Data) -> Option<&'a mut i32> {
    match data {
        Data::Object(table) => table.get_mut(key),
        _ => None,
    }
}
fn main() {
    let mut inner = BTreeMap::new();
    inner.insert(String::from("b"), 10);
    inner.insert(String::from("a"), 20);
    let mut data = Data::Object(Table { inner });
    let second = element("b", &mut data).unwrap();
    *second = 42;
    *second = 43;
    assert!(element("c", &mut data).is_none());
    match &data {
        Data::Object(table) => println!("{} {}", table.inner["a"], table.inner["b"]),
        _ => panic!("wrong variant"),
    }
    data = Data::Empty;
    assert!(element("a", &mut data).is_none());
}
"""

ENUM_VECTOR_LOAN = """
enum Data { Empty, Numbers(Vec<i32>) }

fn element<'a>(i: usize, data: &'a mut Data) -> Option<&'a mut i32> {
    match data {
        Data::Numbers(numbers) => numbers.get_mut(i),
        _ => None,
    }
}

fn index() -> usize {
    println!("index");
    1
}

fn main() {
    let mut data = Data::Numbers(vec![10, 20]);
    let second = element(index(), &mut data).unwrap();
    *second = { println!("write"); 42 };
    *second = 43;
    assert!(element(2, &mut data).is_none());
    match &data {
        Data::Numbers(values) => println!("{} {}", values[0], values[1]),
        _ => panic!("wrong variant"),
    }
    data = Data::Empty;
    assert!(element(0, &mut data).is_none());
}
"""
STORED_ENUM_VIEW = """
use std::fmt::{self, Display, Formatter};
enum Data { Empty, Numbers(Vec<i32>) }
struct Label<'a>(&'a Data);
impl Display for Label<'_> {
    fn fmt(&self, out: &mut Formatter<'_>) -> fmt::Result {
        match *self.0 {
            Data::Empty => out.write_str("empty"),
            Data::Numbers(_) => out.write_str("numbers"),
        }
    }
}
fn label(data: &mut Data) -> Label<'_> { Label(data) }
fn show(data: &mut Data) {
    println!("{}", label(data));
    *data = Data::Empty;
    println!("{}", label(data));
}
fn main() {
    let mut data = Data::Numbers(vec![4]);
    show(&mut data);
}
"""
CASES = {
    "borrowed_callback_through_a_nested_record": BORROWED_SLICE_CALLBACK,
    "promoted_borrows_can_leave_loops_and_blocks": """
        fn main() {
            let x = loop { break &4i32; };
            let y = 'value: { break 'value &6i32; };
            println!("{} {}", *x, *y);
        }
    """,
    "option_filter_preserves_ownership_and_predicate_order": """
        fn long(value: &String) -> bool { value.len() == 3 }
        fn main() {
            let mut calls = 0;
            let omitted: Option<String> = None;
            let missing = omitted.filter(|_| { calls += 1; true });
            let accepted = Some(String::from("abc")).filter(|value| { calls += 1; long(value) });
            let declined = Some(String::from("abc")).filter(|value| value.is_empty());
            let by_function = Some(String::from("xyz")).filter(long);
            let finite = Some(4.0f32).filter(|value| value.is_finite());
            let infinite = Some(f64::MAX as f32).filter(|value| value.is_finite());
            let copy = Some(1);
            let filtered = copy.filter(|x| *x == 1);
            println!("{:?} {:?} {:?} {:?} {}", missing, accepted, declined, by_function, calls);
            println!("{:?} {} {:?} {:?}", finite, infinite.is_none(), copy, filtered);
        }
    """,
    "shared_reborrow_through_nested_mutable_enum": """
        enum Item { Num(i64), Empty }
        fn equals(value: &Item, n: i64) -> bool {
            match value { Item::Num(x) => *x == n, _ => false }
        }
        impl<'a> PartialEq<i64> for &'a mut Item {
            fn eq(&self, other: &i64) -> bool {
                equals(*self, *other)
            }
        }
        fn main() {
            let mut value = Item::Num(42);
            let x = &mut value;
            println!("{}", x.eq(&42));
        }
    """,
    "infer_boolean_and_char_cast_targets": """
        fn check_bool(value: bool) -> bool { value }
        fn get_char(value: char) -> char { value }

        fn main() {
            let flag = true;
            let inferred: bool = flag as _;
            println!("{} {} {}", inferred, check_bool(*&flag as _), get_char(65u8 as _));
        }
    """,
    "trait_receiver_borrows_string_range": """
        trait Index {
            fn test(&self) -> usize;
        }
        impl Index for str {
            fn test(&self) -> usize { self.len() }
        }
        impl Index for String {
            fn test(&self) -> usize { self[..].test() }
        }
        impl<T: ?Sized + Index> Index for &T {
            fn test(&self) -> usize { (**self).test() }
        }
        fn main() {
            let text = String::from("rust");
            println!("{}", text.test());
        }
    """,
    "ordered_map_get_mut_preserves_entry_identity": """
        use std::collections::BTreeMap;
        fn main() {
            let mut data = BTreeMap::new();
            data.insert(7, 12);
            let optional = data.get_mut(&7);
            assert!(optional.is_some());
            let value = optional.unwrap();
            *value = 41;
            *value += 1;
            println!("{}", data[&7]);
            assert!(data.get_mut(&8).is_none());
        }
    """,
    "returned_enum_view_in_format_wrapper": STORED_ENUM_VIEW,
    "shared_and_mutable_arguments_borrow_different_enum_fields": """
        enum Data { Empty, Numbers(Vec<i32>) }
        struct Pair { left: Data, right: Data }
        fn copy_number(first: &Data, second: &mut Data) {
            if let Data::Numbers(values) = first {
                *second = Data::Numbers(vec![values[0]]);
            }
        }
        fn main() {
            let mut pair = Pair { left: Data::Numbers(vec![42]), right: Data::Empty };
            copy_number(&pair.left, &mut pair.right);
            if let Data::Numbers(values) = &pair.right { println!("{}", values[0]); }
        }
    """,
    "mutable_enum_field_argument_allows_writing_other_field": """
        enum Data { Empty, Numbers(Vec<i32>) }
        struct Pair { left: Data, right: Data }
        fn inspect(_first: &mut Data, n: i32) { println!("{}", n); }
        fn main() {
            let mut pair = Pair { left: Data::Empty, right: Data::Empty };
            inspect(&mut pair.left, { pair.right = Data::Numbers(vec![42]); 7 });
            if let Data::Numbers(values) = &pair.right { println!("{}", values[0]); }
        }
    """,
    "shared_enum_reborrow_with_disjoint_mutable_argument": """
        enum Data { Empty, Numbers(Vec<i32>) }
        fn inspect(first: &Data, second: &Data, third: &mut Data) {
            if let Data::Numbers(items) = first {
                if let Data::Numbers(another) = second {
                    *third = Data::Numbers(vec![items[0] + another[0]]);
                }
            }
        }
        fn update(data: &mut Data, output: &mut Data) { inspect(data, data, output); }
        fn main() {
            let mut data = Data::Numbers(vec![21]);
            let mut output = Data::Empty;
            update(&mut data, &mut output);
            if let Data::Numbers(numbers) = output { println!("{}", numbers[0]); }
        }
    """,
    "mutable_enum_receiver_reads_other_argument_first": """
        enum Data { Empty, Numbers(Vec<i32>) }
        impl Data {
            fn count(&self) -> usize {
                match self { Self::Numbers(values) => values.len(), _ => 0 }
            }
            fn append(&mut self, length: usize) {
                match self {
                    Self::Numbers(values) => println!("{} {}", values[0], length),
                    _ => (),
                }
            }
        }
        fn main() {
            let mut data = Data::Numbers(vec![5]);
            data.append(data.count());
        }
    """,
    "ordered_map_value_borrow_through_enum": ENUM_MAP_LOAN,
    "vector_element_borrow_through_enum": ENUM_VECTOR_LOAN,
    "local_pinned_receiver": LOCAL_PINNED,
    "borrowed_enum_deref_with_distinct_lifetimes": """
        use std::ops::Deref;

        enum View<'a, 'b, T: ?Sized + 'static> { Left(&'a T), Right(&'b T) }
        impl<'a, 'b, T: ?Sized + 'static> Deref for View<'a, 'b, T> {
            type Target = T;
            fn deref(&self) -> &Self::Target {
                match *self { View::Left(value) => value, View::Right(value) => value }
            }
        }
        fn main() {
            let data = [1u8, 2, 3];
            let left = View::Left(&data[..1]);
            let right = View::Right(&data[..]);
            println!("{} {}", left.len(), right.len());
        }
    """,
    "cow_string_lifetimes": """
        use std::borrow::Cow;

        struct Row<'a> { name: Cow<'a, str> }
        fn row<'a>(text: &'a str, owned: bool) -> Row<'a> {
            let name: Cow<'a, str> = if owned {
                Cow::Owned(text.to_owned())
            } else {
                Cow::Borrowed(text)
            };
            Row { name }
        }
        fn unpack<'a>(row: Row<'a>) -> Cow<'a, str> { row.name }
        fn main() {
            let text = String::from("borrowed");
            println!("{} {}", unpack(row(&text, false)).into_owned(),
                unpack(row("owned", true)).into_owned());
        }
    """,
    "pinned_receiver": PINNED,
    "constructor_arguments": CONSTRUCTORS + """
        fn main() {
            let n=4u8;
            let pair=Pair::<'_,'static>(&n,&3);
            let _=Pick::<'static,'_>::Last(&n);
            let _=Pick::First::<'static,'static>(&3);
            println!("{} {}", *pair.0, *pair.1);
        }
    """,
    "collection_return": """
        fn repeat(x: &i32) -> Vec<&i32> { vec![x; 2] }
        fn pair<'a>(x: &'a i32, y: &'a i32) -> [&'a i32; 2] { [x, y] }
        fn main() {
            let mut x = 4;
            let other = 5;
            let mut v = repeat(&x);
            let [a, b] = pair(&x, &other);
            v.push(b);
            println!("{} {} {}", *a, *v.first().copied().unwrap(), *v.pop().unwrap());
            x += 1;
            println!("{}", x);
        }
    """,
    "boxed_slice_to_vector": """
        fn main() {
            let data: Box<[i32]> = Box::new([2, 3, 5]);
            let v = <[i32]>::into_vec(data);
            println!("{} {}", v.len(), v[1]);
            let n = 7;
            let borrowed = <[_]>::into_vec(Box::new([&n]));
            println!("{}", *borrowed[0]);
        }
    """,
    "borrowed_option_temporary": """
        fn main() {
            let item = Some(&String::from("text"));
            println!("{} {}", item.unwrap(), item.unwrap());
        }
    """,
    "borrowed_option_binding": """
        fn main() {
            let owner = String::from("text");
            let item = Some(&owner);
            if let Some(value) = item { println!("{}", *value); }
            println!("{}", owner);
        }
    """,
    "static_slice_widths": """
        fn early(t: bool) -> &'static [i32] {
            if t { return &[5]; }
            &[7, 9]
        }
        fn choose(t: bool) -> &'static [i32] {
            if t { &[2] } else { &[3, 4] }
        }
        fn narrow() -> u8 { 300 as _ }
        fn main() {
            println!("{} {} {} {} {}", early(true)[0], early(false)[1],
                     choose(true)[0], choose(false)[1], narrow());
        }
    """,
    "shared_slice_return": """
        fn view(s: &mut [i32]) -> &[i32] { s }
        fn main() {
            let mut a = [1, 2];
            let b = view(&mut a);
            println!("{}", b[0]);
            a[0] = 8;
            println!("{}", a[0]);
        }
    """,
    "mapped_reborrow": """
        fn keep<'a>(x: Option<&'a i32>) -> Option<&'a i32> {
            x.map(|&ref n: &'a i32| -> &'a i32 { n })
        }
        fn main() {
            let mut a = 11;
            let v = keep(Some(&a));
            println!("{}", *v.unwrap());
            a = 12;
            println!("{}", Some(&a).map(|&n| n + 2).unwrap());
            println!("{}", keep(None).is_none());
        }
    """,
    "closure_reborrow": """
        fn main() {
            let x = 5;
            let borrow = |&ref a| a;
            let copy = |&a: &i32| a;
            println!("{} {}", *borrow(&x), copy(&x));
        }
    """,
    "nested_reborrow": """
        fn read<'a, 'b>(x: &'a &'b mut isize) -> &'a isize {
            let y = &*x;
            &**y
        }
        fn main() {
            let mut n = 42isize;
            let m = &mut n;
            let y = read(&m);
            println!("{}", *y);
        }
    """,
    "slice_inference": """
        fn read(_:u8, a:&[u16])->u16 { a[0] }
        fn main() {
            let a=&[65535,2];
            let b=vec![65535,3];
            println!("{} {}",read(1,a),read(2,&b));
        }
    """,
    "slice_last_use": VIEW + """
        fn main() {
            let mut v=vec![1,2];
            let x=view(&v);
            let y=view(x);
            println!("{}", y[0]);
            v.push(3);
            println!("{}", v[2]);
        }
    """,
    "slice_temporary": VIEW + """
        fn main() {
            let x:&[i32]=&vec![2,3];
            println!("{} {}",x[0],view(&vec![4,5])[1]);
        }
    """,
    "slice_return": """
        fn as_slice(v:&Vec<i32>)->&[i32] { v }
        fn main() {
            let v=vec![1,2];
            let s=as_slice(&v);
            println!("{}",s[1]);
        }
    """,
    "borrowed_tuple_temporary": """
        struct Pair(i32, String);
        fn make() -> Pair { println!("make"); Pair(3, String::from("four")) }
        fn main() {
            let &Pair(ref a, ref b) = &make();
            println!("{} {}", *a, b);
            let f = |ref x: String| x.len();
            println!("{}", f(String::from("hello")));
        }
    """,
    "borrowed_and_copied_fields": """
        struct Label { s: String, n: i32 }
        fn main() {
            let l = Label { s: String::from("foo"), n: 3 };
            match l { Label { ref s, mut n } => { n += 2; println!("{} {}", s, n); } }
            println!("{} {}", l.s, l.n);
            let numbers = [1, 2, 3];
            let &ref view = &numbers as &[_];
            println!("{}", view[1]);
            let f: Box<dyn Fn(i32) -> i32> = Box::new(|ref n| *n + 2);
            println!("{}", f(5));
        }
    """,
    "borrowed_literal_context": """
        struct Pair<'a> { left: &'a u64 }
        fn sum(p: &Pair, right: &u64) -> u64 { *p.left + *right }
        fn main() {
            let left = 4000000000;
            let right = 5000000000;
            let p = Pair { left: &left };
            println!("{}", sum(&p, &right));
        }
    """,
    "match_string_view": """
        struct Label { name: String }
        fn rename(label: &Label) -> &str {
            match &*label.name { "fn" => "fn_", other => other }
        }
        fn main() {
            let mut label = Label { name: String::from("cat") };
            println!("{}", rename(&label));
            label.name = String::from("fn");
            println!("{}", rename(&label));
        }
    """,
    "reference_wildcards": """
        fn main() {
            let s = "hello";
            let n = match &s { &&_ if false => 1, &"cat" => 2, &&_ => 3 };
            let m = match s { &_ => 4, "hello" => 5 };
            println!("{} {}", n, m);
        }
    """,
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
    "borrowed_records": """
        struct Node { n:i32 }
        struct View<'a> { data:&'a Node, title:&'a String }
        impl<'a> View<'a> { fn read(&self) -> &'a Node { self.data } }
        fn main(){
            let text=String::from("node");
            let mut n=Node{n:3};
            let view=View{data:&n,title:&text};
            let alias=view.read();
            println!("{} {} {}",alias.n,view.title,n.n);
            n.n+=1;
            println!("{} {}",text,n.n);
        }
    """,
    "borrowed_slice_fields": """
        struct Window<'a> { items:&'a [u32], extra:&'a Vec<i32> }
        fn main(){
            let mut values=[4u32,5,8];
            let v=vec![1,2];
            let w=Window{items:&values,extra:&v};
            println!("{} {} {}",w.items.len(),w.items[1],w.extra[0]);
            values[1]=7;
            println!("{}",values[1]);
        }
    """,
    "box_field": """
        struct Foo{a:i32}
        struct B<'a>{f:&'a Foo}
        fn main(){let o=Box::new(Foo{a:3}); let b=B{f:&*o}; println!("{}",b.f.a);}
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
    "match_string_escape": """
        fn bad(x: String) -> &'static str { match &*x { "fn" => "fn_", other => other } }
    """,
    "shadowed_arm_type": 'fn bad(s: &str) -> i32 { match s { &_ => 1, "cat" => false } }',
    "wrong_ref_depth": 'fn bad(s: &str) { match s { &&_ => () } }',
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
    "borrowed_callback_cannot_extend_the_field_lifetime": BORROWED_SLICE_CALLBACK.replace(
        "fn read<'b>(&'b mut self, alt: &'b [u8]) -> Result<Borrow<'a, 'b, str>, u8>",
        "fn read<'b>(&'b mut self, alt: &'b [u8]) -> Result<Borrow<'static, 'b, str>, u8>",
    ),
    "break_does_not_extend_a_temporary": """
        fn temporary() -> i32 { 4 }
        fn main() {
            let x = loop { break &temporary(); };
            println!("{}", *x);
        }
    """,
    "labeled_break_does_not_extend_a_temporary": """
        fn temporary() -> i32 { 6 }
        fn main() {
            let x = 'value: { break 'value &temporary(); };
            println!("{}", *x);
        }
    """,
    "option_filter_preserves_payload_borrow": """
        fn main() {
            let mut data = String::from("abc");
            let filtered = Some(data.as_str()).filter(|value| !value.is_empty());
            data.clear();
            println!("{:?}", filtered);
        }
    """,
    "option_filter_consumes_owned_input": """
        fn main() {
            let data = Some(String::from("abc"));
            let _ = data.filter(|value| !value.is_empty());
            println!("{:?}", data);
        }
    """,
    "option_filter_requires_boolean_predicate": """
        fn main() {
            let _: Option<String> = Some(String::from("a")).filter(|value| value.len());
        }
    """,
    "nested_mutable_enum_view_cannot_outlive_outer_loan": """
        enum Data { Empty, Number(i32) }
        fn share<'a>(item: &'a Data) -> &'a Data { item }
        fn invalid<'a, 'b>(item: &'a &'b mut Data) -> &'b Data {
            share(*item)
        }
        fn main() {}
    """,
    "cannot_write_through_shared_reference_to_mutable_enum": """
        enum Data { Empty, Number(i32) }
        fn write(item: &mut Data) { *item = Data::Empty; }
        fn invalid(item: &&mut Data) { write(*item); }
        fn main() {}
    """,
    "inferred_cast_does_not_convert_integer_to_boolean": """
        fn check_bool(value: bool) -> bool { value }
        fn main() { println!("{}", check_bool(1u8 as _)); }
    """,
    "ordered_map_get_mut_reserves_owner_during_assignment": """
        use std::collections::BTreeMap;
        fn main() {
            let mut data = BTreeMap::new();
            data.insert(7, 12);
            let value = data.get_mut(&7).unwrap();
            *value = { data.insert(6, 4); 42 };
        }
    """,
    "optional_ordered_map_entry_keeps_owner_borrowed": """
        use std::collections::BTreeMap;
        fn main() {
            let mut data = BTreeMap::new();
            data.insert(7, 12);
            let optional = data.get_mut(&7);
            data.insert(6, 4);
            let value = optional.unwrap();
            *value = 42;
        }
    """,
    "stored_enum_view_blocks_owner_mutation": STORED_ENUM_VIEW.replace(
        'println!("{}", label(data));\n    *data = Data::Empty;',
        'let held = label(data);\n    *data = Data::Empty;\n    println!("{}", held);',
    ),
    "stored_enum_view_cannot_escape_local": """
        enum Data { Empty, Numbers(Vec<i32>) }
        struct Label<'a>(&'a Data);
        fn invalid<'a>() -> Label<'a> {
            let data = Data::Numbers(vec![7]);
            Label(&data)
        }
        fn main() {}
    """,
    "mutable_enum_field_argument_blocks_writing_same_field": """
        enum Data { Empty, Numbers(Vec<i32>) }
        struct Pair { left: Data, right: Data }
        fn inspect(_first: &mut Data, n: i32) { println!("{}", n); }
        fn main() {
            let mut pair = Pair { left: Data::Empty, right: Data::Empty };
            inspect(&mut pair.left, { pair.left = Data::Numbers(vec![42]); 7 });
            if let Data::Numbers(values) = &pair.right { println!("{}", values[0]); }
        }
    """,
    "shared_enum_argument_blocks_mutable_argument": """
        enum Data { Empty, Numbers(Vec<i32>) }
        fn inspect(_first: &Data, _second: &mut Data) {}
        fn invalid(data: &mut Data) { inspect(data, data); }
        fn main() {}
    """,
    "mutable_enum_argument_blocks_shared_argument": """
        enum Data { Empty, Numbers(Vec<i32>) }
        fn inspect(_first: &mut Data, _second: &Data) {}
        fn invalid(data: &mut Data) { inspect(data, data); }
        fn main() {}
    """,
    "shared_enum_argument_conflicts_with_mutable_receiver": """
        enum Data { Empty, Numbers(Vec<i32>) }
        impl Data {
            fn inspect(&mut self, _other: &Self) {}
        }
        fn invalid(data: &mut Data) { data.inspect(data); }
        fn main() {}
    """,
    "returned_enum_shared_reborrow_blocks_mutation": """
        enum Data { Empty, Numbers(Vec<i32>) }
        fn share<'a>(data: &'a Data) -> &'a Data { data }
        fn invalid(data: &mut Data) {
            let saved = share(data);
            *data = Data::Empty;
            if let Data::Numbers(values) = saved { println!("{}", values[0]); }
        }
        fn main() {}
    """,
    "cannot_borrow_enum_map_twice": ENUM_MAP_LOAN.replace(
        "*second = 42;", 'let other = element("a", &mut data).unwrap(); *other = 42;'
    ),
    "cannot_replace_enum_map_during_projected_assignment": ENUM_MAP_LOAN.replace(
        "*second = 42;\n    *second = 43;", "*second = { data = Data::Empty; 43 };"
    ),
    "enum_map_value_cannot_outlive_owner": ENUM_MAP_LOAN.replace(
        "fn element<'a>(key: &str, data: &'a mut Data)",
        "fn element<'a, 'b>(key: &str, data: &'b mut Data)",
    ),
    "enum_map_value_cannot_borrow_key_lifetime": ENUM_MAP_LOAN.replace(
        "fn get_mut<Q>(&mut self, key: &Q) -> Option<&mut i32>",
        "fn get_mut<'b, Q>(&mut self, key: &'b Q) -> Option<&'b mut i32>",
    ),
    "cannot_replace_enum_owner_during_projected_assignment": ENUM_VECTOR_LOAN.replace(
        '*second = { println!("write"); 42 };', '*second = { data = Data::Empty; 42 };'
    ).replace("    *second = 43;\n", ""),
    "cannot_outlive_enum_owner_for_projected_element": ENUM_VECTOR_LOAN.replace(
        "fn element<'a>(i: usize, data: &'a mut Data)",
        "fn element<'a, 'b>(i: usize, data: &'b mut Data)",
    ),
    "pinned_receiver_import_from_sibling_block": LOCAL_PINNED.replace(
        "    use core::pin::Pin as Held;", "    { use core::pin::Pin as Held; }"),
    "borrowed_enum_generic_identity_cannot_change_variant_lifetime": """
        enum View<'a, 'b, T: ?Sized + 'static> { Left(&'a T), Right(&'b T) }
        fn identity<T>(value: T) -> T { value }
        fn invalid<'a, 'b>(left: &'a str, _right: &'b str) -> View<'a, 'b, str> {
            identity(View::Right(left))
        }
        fn main() {}
    """,
    "cow_string_cannot_outlive_record_input": """
        use std::borrow::Cow;
        struct Row<'a> { name: Cow<'a, str> }
        fn invalid(text: &str) -> Row<'static> {
            Row { name: Cow::Borrowed(text) }
        }
        fn main() {}
    """,
    "short_struct_arguments": CONSTRUCTORS + "fn main(){Pair::<'static>(&0,&0);}",
    "short_variant_arguments": CONSTRUCTORS + "fn main(){Pick::First::<'static>(&0);}",
    "long_variant_arguments": CONSTRUCTORS + "fn main(){Pick::<'_,'_,'_>::Last(&0);}",
    "struct_argument_escape": CONSTRUCTORS + "fn main(){let n=1;Pair::<'static,'_>(&n,&0);}",
    "variant_argument_escape": CONSTRUCTORS + "fn main(){let n=1;Pick::Last::<'_,'static>(&n);}",
    "collection_local_escape": "fn bad()->Vec<&'static i32>{let x=1;vec![&x]}fn main(){}",
    "array_local_escape": "fn bad()->[&'static i32;1]{let x=1;[&x]}fn main(){}",
    "collection_static_element": "fn main(){let x=1;let v:Vec<&'static i32>=vec![&x];}",
    "collection_temporary": """
        fn one() -> i32 { 1 }
        fn main() { let v=vec![&one();2]; println!("{}",*v[1]); }
    """,
    "push_later_owner": """
        fn main() {
            let mut v = Vec::new();
            let mut x = 1;
            v.push(&x);
            x = 2;
            println!("{}", *v[0]);
        }
    """,
    "push_inner_scope": """
        fn main() {
            let mut v = Vec::new();
            { let x = 1; v.push(&x); }
            println!("{}", *v[0]);
        }
    """,
    "pop_keeps_loan": """
        fn main() {
            let mut x = 1;
            let mut v = vec![&x];
            let r = v.pop().unwrap();
            x = 2;
            println!("{}", *r);
        }
    """,
    "borrowed_option_mutation": """
        fn main() {
            let mut owner = String::from("text");
            let item = Some(&owner);
            owner.push_str("!");
            println!("{}", item.unwrap());
        }
    """,
    "unit_pattern_wrong_type": "struct A; struct B; fn main(){match Some(&A){Some(&B)=>(),_=>()}}",
    "static_element_local_array": "fn bad(s:&'static str)->&'static [&'static str]{&[s]} fn main(){}",
    "static_slice_runtime_value": "fn bad(v:u8)->&'static [u8]{&[v]} fn main(){}",
    "inferred_box_escape": "fn bad(x:&u8)->Box<dyn Send>{Box::new(x) as _} fn main(){}",
    "shared_slice_live": """
        fn view(s: &mut [i32]) -> &[i32] { s }
        fn main() {
            let mut a = [1, 2];
            let b = view(&mut a);
            a[0] = 8;
            println!("{}", b[0]);
        }
    """,
    "mapped_mutation": """
        fn main() {
            let mut a = 7;
            let b = Some(&a);
            let view = b.map(|&ref n| n);
            a = 9;
            println!("{}", *view.unwrap());
        }
    """,
    "mapped_local_return": """
        fn bad() -> Option<&'static i32> {
            let a = 1;
            Some(&a).map(|&ref x| x)
        }
        fn main() {}
    """,
    "map_static_input": """
        fn main() {
            let a = 7;
            let _ = Some(&a).map(|&ref n: &'static i32| *n);
        }
    """,
    "mapped_bound_escape": """
        fn apply<F: FnOnce(&i32)>(f: F) { let n = 1; f(&n); }
        fn main() {
            let mut saved: Option<&i32> = None;
            apply(|p| saved = Some(p));
        }
    """,
    "closure_typed_lifetime": "fn main() { let f = |&ref x: &i32| x; let v = 1; let _ = f(&v); }",
    "closure_pattern_type": "fn main() { let f = |&ref x| *x; let _ = f(7); }",
    "closure_loan": """
        fn main() {
            let mut x = 5;
            let f = |&ref a| a;
            let y = f(&x);
            x = 6;
            println!("{}", *y);
        }
    """,
    "slice_method_temporary": 'fn main(){let x=vec![1,2].as_slice();println!("{}",x[0]);}',
    "slice_method_owner": 'fn main(){let mut v=vec![1,2];let x=v.as_slice();v.push(3);println!("{}",x[0]);}',
    "slice_parenthesized_temporary": VIEW + 'fn main(){let x=view((&vec![1,2]));println!("{}",x[0]);}',
    "slice_temporary_escape": VIEW + 'fn main(){let x=view(&vec![1,2]);println!("{}",x[0]);}',
    "slice_through_call": VIEW + 'fn main(){let mut v=vec![1];let a=view(&v);v.push(2);println!("{}",a[0]);}',
    "slice_drop": VIEW + 'fn main(){let v=vec![1];let a=view(&v);drop(v);println!("{}",a[0]);}',
    "slice_local_escape": VIEW + "fn f<'a>()->&'a [i32]{let v=vec![1];view(&v)} fn main(){}",
    "slice_type_conflict": "fn read(_: &[u16]){} fn main(){let v=vec![1u32];read(&v);}",
    "box_mutation": """
        fn keep(x:&usize)->&usize { x }
        fn main(){let mut p:Box<_> = Box::new(3);let x=keep(&*p);*p=4;println!("{}",x);}
    """,
    "mapper_borrow_escape": """
        fn main(){
            let f = |ref x: String| x.as_str();
            let t = Some(String::from("a")).map(f);
            println!("{}", t.unwrap());
        }
    """,
    "closure_borrow_escape": """
        fn main(){let f=|ref x:String| x.as_str();let z=f(String::from("abc"));println!("{}",z);}
    """,
    "closure_ref_consumes_argument": """
        fn main(){let s=String::new();let f=|ref x:String|x.len();f(s);println!("{}",s);}
    """,
    "tuple_temporary_escape": """
        struct P(i32);
        fn make() -> P { P(1) }
        fn bad() -> &'static i32 { let &P(ref a) = &make(); a }
        fn main(){}
    """,
    "tuple_field_mutation": """
        struct P(i32);
        fn main(){let mut p=P(1);let &P(ref a)=&p;p.0=2;println!("{}",*a);}
    """,
    "reborrow_slice_mutation": """
        fn main(){let mut xs=[1,2];let &ref r=&xs as &[_];xs[0]=2;println!("{}",r[0]);}
    """,
    "reborrow_owned_value": "fn main(){let &ref x=42;}",
    "cast_slice_item_mismatch": "fn main(){let _=&[1i32] as &[u32];}",
    "borrowed_suffix": "fn f(x: &u32) {} fn main(){ let a = 1i32; f(&a); }",
    "match_string_alias": """
        fn main() {
            let mut x = String::from("cat");
            let alias = match &*x { "fn" => "fn_", other => other };
            x.clear();
            println!("{}", alias);
        }
    """,
    "borrowing_first": FIRST + "fn main(){" + DATA + 'let v=first(&x,&y); x.clear(); println!("{v}");}',
    "both_sides": LONG + "fn main(){" + DATA + 'let v=choose(&x,&y,true); y.clear(); println!("{v}");}',
    "alias": LONG + "fn main(){" + DATA + 'let v=choose(&x,&y,false); let z=v; x.clear(); println!("{z}");}',
    "via_trim": "fn main(){" + DATA + 'let v=y.trim();y.clear();println!("{v}");}',
    "scalar_alias": "fn main(){let mut n=1; let v=&n; n+=1; println!(\"{v}\");}",
    "static_arg": "fn f(x:&'static str){} fn main(){" + DATA + "f(&x);}",
    "static_local": "fn main(){" + DATA + "let v:&'static str=&x;}",
    "static_member": "struct S{v:&'static str} fn main(){" + DATA + "let s=S{v:&x};}",
    "mutate_owner": """
        struct Row<'a>{v:&'a Vec<i32>}
        fn main(){let mut x=vec![1];let r=Row{v:&x};x.push(2);println!("{}",r.v[0]);}
    """,
    "return_through_receiver": """
        struct Node{n:i32} struct View<'a>{v:&'a Node}
        impl<'a> View<'a>{fn get(&self)->&'a Node{self.v}}
        fn main(){let mut n=Node{n:1};let view=View{v:&n};let p=view.get();n.n=3;println!("{}",p.n);}
    """,
    "drop_owner": """
        struct Row<'a>{v:&'a Vec<i32>}
        fn main(){let x=vec![1];let r=Row{v:&x};drop(x);println!("{}",r.v[0]);}
    """,
    "alias_record": "struct S<'a>{v:&'a str} fn main(){" + DATA + 'let s=S{v:&x};x.clear();println!("{}",s.v);}',
})


def run(driver, work):
    pinned_invalid = {
        "pinned_receiver_elision": PINNED.replace("&self.get_mut().bytes", "other"),
        "pinned_receiver_explicit": PINNED.replace("&self.get_ref().bytes", "other"),
        "pinned_arguments_overlap": PINNED.replace("new(&mut input), &other", "new(&mut input), &input.bytes"),
        "pinned_output_stays_exclusive": PINNED.replace('println!("{}{}", borrowed[0], borrowed[1]);',
            'println!("{}", input.bytes[0]); println!("{}", borrowed[0]);'),
        "pinned_projection_needs_unsafe": PINNED.replace("self.get_mut()", "self.get_unchecked_mut()"),
        "pinned_projection_consumes_receiver": PINNED.replace("&self.get_mut().bytes",
            "let _ = self.get_mut(); &self.get_mut().bytes"),
    }
    invalid = {**INVALID, **pinned_invalid}
    for name, source in {**CASES, **invalid}.items():
        path = work / f"{name}.rs"
        path.write_text(source)
        outputs = []
        for tool in ("rust", "translated"):
            binary = work / tool
            check = name in invalid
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
    print(f"lifetimes: {len(CASES)} runtime matches and {len(invalid)} matching rejections")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="tetanus-lifetimes-") as tmp:
        run(args.driver.resolve(), Path(tmp))
