use std::collections::{HashMap, HashSet};

#[derive(PartialEq, Eq, Hash)]
struct Ticket<'a> {
    owner: &'a str,
    number: u32,
}

struct Seat<'a> {
    label: &'a str,
}

type Tickets<'a> = HashMap<Ticket<'a>, Seat<'a>>;

fn main() {
    let mut seats: Tickets = HashMap::new();
    seats.insert(Ticket { owner: "Ada", number: 1 }, Seat { label: "A7" });
    let key = Ticket { owner: "Ada", number: 1 };
    match seats.get(&key) {
        Some(seat) => println!("{}", seat.label),
        None => println!("unknown"),
    }
    let counts = HashMap::from([("a", 3usize), ("bb", 4usize)]);
    let mut total = 0usize;
    for (key, &value) in counts.iter() {
        total += key.len() * value;
    }
    println!("{total}");

    let a: HashSet<i32> = vec![1, 2, 2].into_iter().collect();
    let b = HashSet::from([2, 3]);
    let common = a.intersection(&b).collect::<Vec<&i32>>();
    let outside = a.symmetric_difference(&b).copied().collect::<Vec<i32>>();
    let left = a.difference(&b).collect::<Vec<_>>();
    let combined = a.union(&b).collect::<Vec<_>>();
    println!("{common:?} {} {left:?} {}", outside.len(), combined.len());
    println!("{:?}", HashSet::from([7]));
}
