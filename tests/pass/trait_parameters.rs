use std::pin::Pin;
use std::task::{Context, Poll};

trait Sender {
    type Item;
    fn poll_send(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Option<Self::Item>>;
}

trait First: Sender {
    async fn first(&mut self) -> Option<Self::Item> where Self: Unpin;
}

unsafe trait Marker {}
unsafe impl Marker for i32 {}

trait Total<Rhs = Self> {
    fn total(self, rhs: Rhs) -> i32;
    fn zero() -> i32;
}

struct Number(i32);

impl Total for Number {
    fn total(self, rhs: Number) -> i32 { self.0 + rhs.0 }
    fn zero() -> i32 { 0 }
}

fn main() {
    println!("{} {}", Number(20).total(Number(22)), <Number as Total>::zero());
}
