fn verify(count: u32) {
    assert!(count > 0, "expected at least one");
    assert_ne!(count, 7, "reserved count");
    assert_eq!(count, 2, "wrong number");
}

fn main() {
    verify(2);
}
