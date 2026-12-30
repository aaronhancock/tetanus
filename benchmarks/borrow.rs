fn has_end(s: &str) -> bool {
    s.ends_with("z")
}

fn main() {
    let mut text = String::new();
    for _ in 0..4096 {
        text.push_str("abcdefghijklmnop");
    }
    let mut count = 0usize;
    for i in 0usize..25_000 {
        if i % 2 == 0 {
            text.push_str("z");
        } else {
            text.push_str(".");
        }
        if has_end(&text) {
            count += 1;
        }
    }
    println!("{} {}", count, text.len());
}
