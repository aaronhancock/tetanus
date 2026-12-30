fn mark(n: i32) -> i32 {
    print!("[{}]", n);
    n
}

fn main() {
    let text = format!(
        r#""{1}"\{0}:{0} ${{x}} {tag}"#,
        mark(3),
        mark(4),
        tag = "ok"
    );
    println!("{}\t\x41\u{2603}", text);
}
