/* Tokens like " and /* nested */
 are just comment text. */
fn main() {
    let name = 42;
    print!("{{{name}}}\t"); // no trailing newline
    println!("\"{}\"\\100%\n// not a comment", true);
    println!();
}
