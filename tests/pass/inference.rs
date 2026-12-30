#[derive(Debug)]
struct User<'a> {
    name: &'a str,
    id: u8,
}

fn report(val: Option<i32>) {
    if let Some(n) = val {
        if n < 0 {
            panic!("negative {n}");
        }
        println!("{n}");
    }
}

fn main() {
    let name = "Tetanus";
    let id = 8;
    let u = User { name, id };
    let missing = None;
    report(missing);
    report(Some(42));
    println!("{u:?}");
}
