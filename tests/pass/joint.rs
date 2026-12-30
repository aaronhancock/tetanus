fn nested<T: Copy>(n: T) -> T {
    let x: Option<Option<T>> = Some(Some(n));
    x.unwrap().unwrap()
}

fn main() {
    println!("{} {}", nested(7i16), nested(9u64));
}
