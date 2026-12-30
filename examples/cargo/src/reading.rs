#[cfg(feature = "fahrenheit")]
pub fn show(celsius: i32) -> String {
    format!("{} °F", scale::fahrenheit(celsius))
}

#[cfg(not(feature = "fahrenheit"))]
pub fn show(celsius: i32) -> String {
    format!("{} °C", celsius)
}
