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
    let bytes = [2u8, 4, 6, 8, 10, 12];
    let mut index = 4usize;
    for (i, &n) in bytes.iter().enumerate().take(5).skip(2).rev() {
        assert_eq!(i, index);
        assert_eq!(n, bytes[index]);
        index -= 1;
    }
    assert_eq!(index, 1);
    let mut sum = 0u8;
    for n in bytes.iter().rev().copied().skip(1).take(2) { sum += n; }
    assert_eq!(sum, 18);
    for _ in bytes.iter().skip(usize::MAX) { assert!(false); }
    for _ in bytes.iter().take(0) { assert!(false); }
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
