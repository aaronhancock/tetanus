fn main() {
    let mut bytes = 0usize;
    let mut hits = 0usize;
    for i in 0usize..500_000 {
        let mut record = format!("reading:{i}");
        record.push_str(" status=oxidized");
        if record.contains("47") {
            hits += 1;
        }
        bytes += record.len();
    }
    println!("{bytes} {hits}");
}
