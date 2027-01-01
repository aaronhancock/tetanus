"""Check owned TCP streams, lazy line iteration and loopback worker shutdown."""

import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import selectors
import socket
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TIMEOUT = 8

ADDRESSES = r"""
use std::net::{IpAddr, SocketAddr};
fn main() {
    let ip: IpAddr = "192.0.2.45".parse().expect("IPv4");
    let v6 = "2001:db8::9".parse::<IpAddr>().unwrap();
    let socket = "[::1]:8080".parse::<SocketAddr>().unwrap();
    println!("{ip} {} {v6} {} {}", ip.is_ipv4(), v6.is_ipv6(), socket.port());
    println!("{}", "127.300.0.1".parse::<IpAddr>().is_err());
    use std::net::{Ipv4Addr as V4, Ipv6Addr, SocketAddrV4, SocketAddrV6};
    let host = V4::new(192, 0, 2, 45);
    let segment: u16 = 0xdb8;
    let host6 = Ipv6Addr::new(0x2001, segment, 0, 0, 0, 0, 0, 9);
    let a = SocketAddrV4::new(host, 80);
    let b = SocketAddrV6::new(host6, 443, 19, 7);
    println!("{a} {b} {} {} {} {}", a.port(), b.port(), b.flowinfo(), b.scope_id());
    println!("{} {} {}", host.octets()[3], host6.octets()[3], std::net::Ipv6Addr::LOCALHOST);
    let endpoint = SocketAddr::new(IpAddr::V4(host), 123);
    println!("{} {}", endpoint.ip(), endpoint.port());
    println!("{}", "[::1]:80".parse::<SocketAddrV4>().is_err());
    let parsed: SocketAddrV6 = "[fe80::1%7]:81".parse().unwrap();
    println!("{parsed} {} {}", parsed.flowinfo(), parsed.scope_id());
}
"""

USER_ADDRESSES = r"""
#[allow(dead_code)]
enum IpAddr {
    V4(u8, u8, u8, u8),
    V6(String),
}
#[allow(dead_code)]
struct SocketAddr { host: IpAddr, port: u16 }

fn main() {
    {
        use std::net::IpAddr;
        let ip: IpAddr = "::1".parse().unwrap();
        println!("{}", ip.is_ipv6());
    }
    let local: IpAddr = IpAddr::V4(127, 0, 0, 1);
    let address: SocketAddr = SocketAddr { host: local, port: 8081 };
    let standard = "127.0.0.1:8082".parse::<std::net::SocketAddr>().unwrap();
    println!("{} {}", address.port, standard.port());
}
"""

SERVER = r"""
use std::{
    fs,
    io::{BufReader, prelude::*},
    net::{TcpListener, TcpStream},
};

fn respond(mut stream: TcpStream) {
    let reader = BufReader::new(&stream);
    let rows: Vec<_> = reader.lines()
        .map(|item| item.unwrap())
        .take_while(|text| !text.is_empty())
        .collect();
    let count = rows.len();
    let size = rows[0].len();
    let file = if rows[0] == "GET / HTTP/1.1" { "index.txt" } else { "other.txt" };
    let payload = fs::read_to_string(file).unwrap();
    let bytes = payload.len();
    let reply = format!("{count} {size} {bytes}\r\n\r\n{payload}");
    stream.write_all(reply.as_bytes()).unwrap();
}

fn main() {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    println!("{}", listener.local_addr().unwrap().port());
    for incoming in listener.incoming().take(3) {
        let stream = incoming.unwrap();
        respond(stream);
    }
}
"""

WORKERS = r"""
use std::{
    io::{BufRead, BufReader, Write},
    net::{TcpListener, TcpStream},
    thread,
};

fn echo(mut stream: TcpStream) {
    let reader = BufReader::new(&stream);
    let line = reader.lines().next().unwrap().unwrap();
    stream.write_all(line.as_bytes()).unwrap();
}

fn main() {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    println!("{}", listener.local_addr().unwrap().port());
    let mut workers = Vec::new();
    for item in listener.incoming().take(3) {
        let connection = item.unwrap();
        workers.push(thread::spawn(|| echo(connection)));
    }
    for job in workers { job.join().unwrap(); }
}
"""

CLIENT = r"""
use std::{io::{BufReader, prelude::*}, net::{TcpListener, TcpStream}, thread};

fn main() {
    let address = "127.0.0.1:0".parse::<std::net::SocketAddr>().unwrap();
    let listener = TcpListener::bind(address).unwrap();
    let port = listener.local_addr().unwrap().port();
    let client = thread::spawn(move || {
        let mut socket = TcpStream::connect(format!("127.0.0.1:{port}")).unwrap();
        socket.write_all(b"from child\n").unwrap();
        let reader: BufReader<&TcpStream> = BufReader::new(&socket);
        println!("{}", reader.lines().next().unwrap().unwrap());
    });
    for incoming in listener.incoming().take(1) {
        let mut socket = incoming.unwrap();
        let text = BufReader::new(&socket).lines().next().unwrap().unwrap();
        let response = format!("received {text}\n");
        socket.write_all(response.as_bytes()).unwrap();
    }
    client.join().unwrap();
}
"""

REJECT = {
    "custom_ip_parse": 'enum IpAddr { Home } fn main() { let ip: IpAddr = "::1".parse().unwrap(); }',
    "custom_socket_parse": 'struct SocketAddr; fn main() { let _a = "[::1]:9".parse::<SocketAddr>(); }',
    "custom_ip_method": "struct IpAddr; fn main() { let ip = IpAddr; ip.is_ipv4(); }",
    "custom_socket_bind": (
        "struct SocketAddr; fn main() { let _listener = std::net::TcpListener::bind(SocketAddr); }"
    ),
    "missing_mut": SERVER.replace("mut stream: TcpStream", "stream: TcpStream"),
    "wrong_buffer": SERVER.replace("BufReader::new(&stream)", "BufReader::new(123)"),
    "wrong_limit": SERVER.replace("take(3)", "take(false)"),
    "moved_socket": SERVER.replace("respond(stream);", "respond(stream); respond(stream);"),
    "reader_consumed_twice": SERVER.replace(
        "let count =", "let second = reader.lines().next(); let count ="
    ),
    "active_reader": SERVER.replace(
        "let rows:", 'stream.write_all(b"test").unwrap(); let rows:'
    ),
    "unknown_method": SERVER.replace("write_all", "unsupported_operation"),
    "wrong_address": SERVER.replace('"127.0.0.1:0"', "false"),
    "wrong_import": SERVER.replace("net::{", "net::{Nonexistent, "),
}


def build(driver, work, name, source, *, reference=True):
    path = work / f"{name}.rs"
    path.write_text(source)
    bins = []
    if reference:
        rust = work / f"rust-{name}"
        subprocess.run([os.environ.get("RUSTC", "rustc"), "--edition=2024", path, "-o", rust],
                       check=True, timeout=60, cwd=work)
        bins.append(rust)
    translated = work / f"blood-{name}"
    subprocess.run([driver, "build", path, "-o", translated], check=True, timeout=60, cwd=work)
    return bins + [translated]


@contextmanager
def serve(binary):
    with subprocess.Popen([binary], stdout=subprocess.PIPE, cwd=binary.parent) as process:
        try:
            with selectors.DefaultSelector() as ready:
                ready.register(process.stdout, selectors.EVENT_READ)
                if not ready.select(TIMEOUT):
                    raise AssertionError(f"{binary.name} timed out waiting for its port")
            port = int(process.stdout.readline())
            yield ("127.0.0.1", port)
            if process.wait(timeout=TIMEOUT) != 0:
                raise AssertionError(f"{binary.name} did not exit successfully")
        finally:
            if process.poll() is None:
                process.kill()


def exchange(client, data, *, eof=False):
    client.sendall(data)
    if eof:
        client.shutdown(socket.SHUT_WR)
    result = b""
    while chunk := client.recv(4096):
        result += chunk
    return result


def check_server(binary):
    with serve(binary) as address:
        # No half-close for the first two requests. Reading to EOF instead of
        # stopping at the empty line would deadlock with these clients.
        for request, expected in (
            (b"GET / HTTP/1.1\r\nX: hi\r\n\r\n", "2 14 5\r\n\r\ncaf\u00e9".encode()),
            (b"A" * 9000 + b"\n\n", b"1 9000 1\r\n\r\n?"),
            (b"last\r", b"1 5 1\r\n\r\n?"),
        ):
            with socket.create_connection(address, timeout=TIMEOUT) as client:
                got = exchange(client, request, eof=request.endswith(b"\r"))
                if got != expected:
                    raise AssertionError(f"{binary.name}: {got!r} != {expected!r}")


def check_workers(binary):
    with serve(binary) as address:
        # Hold one worker in a read while a second worker services a client.
        with socket.create_connection(address, timeout=TIMEOUT) as slow:
            with socket.create_connection(address, timeout=TIMEOUT) as fast:
                if exchange(fast, b"second\n") != b"second":
                    raise AssertionError("second worker failed")
            if exchange(slow, b"first\r\n") != b"first":
                raise AssertionError("first worker failed")
        with socket.create_connection(address, timeout=TIMEOUT) as last:
            if exchange(last, b"final\n") != b"final":
                raise AssertionError("last worker did not finish before shutdown")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT / "tetanus")
    parser.add_argument("--compile-only", action="store_true", help="skip all socket I/O")
    opts = parser.parse_args()
    driver = opts.driver.resolve()
    blood = ROOT / ".toolchain/bin/blood"
    if blood.is_file():
        os.environ.setdefault("BLOOD", str(blood))
    with tempfile.TemporaryDirectory(prefix="tetanus-net-") as temp:
        work = Path(temp)
        (work / "index.txt").write_text("caf\u00e9")
        (work / "other.txt").write_text("?")
        for binary in build(driver, work, "addresses", ADDRESSES):
            output = subprocess.check_output([binary], timeout=TIMEOUT, cwd=work)
            if output != (b"192.0.2.45 true 2001:db8::9 true 8080\ntrue\n"
                          b"192.0.2.45:80 [2001:db8::9%7]:443 80 443 19 7\n45 184 ::1\n"
                          b"192.0.2.45 123\ntrue\n[fe80::1%7]:81 0 7\n"):
                raise AssertionError(f"{binary.name}: {output!r}")
        for binary in build(driver, work, "user_addresses", USER_ADDRESSES):
            output = subprocess.check_output([binary], timeout=TIMEOUT, cwd=work)
            if output != b"true\n8081 8082\n":
                raise AssertionError(f"{binary.name}: {output!r}")
        for stem, source in REJECT.items():
            path = work / f"{stem}.rs"
            path.write_text(source)
            check = subprocess.run([driver, "check", path], cwd=work, capture_output=True, timeout=30)
            if check.returncode != 1 or b"error:" not in check.stderr:
                raise AssertionError(f"expected diagnostic for {stem}, got {check.stderr!r}")
        servers = build(driver, work, "server", SERVER)
        workers = build(driver, work, "workers", WORKERS)
        clients = build(driver, work, "client", CLIENT)
        # Tetanus joins outstanding workers before its main scope closes.
        # A Rust program dropping its handles can exit before their replies.
        detached = WORKERS.replace("let mut workers = Vec::new();", "").replace(
            "workers.push(thread::spawn(|| echo(connection)));", "thread::spawn(|| echo(connection));"
        ).replace("for job in workers { job.join().unwrap(); }", "")
        workers += build(driver, work, "background", detached, reference=False)
        if not opts.compile_only:
            for binary in servers:
                check_server(binary)
            for binary in workers:
                check_workers(binary)
            for binary in clients:
                output = subprocess.check_output([binary], timeout=TIMEOUT, cwd=work)
                if output != b"received from child\n":
                    raise AssertionError(f"{binary.name}: {output!r}")
    mode = "socket builds" if opts.compile_only else "loopback requests and worker shutdown"
    print(f"passed IP parsing, {len(REJECT)} diagnostics, {mode}")


if __name__ == "__main__":
    main()
