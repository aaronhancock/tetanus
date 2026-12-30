use std::collections::{HashMap, HashSet};

fn score(table: &HashMap<&str, i32>, name: &str) -> i32 {
    table.get(name).copied().unwrap_or(-1)
}

fn main() {
    let mut scores = HashMap::new();
    scores.insert("green", 3);
    let old = scores.insert("green", 8);
    scores.insert("blue", 5);
    println!("{} {} {} {}", old.unwrap(), scores["green"], score(&scores, "blue"), score(&scores, "red"));
    println!("{} {} {}", scores.contains_key("green"), scores.remove("green").unwrap(), scores.len());

    let mut colors = HashSet::<&str>::with_capacity(4);
    println!("{} {}", colors.insert("red"), colors.insert("red"));
    colors.insert("blue");
    let blue = HashSet::from(["blue"]);
    println!("{} {} {}", blue.is_subset(&colors), colors.is_superset(&blue), blue.is_disjoint(&colors));
    println!("{} {}", colors.remove("red"), colors.contains("red"));
    colors.clear();
    println!("{}", colors.is_empty());

    let mut labels: HashMap<i32, String> = HashMap::from([(1, String::from("one")), (2, String::from("two"))]);
    let first = labels.get(&1).cloned().unwrap();
    labels.clear();
    println!("{} {}", first, labels.len());
}
