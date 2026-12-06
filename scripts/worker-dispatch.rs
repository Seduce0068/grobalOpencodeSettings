#!/usr/bin/env rust-script
//! Worker dispatcher across OpenCode models and DeepSeek Harness (`dsh`).
//!
//! Routes one-shot worker tasks by profile (`explore`, `fast`, `long`, `review`, `dsh`),
//! enforces wall-clock timeouts via `try_wait`, and prevents parent context pollution by
//! spilling oversized combined output to `$HOME/.local/share/worker-dispatch/logs/`.
//!
//! ```cargo
//! [package]
//! edition = "2024"
//! ```

#![forbid(unsafe_code)]
#![deny(warnings)]

use std::env;
use std::fs::{self, OpenOptions};
use std::io::{self, Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, ExitStatus, Stdio};
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

const DEFAULT_TIMEOUT_SECS: u64 = 180;
const DEFAULT_MAX_LINES: usize = 80;
const POLL_INTERVAL_MS: u64 = 50;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Profile {
    Explore,
    Fast,
    Long,
    Review,
    Dsh,
}

impl Profile {
    fn parse(raw: &str) -> Result<Self, String> {
        match raw {
            "explore" => Ok(Self::Explore),
            "fast" => Ok(Self::Fast),
            "long" => Ok(Self::Long),
            "review" => Ok(Self::Review),
            "dsh" => Ok(Self::Dsh),
            other => Err(format!(
                "unknown profile `{other}` (expected: explore, fast, long, review, dsh)"
            )),
        }
    }

    fn opencode_model(self) -> Option<&'static str> {
        match self {
            Self::Explore => Some("opencode/deepseek-v4.1-flash-free"),
            Self::Fast => Some("nvidia/z-ai/glm-5.3-flash"),
            Self::Long => Some("amd/deepseek-v4.1-flash"),
            Self::Review => Some("nvidia/moonshotai/kimi-k3.1-pro"),
            Self::Dsh => None,
        }
    }
}

#[derive(Debug)]
struct Config {
    profile: Profile,
    cwd: Option<PathBuf>,
    timeout_secs: u64,
    max_lines: usize,
    read_stdin: bool,
    dry_run: bool,
    show_help: bool,
    prompt_parts: Vec<String>,
}

impl Default for Config {
    fn default() -> Self {
        Self {
            profile: Profile::Explore,
            cwd: None,
            timeout_secs: DEFAULT_TIMEOUT_SECS,
            max_lines: DEFAULT_MAX_LINES,
            read_stdin: false,
            dry_run: false,
            show_help: false,
            prompt_parts: Vec::new(),
        }
    }
}

struct ChildInvocation {
    program: PathBuf,
    args: Vec<String>,
    work_dir: PathBuf,
    extra_env: Vec<(String, String)>,
}

struct ChildOutcome {
    status: Option<ExitStatus>,
    timed_out: bool,
    stdout: Vec<u8>,
    stderr: Vec<u8>,
}

fn print_help() {
    println!(
        "\
worker-dispatch - Dispatch one-shot worker tasks to OpenCode or dsh

USAGE:
  worker-dispatch [OPTIONS] [--] <prompt...>
  worker-dispatch [OPTIONS] --stdin

OPTIONS:
  --profile <name>   Worker profile (default: explore)
                       explore : opencode run -m opencode/deepseek-v4.1-flash-free
                       fast    : opencode run -m nvidia/z-ai/glm-5.3-flash
                       long    : opencode run -m amd/deepseek-v4.1-flash
                       review  : opencode run -m nvidia/moonshotai/kimi-k3.1-pro
                       dsh     : $HOME/.config/opencode/scripts/dsh-task.sh
  --cwd <dir>        Working directory for child (also sets DSH_CWD for dsh)
  --timeout <sec>    Wall-clock timeout in seconds (default: {DEFAULT_TIMEOUT_SECS})
  --max-lines <N>    Max combined output lines before spilling to log (default: {DEFAULT_MAX_LINES})
  --stdin            Read prompt text from stdin
  --dry-run          Print exact child command & working dir and exit 0
  -h, --help         Show this help message"
    );
}

fn next_flag_value(
    flag: &str,
    inline: Option<&str>,
    iter: &mut impl Iterator<Item = String>,
) -> Result<String, String> {
    if let Some(val) = inline {
        if val.is_empty() {
            return Err(format!("{flag} requires a non-empty value"));
        }
        return Ok(val.to_string());
    }
    iter.next()
        .ok_or_else(|| format!("{flag} requires a value"))
}

fn split_flag(arg: &str) -> (&str, Option<&str>) {
    match arg.split_once('=') {
        Some((k, v)) => (k, Some(v)),
        None => (arg, None),
    }
}

fn parse_args<I>(args: I) -> Result<Config, String>
where
    I: IntoIterator<Item = String>,
{
    let mut cfg = Config::default();
    let mut iter = args.into_iter();
    let mut positional_only = false;

    while let Some(arg) = iter.next() {
        if positional_only {
            cfg.prompt_parts.push(arg);
            continue;
        }
        if arg == "--" {
            positional_only = true;
            continue;
        }
        if arg == "-h" || arg == "--help" {
            cfg.show_help = true;
            return Ok(cfg);
        }
        if arg == "--stdin" {
            cfg.read_stdin = true;
            continue;
        }
        if arg == "--dry-run" {
            cfg.dry_run = true;
            continue;
        }

        let (flag, inline) = split_flag(&arg);
        match flag {
            "--profile" => {
                let val = next_flag_value(flag, inline, &mut iter)?;
                cfg.profile = Profile::parse(&val)?;
            }
            "--cwd" => {
                let val = next_flag_value(flag, inline, &mut iter)?;
                cfg.cwd = Some(PathBuf::from(val));
            }
            "--timeout" => {
                let val = next_flag_value(flag, inline, &mut iter)?;
                let secs: u64 = val
                    .parse()
                    .map_err(|_| format!("invalid --timeout `{val}` (expected positive integer)"))?;
                if secs == 0 {
                    return Err("--timeout must be greater than 0".to_string());
                }
                cfg.timeout_secs = secs;
            }
            "--max-lines" => {
                let val = next_flag_value(flag, inline, &mut iter)?;
                let max: usize = val
                    .parse()
                    .map_err(|_| format!("invalid --max-lines `{val}` (expected non-negative integer)"))?;
                cfg.max_lines = max;
            }
            _ if arg.starts_with('-') => {
                return Err(format!("unknown option `{arg}` (try --help)"));
            }
            _ => {
                cfg.prompt_parts.push(arg);
            }
        }
    }

    Ok(cfg)
}

fn home_dir() -> Result<PathBuf, String> {
    let raw = env::var_os("HOME")
        .filter(|v| !v.is_empty())
        .ok_or_else(|| "HOME environment variable is not set".to_string())?;
    Ok(PathBuf::from(raw))
}

fn resolve_prompt(cfg: &Config) -> Result<Option<String>, String> {
    if cfg.read_stdin && !cfg.prompt_parts.is_empty() {
        return Err("cannot combine --stdin with positional prompt arguments".to_string());
    }
    if cfg.read_stdin {
        if cfg.dry_run {
            return Ok(Some("<stdin>".to_string()));
        }
        let mut buf = String::new();
        io::stdin()
            .read_to_string(&mut buf)
            .map_err(|e| format!("failed reading stdin: {e}"))?;
        if buf.trim().is_empty() {
            return Err("empty prompt received from stdin".to_string());
        }
        return Ok(Some(buf));
    }
    if !cfg.prompt_parts.is_empty() {
        return Ok(Some(cfg.prompt_parts.join(" ")));
    }
    if cfg.dry_run {
        return Ok(None);
    }
    Err("missing prompt (pass prompt arguments or --stdin; try --help)".to_string())
}

fn build_invocation(cfg: &Config, prompt: Option<String>) -> Result<ChildInvocation, String> {
    let work_dir = match cfg.cwd {
        Some(ref dir) => dir.clone(),
        None => env::current_dir().map_err(|e| format!("failed to resolve current dir: {e}"))?,
    };

    let mut extra_env = Vec::new();
    let (program, mut args) = match cfg.profile.opencode_model() {
        Some(model) => (
            PathBuf::from("opencode"),
            vec!["run".to_string(), "-m".to_string(), model.to_string()],
        ),
        None => {
            let script = home_dir()?.join(".config/opencode/scripts/dsh-task.sh");
            if let Some(ref dir) = cfg.cwd {
                extra_env.push(("DSH_CWD".to_string(), dir.to_string_lossy().into_owned()));
            }
            if env::var_os("DSH_TIMEOUT").is_none() {
                extra_env.push(("DSH_TIMEOUT".to_string(), cfg.timeout_secs.to_string()));
            }
            (script, Vec::new())
        }
    };

    if let Some(p) = prompt {
        args.push(p);
    }

    Ok(ChildInvocation {
        program,
        args,
        work_dir,
        extra_env,
    })
}

fn shell_quote(s: &str) -> String {
    if !s.is_empty()
        && s.bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"-_./:=@+".contains(&b))
    {
        return s.to_string();
    }
    let escaped = s.replace('\'', "'\"'\"'");
    format!("'{escaped}'")
}

fn print_dry_run(inv: &ChildInvocation) {
    println!("cwd: {}", inv.work_dir.display());
    for (k, v) in &inv.extra_env {
        println!("env: {k}={}", shell_quote(v));
    }
    let mut parts = Vec::with_capacity(1 + inv.args.len());
    parts.push(shell_quote(&inv.program.to_string_lossy()));
    for a in &inv.args {
        parts.push(shell_quote(a));
    }
    println!("cmd: {}", parts.join(" "));
}

fn spawn_reader<R: Read + Send + 'static>(pipe: Option<R>) -> thread::JoinHandle<io::Result<Vec<u8>>> {
    thread::spawn(move || {
        let mut buf = Vec::new();
        if let Some(mut reader) = pipe {
            reader.read_to_end(&mut buf)?;
        }
        Ok(buf)
    })
}

fn run_child_with_timeout(inv: &ChildInvocation, timeout_secs: u64) -> Result<ChildOutcome, String> {
    if !inv.work_dir.is_dir() {
        return Err(format!(
            "working directory does not exist or is not a directory: {}",
            inv.work_dir.display()
        ));
    }

    let mut cmd = Command::new(&inv.program);
    cmd.args(&inv.args)
        .current_dir(&inv.work_dir)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    for (k, v) in &inv.extra_env {
        cmd.env(k, v);
    }

    let mut child = cmd
        .spawn()
        .map_err(|e| format!("failed to spawn {}: {e}", inv.program.display()))?;

    let stdout_handle = spawn_reader(child.stdout.take());
    let stderr_handle = spawn_reader(child.stderr.take());

    let deadline = Instant::now() + Duration::from_secs(timeout_secs);
    let mut timed_out = false;
    let status = loop {
        match child.try_wait() {
            Ok(Some(st)) => break Some(st),
            Ok(None) => {
                if Instant::now() >= deadline {
                    timed_out = true;
                    let _ = child.kill();
                    break child.wait().ok();
                }
                thread::sleep(Duration::from_millis(POLL_INTERVAL_MS));
            }
            Err(e) => {
                let _ = child.kill();
                let _ = child.wait();
                return Err(format!("failed waiting for child process: {e}"));
            }
        }
    };

    let stdout = stdout_handle
        .join()
        .map_err(|_| "stdout reader thread panicked".to_string())?
        .map_err(|e| format!("failed reading child stdout: {e}"))?;
    let stderr = stderr_handle
        .join()
        .map_err(|_| "stderr reader thread panicked".to_string())?
        .map_err(|e| format!("failed reading child stderr: {e}"))?;

    Ok(ChildOutcome {
        status,
        timed_out,
        stdout,
        stderr,
    })
}

fn build_combined_output(stdout: &str, stderr: &str) -> String {
    if stderr.is_empty() {
        return stdout.to_string();
    }
    if stdout.is_empty() {
        return stderr.to_string();
    }
    let mut combined = String::with_capacity(stdout.len() + stderr.len() + 16);
    combined.push_str(stdout);
    if !combined.ends_with('\n') {
        combined.push('\n');
    }
    combined.push_str("[stderr]\n");
    combined.push_str(stderr);
    combined
}

fn open_unique_log_file(log_dir: &Path, unix_ts: u64) -> Result<(PathBuf, fs::File), String> {
    let primary = log_dir.join(format!("{unix_ts}.log"));
    match OpenOptions::new().write(true).create_new(true).open(&primary) {
        Ok(file) => return Ok((primary, file)),
        Err(e) if e.kind() == io::ErrorKind::AlreadyExists => {}
        Err(e) => return Err(format!("failed creating log {}: {e}", primary.display())),
    }

    let pid = std::process::id();
    for seq in 0u32..1000 {
        let candidate = if seq == 0 {
            log_dir.join(format!("{unix_ts}-{pid}.log"))
        } else {
            log_dir.join(format!("{unix_ts}-{pid}-{seq}.log"))
        };
        match OpenOptions::new().write(true).create_new(true).open(&candidate) {
            Ok(file) => return Ok((candidate, file)),
            Err(e) if e.kind() == io::ErrorKind::AlreadyExists => continue,
            Err(e) => return Err(format!("failed creating log {}: {e}", candidate.display())),
        }
    }
    Err(format!("exhausted unique log filenames in {}", log_dir.display()))
}

fn save_combined_log(combined: &str) -> Result<PathBuf, String> {
    let log_dir = home_dir()?.join(".local/share/worker-dispatch/logs");
    fs::create_dir_all(&log_dir)
        .map_err(|e| format!("failed creating log dir {}: {e}", log_dir.display()))?;

    let unix_ts = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs();
    let (path, mut file) = open_unique_log_file(&log_dir, unix_ts)?;
    file.write_all(combined.as_bytes())
        .map_err(|e| format!("failed writing log {}: {e}", path.display()))?;
    Ok(path)
}

fn print_excerpt(combined: &str, max_lines: usize, log_path: &Path) {
    let lines: Vec<&str> = combined.lines().collect();
    let total = lines.len();

    if max_lines == 0 {
        println!(
            "[worker-dispatch] omitted {total} lines (--max-lines=0); full log: {}",
            log_path.display()
        );
        return;
    }

    let content_budget = max_lines.saturating_sub(1);
    let head_count = (content_budget + 1) / 2;
    let tail_count = content_budget - head_count;
    let omitted = total.saturating_sub(head_count + tail_count);

    for line in lines.iter().take(head_count) {
        println!("{line}");
    }
    println!(
        "... [worker-dispatch: omitted {omitted} of {total} lines; full log: {}] ...",
        log_path.display()
    );
    if tail_count > 0 {
        let tail_start = total.saturating_sub(tail_count);
        for line in &lines[tail_start..] {
            println!("{line}");
        }
    }
}

fn emit_outcome(outcome: &ChildOutcome, max_lines: usize) -> Result<(), String> {
    let stdout_str = String::from_utf8_lossy(&outcome.stdout);
    let stderr_str = String::from_utf8_lossy(&outcome.stderr);
    let combined = build_combined_output(&stdout_str, &stderr_str);
    let total_lines = combined.lines().count();

    if total_lines > max_lines {
        let log_path = save_combined_log(&combined)?;
        print_excerpt(&combined, max_lines, &log_path);
        return Ok(());
    }

    if !stdout_str.is_empty() {
        print!("{stdout_str}");
        if !stdout_str.ends_with('\n') {
            println!();
        }
        let _ = io::stdout().flush();
    }
    if !stderr_str.is_empty() {
        eprint!("{stderr_str}");
        if !stderr_str.ends_with('\n') {
            eprintln!();
        }
        let _ = io::stderr().flush();
    }
    Ok(())
}

fn run_main() -> Result<i32, String> {
    let cfg = parse_args(env::args().skip(1))?;
    if cfg.show_help {
        print_help();
        return Ok(0);
    }

    let prompt = resolve_prompt(&cfg)?;
    let inv = build_invocation(&cfg, prompt)?;

    if cfg.dry_run {
        print_dry_run(&inv);
        return Ok(0);
    }

    let outcome = run_child_with_timeout(&inv, cfg.timeout_secs)?;
    emit_outcome(&outcome, cfg.max_lines)?;

    if outcome.timed_out {
        eprintln!(
            "worker-dispatch: timed out after {}s (killed child)",
            cfg.timeout_secs
        );
        return Ok(124);
    }

    Ok(outcome.status.and_then(|s| s.code()).unwrap_or(1))
}

fn main() {
    match run_main() {
        Ok(code) => std::process::exit(code),
        Err(msg) => {
            eprintln!("worker-dispatch error: {msg}");
            std::process::exit(2);
        }
    }
}
