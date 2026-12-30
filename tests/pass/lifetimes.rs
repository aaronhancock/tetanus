struct Label<'a> {
    text: &'a str,
}

impl<'a> Label<'a> {
    fn show(&self, _fallback: &str) -> &str {
        self.text
    }
}

fn first<'a>(left: &'a str, _right: &str) -> &'a str {
    left
}

fn heading() -> &'static str {
    "message"
}

fn main() {
    let text = String::from("rust");
    let label = Label { text: text.as_str() };
    let visible = label.show("fallback");
    println!("{} {}", heading(), first(visible, "other"));
}
