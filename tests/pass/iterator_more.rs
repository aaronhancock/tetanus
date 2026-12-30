fn maybe(n: i32) -> Option<i32> {
    print!("[{n}]");
    if n < 0 {
        return None;
    }
    Some(n * 2)
}

fn main() {
    let values = vec![1, 9, 3, 8];
    let pos = values.iter().filter(|&&x| x > 1).position(|&x| x == 8);
    let found = values.iter().find(|&&x| x > 3).copied();
    println!("{pos:?} {found:?}");

    let mut cursor = values.iter();
    let first = cursor.next().copied();
    let offset = cursor.position(|&x| x == 3);
    let last = cursor.find(|&&x| x > 5).copied();
    println!("{first:?} {offset:?} {last:?} {:?}", cursor.next());
    println!("{}", values.len());

    let words = vec!["12", "bad", "34"];
    let numbers: Vec<_> = words
        .into_iter()
        .filter_map(|s| s.parse::<i32>().ok())
        .collect();
    println!("{numbers:?}");

    let partial = vec![1, -2, 3]
        .into_iter()
        .map(|x| maybe(x))
        .collect::<Option<Vec<_>>>();
    println!("{partial:?}");
    let all = vec!["1", "3"]
        .into_iter()
        .map(|s| s.parse::<i32>())
        .collect::<Result<Vec<_>, _>>();
    println!("{all:?}");

    let records = vec!["10", "bad", "20"];
    let (ok, bad): (Vec<_>, Vec<_>) = records
        .into_iter()
        .map(|s| s.parse::<i32>())
        .partition(Result::is_ok);
    let parsed: Vec<_> = ok.into_iter().map(Result::unwrap).collect();
    println!("{parsed:?} errors={}", bad.len());
}
