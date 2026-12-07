#!/usr/bin/env rust-script
//! Forward a local DSH port to the LAN address of one interface.
//!
//! Replaces `dsh-lan-forward.sh` (3080) and `dsh-lan-forward-3081.sh`:
//! the port is now the first argument.
//!
//! Usage: dsh-lan-forward.rs <port> [interface]
//!
//! ```cargo
//! [package]
//! edition = "2024"
//! ```

#![forbid(unsafe_code)]
#![deny(warnings)]

use std::env;
use std::process::{Command, ExitCode};

const DEFAULT_INTERFACE: &str = "enp4s0";

fn lan_ipv4(interface: &str) -> Option<String> {
    let output = Command::new("ip")
        .args(["-4", "-o", "addr", "show", "dev", interface, "scope", "global"])
        .output()
        .ok()?;
    let text = String::from_utf8_lossy(&output.stdout);
    let ip = text
        .lines()
        .next()?
        .split_whitespace()
        .nth(3)?
        .split('/')
        .next()?
        .to_string();
    (!ip.is_empty()).then_some(ip)
}

fn main() -> ExitCode {
    let mut args = env::args().skip(1);
    let Some(port) = args.next() else {
        eprintln!("usage: dsh-lan-forward.rs <port> [interface]");
        return ExitCode::from(2);
    };
    if port.parse::<u16>().is_err() {
        eprintln!("dsh-lan-forward: invalid port: {port}");
        return ExitCode::from(2);
    }
    let interface = args.next().unwrap_or_else(|| DEFAULT_INTERFACE.to_string());
    let Some(ip) = lan_ipv4(&interface) else {
        eprintln!("dsh-lan-forward: no global IPv4 address on {interface}");
        return ExitCode::FAILURE;
    };
    let listen = format!("TCP4-LISTEN:{port},bind={ip},fork,reuseaddr");
    let target = format!("TCP4:127.0.0.1:{port}");
    match Command::new("/usr/bin/socat").arg(listen).arg(target).status() {
        Ok(status) => ExitCode::from(status.code().unwrap_or(1) as u8),
        Err(err) => {
            eprintln!("dsh-lan-forward: failed to exec socat: {err}");
            ExitCode::FAILURE
        }
    }
}
