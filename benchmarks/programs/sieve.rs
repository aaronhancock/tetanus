fn main() {
    let limit = 16_777_216usize;
    let mut composite = vec![0u8; limit];
    let mut primes = 0u64;
    for i in 2..limit {
        if composite[i] == 0 {
            primes += 1;
            let mut j = i * i;
            while j < limit {
                composite[j] = 1;
                j += i;
            }
        }
    }
    println!("{primes}");
}
