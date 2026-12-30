fn trace(x: i32) -> i32 {
    print!("[{x}]");
    x * 2
}

fn main() {
    let values = vec![1, 2, 3, 4];
    let limit = 4;
    let sum = values
        .iter()
        .map(|x| x * 2)
        .filter(|&x| x >= limit)
        .sum::<i32>();
    let odd = values
        .iter()
        .filter(|&&n| n % 2 == 1)
        .copied()
        .collect::<Vec<i32>>();
    let hit = values.iter().map(|&n| trace(n)).any(|n| n == limit);
    let mut total = 0;
    for x in &values {
        total += x;
    }
    for &x in odd.iter() {
        total -= x;
    }
    let squares: Vec<i32> = (1..=3).map(|i| i * i).collect();
    let product: i32 = squares.into_iter().product();
    println!(" {sum} {odd:?} {hit} {total} {product}");

    let mut weights = [1.5, 2.0];
    for n in weights.iter_mut() {
        *n *= 2.0;
    }
    let mut letters = ['a', 'b'];
    for ch in &mut letters {
        *ch = ch.to_ascii_uppercase();
    }
    let words = ["red", "iron"];
    let lengths = words.iter().map(|&s| s.len()).sum::<usize>();
    println!("{} {:?} {lengths}", weights.iter().sum::<f64>(), letters);
}
