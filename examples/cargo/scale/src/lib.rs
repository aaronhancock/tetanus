pub fn fahrenheit(celsius: i32) -> i32 {
    celsius * 9 / 5 + 32
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn freezing() {
        assert_eq!(fahrenheit(0), 32);
    }

    #[test]
    fn boiling() {
        assert_eq!(fahrenheit(100), 212);
    }
}
