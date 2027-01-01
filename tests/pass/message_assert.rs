fn unexpected() -> u32 {
    panic!("format argument evaluated on success")
}

fn verify(count: u32) {
    assert!(count > 0, "expected at least one");
    assert_ne!(count, 7, "reserved count");
    assert_eq!(count, 2, "wrong number");
    assert!(count > 0, "unexpected {value}", value = unexpected());
    assert_ne!(count, 7, "unexpected {}", unexpected(),);
    assert_eq!(count, 2, "wrong number {count}");
    debug_assert!(count > 0, "unexpected {}", unexpected());
}

fn main() {
    verify(2);
}
