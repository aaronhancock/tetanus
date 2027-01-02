fn main() {
    let mut number = 39;
    let borrowed = &&&& mut number;
    assert_eq!(****borrowed, 39);
    let x: i32 = 2;
    let x = x + 3 * 4;
    let mut y = {
        let x = x - 1;
        if x > 10 {
            x * 2
        } else {
            x
        }
    };
    y = y - x;
    let ok: bool = !(x <= y) && x != 0;
    println!("{} {} {} {} {}", x, y, ok, -7 / 3, -7 % 3);
}
