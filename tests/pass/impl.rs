type Units = i32;
const LIMIT: Units = 50;

#[derive(Clone, Copy, PartialEq)]
struct Meter {
    value: Units,
}

struct Delta(Units);

impl Meter {
    pub fn new(value: Units) -> Self {
        Self { value }
    }

    fn add(&mut self, extra: Delta) {
        self.value += extra.0;
    }

    fn high(&self) -> bool {
        self.value >= LIMIT
    }

    fn report(self) {
        println!("{} {}", self.value, self.high());
    }
}

fn main() {
    let mut m = Meter::new(40);
    m.report();
    m.add(Delta(11));
    m.report();
}
