fn append(label: &mut String, suffix: &str) {
    label.push_str(suffix);
}

fn valid(label: &str) -> bool {
    label.starts_with("te") && label.ends_with("!")
}

fn check_utf8_error(bytes: &[u8], start: usize, length: Option<usize>) {
    if let Err(error) = std::str::from_utf8(bytes) {
        assert_eq!(error.valid_up_to(), start);
        assert_eq!(error.error_len(), length);
    } else {
        panic!("expected an invalid UTF-8 sequence");
    }
}

fn main() {
    check_utf8_error(&[65, 255], 1, Some(1));
    check_utf8_error(&[65, 226, 130], 1, None);
    check_utf8_error(&[65, 226, 130, 65], 1, Some(2));
    check_utf8_error(&[195, 169, 65, 195, 65], 3, Some(1));
    let mut label = String::from("te");
    let suffix = "tanus";
    append(&mut label, suffix);
    label.push_str("⚙!");
    println!("{} {} {} {}", label, label.len(), valid(&label), suffix);
}
