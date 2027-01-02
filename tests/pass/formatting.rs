fn mark(n: i32) -> i32 {
    print!("[{}]", n);
    n
}

struct Label;

impl std::fmt::Display for Label {
    fn fmt(&self, target: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        std::fmt::Display::fmt("literal", target)
    }
}

fn main() {
    assert_eq!(format!("{}", Label), "literal");
    macro_rules! label {
        ($kind:ident, $size:expr) => { concat!("kind=", stringify!($kind), ":", $size) };
    }
    assert_eq!(label!(u8, 0x12), "kind=u8:18");
    let size = 12;
    assert_eq!(format!(concat!("size ", "{size}"), size = size), "size 12");

    let bytes = [b'a', 0xc3, 0xa9];
    let borrowed = String::from_utf8_lossy(&bytes);
    let replaced = String::from_utf8_lossy(&[b'b', 0xff]);
    assert_eq!(format!("{} |{:>5.1}| {:?} {}", borrowed, borrowed, replaced, replaced),
               "aé |    a| \"b�\" b�");
    assert_eq!(borrowed.into_owned(), "aé");
    assert_eq!(replaced.into_owned(), "b�");

    let text = format!(
        r#""{1}"\{0}:{0} ${{x}} {tag}"#,
        mark(3),
        mark(4),
        tag = "ok"
    );
    println!("{}\t\x41\u{2603}", text);
}
