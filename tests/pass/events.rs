#[derive(Debug)]
enum Event {
    Start,
    Reading { channel: i32, value: i32 },
}

enum Flag {
    Off,
    Hot = 0x20,
    Alarm,
}

fn main() {
    use Event::{Reading, Start};
    use Flag::*;
    let e = Reading { channel: 2, value: 12 };
    println!("{e:?} {:?} {} {} {}", Start, Off as u8, Hot as u8, Alarm as u8);
    match e {
        Reading { value, .. } => println!("{value}"),
        Start => println!("start"),
    }
}
