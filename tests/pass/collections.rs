fn main() {
    let delta: [i32; 2] = [2, 4];
    let mut values = vec![3, 1];
    values.push(delta[1]);
    values[0] += delta[0];
    let mut doubled = [0; 3];
    for i in 0..values.len() {
        doubled[i] = values[i] * 2;
    }
    println!("{:?} {:?}", values, doubled);
}
