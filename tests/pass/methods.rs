fn main() {
    let mut name = String::from("  Tetanus  ");
    name = name.trim().to_ascii_uppercase();
    name.push('🦀');
    name.insert(0, '!');
    let mark = name.remove(0);
    let crab = name.pop().unwrap();
    let reversed: String = name.chars().rev().collect();
    let found = name.find('N').unwrap();
    println!("{mark}{name}{crab} {reversed} {found}");

    let n = "31".parse::<i32>().unwrap();
    let failed = "256".parse::<u8>().is_err();
    let words: Vec<&str> = "oxidized   iron".split_whitespace().collect();
    println!("{} {failed} {}", n + 11, words.join("-"));

    let mut items = vec![8, 2, 1, 2];
    items.insert(0, 5);
    items.sort();
    items.dedup();
    let index = items.binary_search(&5).unwrap();
    let first = items.first().copied().unwrap();
    items.reverse();
    let last = items.pop().unwrap();
    println!("{index} {first} {last} {} {items:?}", items.contains(&2));
}
