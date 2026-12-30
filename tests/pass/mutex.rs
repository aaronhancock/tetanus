use std::sync::{Arc, Mutex};
use std::thread;

fn main() {
    let first = Mutex::new(2);
    {
        let mut x = first.lock().unwrap();
        *x += 5;
        println!("{first:?}");
    }
    println!("{first:?}");
    let initial = *first.lock().unwrap();
    let counter = Arc::new(Mutex::new(initial));
    let mut jobs = Vec::new();
    for i in 0..6 {
        let shared = Arc::clone(&counter);
        let worker = thread::spawn(move || {
            for _ in 0..200 {
                let mut n = shared.lock().expect("guard");
                *n += i;
                *n += 1;
            }
        });
        jobs.push(worker);
    }
    for job in jobs { job.join().unwrap(); }
    let total = *counter.lock().unwrap();
    println!("sum {total} locks {}", Arc::strong_count(&counter));
}
