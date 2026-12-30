fn append(label: &mut String, suffix: &str) {
    label.push_str(suffix);
}

fn valid(label: &str) -> bool {
    label.starts_with("te") && label.ends_with("!")
}

fn main() {
    let mut label = String::from("te");
    let suffix = "tanus";
    append(&mut label, suffix);
    label.push_str("⚙!");
    println!("{} {} {} {}", label, label.len(), valid(&label), suffix);
}
