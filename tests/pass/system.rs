use std::env;
use std::fs;
use std::path::Path;
use std::rc::Rc;

fn main() {
    let args: Vec<String> = env::args().collect();
    println!("argv available {}", !args.is_empty());

    let path = Path::new(".");
    let mut child = path.join("fixtures");
    child.push("one.txt");
    child.set_file_name("two.txt");
    println!("{}", child.display());
    println!("missing {}", fs::read_to_string("").is_err());

    let original = Rc::new(String::from("shared"));
    {
        let copy = Rc::clone(&original);
        println!("{} {}", Rc::strong_count(&original), copy);
    }
    println!("{}", Rc::strong_count(&original));
}
