#[derive(Debug)]
enum Message<T, E> {
    Value(T),
    Error(E),
    Pair(T, E),
    Empty,
}

fn score(item: Message<u32, i32>) -> i32 {
    match item {
        Message::Value(n) => n as i32,
        Message::Error(e) => e,
        Message::Pair(n, e) => n as i32 + e,
        Message::Empty => 0,
    }
}

fn main() {
    let ok: Message<u32, i32> = Message::Value(10);
    let error = Message::<u32, i32>::Error(-3);
    let pair = Message::Pair(8u32, -2i32);
    let empty: Message<u32, i32> = Message::Empty;
    println!("{ok:?} {error:?} {pair:?} {empty:?}");
    println!("{} {} {} {}", score(ok), score(error), score(pair), score(empty));
}
