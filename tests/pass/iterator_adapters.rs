struct Steps {
    n: i32,
}

impl Iterator for Steps {
    type Item = i32;

    fn next(&mut self) -> Option<Self::Item> {
        self.n += 2;
        Some(self.n)
    }
}

fn pairs(first: Vec<i32>, last: Vec<i32>) -> impl Iterator<Item = i32> {
    first.into_iter().chain(last.into_iter()).cycle()
}

fn main() {
    let mut cycle = pairs(vec![2], vec![3]);
    for _ in 0..4 {
        print!("{} ", cycle.next().unwrap());
    }
    println!();
    let steps = Steps { n: 0 };
    for n in steps.skip(1).take(3) {
        print!("{n} ");
    }
    let items = [3, 4, 5];
    for (i, &n) in items.iter().enumerate() {
        if i != 1 {
            print!("{i}:{n} ");
        }
    }
    let sum: i32 = (1..).take_while(|&n| n < 5).sum();
    println!("{sum}");
}
