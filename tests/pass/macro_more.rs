macro_rules! evaluate {
    (eval $expr:expr) => {{
        let result: i32 = $expr;
        println!("{} = {}", stringify!($expr), result);
    }};
    (eval $expr:expr, $(eval $rest:expr),+) => {{
        evaluate! { eval $expr }
        evaluate! { $(eval $rest),+ }
    }};
}

macro_rules! check {
    ($left:expr; and $right:expr) => { $left && $right };
    ($left:expr; or $right:expr) => { $left || $right };
}

macro_rules! select {
    (on) => { true };
    (off) => { false };
}

fn main() {
    let result = 6;
    evaluate! { eval 1 + 2, eval (1 + 2) * 3, eval result / 2, eval -2+4 }
    println!("{} {}", check!(select!(on); and false), check!(select!(off); or true));
    println!("{}", stringify!(unknown!("$value")));
}
