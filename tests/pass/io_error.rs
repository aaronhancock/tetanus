use std::fmt::Display;

fn new() { println!("unrelated constructor"); }

fn convert(_: std::fmt::Error) -> std::io::Error {
    std::io::Error::new(std::io::ErrorKind::Other, "fmt error")
}

enum Fault { Cause(std::io::Error) }

struct Writer<'a, 'b> { inner: &'a mut std::fmt::Formatter<'b> }

fn emit(f: &mut std::fmt::Formatter<'_>, text: &str) -> std::fmt::Result {
    f.write_str(text)
}

impl<'a, 'b> Writer<'a, 'b> {
    fn prefix(&mut self) -> std::fmt::Result {
        emit(self.inner, "error")?;
        emit(self.inner, ": ")
    }
}

impl Display for Fault {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        {
            let mut writer = Writer { inner: f };
            writer.prefix()?;
        }
        match self { Fault::Cause(err) => Display::fmt(err, f) }
    }
}

fn main() {
    let result: Result<(), std::fmt::Error> = Err(std::fmt::Error);
    let err = result.map_err(convert).unwrap_err();
    println!("{:?} |{:>12}| |{:.3}| {:?}", err.kind(), err, err, err);
    println!("{}", Fault::Cause(err));
    new();
}
