struct Gauge {
    value: i32,
    limit: i32,
}

enum Reading {
    Normal,
    Excess(i32),
}

fn inspect(gauge: &Gauge) -> Reading {
    if gauge.value > gauge.limit {
        Reading::Excess(gauge.value - gauge.limit)
    } else {
        Reading::Normal
    }
}

fn main() {
    let mut gauge = Gauge { value: 0, limit: 7 };
    for sample in [2, 7, 11, 5] {
        gauge.value = sample;
        match inspect(&gauge) {
            Reading::Normal => println!("{sample} OK"),
            Reading::Excess(extra) => println!("{sample} over by {extra}"),
        }
    }
}
