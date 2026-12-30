use std::thread;
use std::sync::Arc;
use std::sync::mpsc::{self, Sender, Receiver};

fn main() {
    let text = Arc::new(String::from("worker"));
    let (tx, rx): (Sender<i32>, Receiver<i32>) = mpsc::channel();
    let mut workers = Vec::new();
    for i in 0..4 {
        let sender = tx.clone();
        let name = Arc::clone(&text);
        workers.push(thread::spawn(move || {
            sender.send(i + name.len() as i32).unwrap();
        }));
    }
    let mut sum = 0;
    for _ in 0..4 {
        sum += rx.recv().unwrap();
    }
    for worker in workers {
        worker.join().unwrap();
    }
    println!("sum {} count {}", sum, Arc::strong_count(&text));
}
