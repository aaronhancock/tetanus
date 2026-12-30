use std::ops::Add;
use std::marker::PhantomData;

trait Scale {
    fn scale(&self, n: i32) -> i32;
    fn double(&self) -> i32 { self.scale(2) }
}
trait Label: Scale {
    fn label(&self) -> &'static str;
}
trait Factor {
    type Value;
    fn scale(&self) -> Self::Value;
}
struct Triple;
struct Half;
impl Scale for Triple { fn scale(&self, n: i32) -> i32 { 3 * n } }
impl Label for Triple { fn label(&self) -> &'static str { "triple" } }
impl Scale for Half { fn scale(&self, n: i32) -> i32 { n / 2 } }
impl Label for Half { fn label(&self) -> &'static str { "half" } }
impl Factor for Triple {
    type Value = i32;
    fn scale(&self) -> Self::Value { 3 }
}
fn select(x: bool) -> Box<dyn Label> {
    if x { Box::new(Triple) } else { Box::new(Half) }
}
fn print(x: &dyn Label) { println!("{} {}", x.label(), x.double()); }

#[derive(Clone, Copy, PartialOrd, PartialEq)]
struct Coord(i32, i32);
struct Axis;
struct Distance<U>(i32, PhantomData<U>);
impl<U> Add for Distance<U> {
    type Output = Distance<U>;
    fn add(self, other: Self) -> Self::Output {
        Distance(self.0 + other.0, PhantomData)
    }
}
struct Offset(i32);
impl Add<Offset> for Coord {
    type Output = Coord;
    fn add(self, x: Offset) -> Coord { Coord(self.0 + x.0, self.1) }
}
fn main() {
    let a = select(true);
    let b = select(false);
    println!("{} {} {} {}", a.label(), a.scale(10), b.label(), b.scale(10));
    print(&Triple);
    println!("{}", <Triple as Factor>::scale(&Triple));
    let small = Coord(4, 1);
    let large = Coord(4, 9);
    println!("{} {} {}", small < large, large <= small, large >= large);
    let shifted = small + Offset(7);
    println!("{}", shifted.0);
    let x: Distance<Axis> = Distance(6, PhantomData);
    let y: Distance<Axis> = Distance(13, PhantomData);
    let z = x + y;
    println!("{}", z.0);
}
