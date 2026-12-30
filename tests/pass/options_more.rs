struct Pair(i32, i32);

fn even(n: i32) -> Option<i32> {
    if n % 2 == 0 { Some(n) } else { None }
}

fn main() {
    let a = Some(8).map(even).flatten().map_or(0, |n| n + 1);
    let b = Some(3).and_then(even).or(Some(4)).unwrap();
    let c = None::<i32>.or_else(|| Some(11)).unwrap();
    let d = Some(Pair(4, 6)).map(|Pair(x, y)| x + y).unwrap();
    let e = Some((3, 7)).map_or_else(|| 1, |(x, y)| x * y);
    let f = None::<u32>.ok_or_else(|| 13).unwrap_err();
    let valid = Some("42".parse::<i32>()).transpose().unwrap().unwrap();
    let absent = Ok::<Option<i32>, i32>(None).transpose().is_none();
    let mut chosen = None::<i32>;
    let selected = chosen.get_or_insert(16);
    println!("{a} {b} {c} {d} {e} {f} {valid} {absent} {selected}");
    println!("{}", chosen.get_or_insert_with(|| 99));
}
