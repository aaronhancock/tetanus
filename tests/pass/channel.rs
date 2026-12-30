use std::sync::mpsc;
use std::thread;
fn main() {
    let (tx, rx) = mpsc::channel();
    let copy = tx.clone();
    thread::spawn(move || {
        let batch = vec![String::from("one"), String::from("aa")];
        for x in batch {
            copy.send(x).unwrap();
        }
    });
    thread::spawn(move || { tx.send(String::from("end")).unwrap(); });
    let mut n = 0;
    for msg in rx { n += msg.len() as i32; }
    println!("sum {n}");
    let (a, b) = mpsc::channel();
    a.send(42).unwrap();
    drop(a);
    for x in b { println!("{x}"); }
    let (sender, receiver) = mpsc::channel();
    sender.send(1).unwrap();
    for _value in receiver { break; }
    println!("closed {}", sender.send(2).is_err());
    let (writer, _mailbox) = mpsc::channel();
    thread::spawn(move || { writer.send(8).unwrap(); });
}
