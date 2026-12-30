fn main() {
    for n in 1..4 {
        print!("{}", n);
    }
    print!(" ");
    let mut sum = 0;
    let end = 10;
    for i in 0..end {
        if i == 2 {
            continue;
        }
        if i == 6 {
            break;
        }
        sum += i;
    }
    while sum >= 10 {
        print!("{sum} ");
        sum -= 1;
    }
    println!("{sum}");
}
