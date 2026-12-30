mod reading;

fn main() {
    for celsius in [-40, 0, 25, 100] {
        println!("{}", reading::show(celsius));
    }
}
