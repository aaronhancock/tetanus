fn check(n: i32) -> Result<i32, i32> {
    if n < 0 { Err(-n) } else { Ok(n) }
}

fn twice(n: i32) -> Result<i32, i32> {
    let value = check(n)?;
    Ok(value * 2)
}

fn main() {
    let good = twice(4).and_then(|x| Ok(x + 1));
    let bad = twice(-3).map_err(|e| e * 2);
    let code = match bad {
        Err(n) => n,
        Ok(_) => 0,
    };
    if let Ok(n) = good {
        print!("{n} ");
    }
    let failure = Result::<i32, i32>::Err(4);
    let fallback = failure.unwrap_or_else(|e| e + 1);
    let missing = None::<i32>.ok_or("missing");
    let note = match missing {
        Ok(_) => "present",
        Err("missing") => "absent",
        Err(_) => "unknown",
    };
    println!("{code} {} {} {fallback} {note}", good.is_ok(), bad.err().unwrap_or(0));
}
