fn maybe(n: i32) -> Option<i32> {
    print!("[{n}]");
    if n < 0 {
        return None;
    }
    Some(n * 2)
}

struct Window<'a> { cursor: std::slice::Iter<'a, u8> }

impl<'a> Window<'a> {
    fn remaining(&self) -> (usize, Option<usize>) { self.cursor.size_hint() }
}

#[derive(Debug, PartialEq)]
enum CollectedItem { Value(u64) }

impl From<u8> for CollectedItem {
    fn from(value: u8) -> Self { Self::Value(value as u64) }
}

enum Packet { Items(Vec<CollectedItem>) }

fn packet(bytes: &[u8]) -> Packet {
    let items = bytes.iter().map(|&value| CollectedItem::from(value)).collect();
    Packet::Items(items)
}

fn main() {
    match packet(&[1, 42, 3]) {
        Packet::Items(items) => assert_eq!(items[1], CollectedItem::Value(42)),
    }
    let bytes = [1u8, 2, 3];
    let mut window = Window { cursor: bytes.iter() };
    assert_eq!(window.remaining(), (3, Some(3)));
    assert_eq!(window.cursor.next().copied(), Some(1));
    assert_eq!(window.remaining(), (2, Some(2)));

    let mut owned = vec![1u8, 2, 3].into_iter();
    assert_eq!(owned.next().unwrap(), 1);
    assert_eq!(owned.next_back().unwrap(), 3);
    assert_eq!(owned.size_hint(), (1, Some(1)));

    let values = vec![1, 9, 3, 8];
    let pos = values.iter().filter(|&&x| x > 1).position(|&x| x == 8);
    let found = values.iter().find(|&&x| x > 3).copied();
    println!("{pos:?} {found:?}");

    let mut cursor = values.iter();
    assert_eq!(cursor.size_hint(), (4, Some(4)));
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
