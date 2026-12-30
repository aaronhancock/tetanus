use std::sync::Arc;
use std::thread;

fn main() {
    let values = vec![3, 5, 8];
    thread::spawn(|| println!("worker v0_values?")).join().unwrap();
    let n = values.len();
    thread::spawn(move || println!("moved {values:?}")).join().unwrap();
    let result = thread::spawn(move || n * 7).join().unwrap();
    println!("result {result}");
    let shared = Arc::new(String::from("payload"));
    let owners = thread::spawn(move || Arc::strong_count(&shared)).join().unwrap();
    println!("owners {owners}");
}
