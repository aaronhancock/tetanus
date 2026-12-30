fn view(s: &String) -> &str { s.as_str() }
fn fixed(_: &String) -> &'static str { "fixed" }
fn main() {
    let mut text = String::from("one");
    let slice = view(&text);
    println!("{text} {slice}");
    let label = fixed(&text);
    text.clear();
    text.push_str("two");
    println!("{text} {label}");

    let owned = Some(text);
    if let Some(_) = owned { println!("present"); }
    if let Some(name) = owned { println!("{name}"); }
}
