fn next_even(n: i32) -> Option<i32> {
    if n % 2 == 0 {
        Some(n + 2)
    } else {
        None
    }
}

fn advance(n: i32) -> Option<i32> {
    let next = next_even(n)?;
    Some(next * 2)
}

fn main() {
    let mut slot = advance(4).map(|n| n - 2);
    while let Some(n) = slot.take() {
        print!("{n} ");
    }
    let empty = Option::<i32>::None;
    let backup = advance(3).unwrap_or_else(|| 7);
    let nested = Some(next_even(2));
    let choice = match nested {
        Some(Some(n)) if n > 0 => n,
        Some(_) => 0,
        None => -1,
    };
    let score = if let Some(n) = next_even(8) { n } else { 0 };
    let chained = Some(4).and_then(|n| next_even(n)).unwrap();
    println!("{} {} {backup} {choice} {score} {chained}", slot.is_none(), empty.unwrap_or(3));
}
