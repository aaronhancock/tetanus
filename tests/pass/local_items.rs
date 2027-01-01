#!/usr/bin/env rustx
fn value() -> i32 { 1 }

struct Marker(i32);

fn main() {
    let first = {
        let n = value();
        fn value() -> i32 { 2 }
        n
    };
    let second = {
        fn value() -> i32 { next(2) }
        fn next(n: i32) -> i32 {
            fn add(a: i32) -> i32 { a + 1 }
            add(n)
        }
        value()
    };
    println!("{} {} {}", value(), first, second);

    #[derive(Debug)]
    struct Point { x: i32, y: i32 }
    impl Sum for Point {
        fn sum(&self) -> i32 { self.x + self.y }
    }
    trait Sum { fn sum(&self) -> i32; }
    impl Point {
        fn origin() -> Point { Point { x: 0, y: 0 } }
    }
    enum Offset { Zero, Add(i32) }
    fn shifted(p: &Point, delta: Offset) -> i32 {
        match delta {
            Offset::Zero => p.sum(),
            Offset::Add(v) => p.sum() + v,
        }
    }
    let p = Point { x: 2, y: 3 };
    println!("{:?} {} {}", p, shifted(&p, Offset::Zero), shifted(&Point::origin(), Offset::Add(7)));

    let outer = Marker(7);
    let inner = {
        struct Marker(bool);
        Marker(true).0
    };
    println!("{} {}", outer.0, inner);
}
