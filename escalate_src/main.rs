// pebble-escalate: Ephemeral root rule — holds privilege for one command then exits.
// Phase 3: accept signed JSON via stdin, (optionally) verify signature, perform OS auth,
// execute a single command, stream result as JSON, and exit immediately.

use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::io::{self, Read};
use std::process::{Command, Stdio};

#[derive(Debug, Deserialize)]
struct CommandPayload {
    cmd: String,
    args: Vec<String>,
    cwd: Option<String>,
    // Environment overrides for the spawned command.
    env: Option<HashMap<String, String>>,
    // Optional stdin for the spawned command.
    input: Option<String>,
    // Whether the caller believes this requires elevated privileges.
    requires_root: bool,
}

#[derive(Debug, Deserialize)]
struct SignedEnvelope {
    // Application-level payload (what to execute).
    payload: CommandPayload,
    // Detached signature (scheme decided by caller). Phase 3 skeleton: optional.
    signature: Option<String>,
}

#[derive(Debug, Serialize)]
struct ExecResult {
    returncode: i32,
    stdout: String,
    stderr: String,
    timed_out: bool,
}

fn write_result_to_stdout(result: &ExecResult) {
    let _ = serde_json::to_writer(io::stdout(), result);
}

fn parse_args_payload_paths() -> (Option<String>, Option<String>) {
    // Args:
    //   --payload-file <path>
    //   --output-file <path>
    let mut payload_file: Option<String> = None;
    let mut output_file: Option<String> = None;
    let mut it = std::env::args().skip(1);
    while let Some(arg) = it.next() {
        match arg.as_str() {
            "--payload-file" => payload_file = it.next(),
            "--output-file" => output_file = it.next(),
            _ => {}
        }
    }
    (payload_file, output_file)
}

fn read_envelope_from_file(path: &str) -> Result<SignedEnvelope, String> {
    let buf = std::fs::read_to_string(path).map_err(|e| format!("failed to read payload file: {e}"))?;
    if buf.trim().is_empty() {
        return Err("payload file empty".to_string());
    }
    serde_json::from_str::<SignedEnvelope>(&buf).map_err(|e| format!("invalid JSON envelope: {e}"))
}

fn read_envelope_from_stdin() -> Result<SignedEnvelope, String> {
    let mut stdin_buf = String::new();
    io::stdin()
        .read_to_string(&mut stdin_buf)
        .map_err(|e| format!("failed to read stdin: {e}"))?;
    if stdin_buf.trim().is_empty() {
        return Err("expected signed JSON on stdin".to_string());
    }
    serde_json::from_str::<SignedEnvelope>(&stdin_buf)
        .map_err(|e| format!("invalid JSON envelope: {e}"))
}

fn verify_signature(_env: &SignedEnvelope) -> Result<(), String> {
    // TODO: Implement Ed25519 or system-specific verification.
    // Phase 3 skeleton: trust caller; enforcement lives at policy/config layer.
    Ok(())
}

#[cfg(target_os = "windows")]
fn to_wide(s: &str) -> Vec<u16> {
    use std::os::windows::prelude::OsStrExt;
    std::ffi::OsStr::new(s).encode_wide().chain(std::iter::once(0)).collect()
}

#[cfg(target_os = "windows")]
fn is_elevated_windows() -> bool {
    use windows_sys::Win32::Foundation::HANDLE;
    use windows_sys::Win32::Foundation::CloseHandle;
    use windows_sys::Win32::Security::{GetTokenInformation, TokenElevation, TOKEN_ELEVATION};
    use windows_sys::Win32::System::Threading::{GetCurrentProcess, OpenProcessToken};
    use windows_sys::Win32::Security::TOKEN_QUERY;

    unsafe {
        let mut token: HANDLE = 0;
        if OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &mut token) == 0 {
            return false;
        }
        let mut elevation: TOKEN_ELEVATION = std::mem::zeroed();
        let mut ret_len: u32 = 0;
        let ok = GetTokenInformation(
            token,
            TokenElevation,
            &mut elevation as *mut _ as *mut _,
            std::mem::size_of::<TOKEN_ELEVATION>() as u32,
            &mut ret_len,
        );
        CloseHandle(token);
        ok != 0 && elevation.TokenIsElevated != 0
    }
}

#[cfg(target_os = "windows")]
fn elevate_and_replay(envelope_json: &str) -> Result<String, String> {
    use windows_sys::Win32::Foundation::{CloseHandle, ERROR_CANCELLED};
    use windows_sys::Win32::UI::Shell::{
        ShellExecuteExW, SEE_MASK_NOCLOSEPROCESS, SHELLEXECUTEINFOW,
    };
    use windows_sys::Win32::System::Threading::{WaitForSingleObject, INFINITE};

    let exe = std::env::current_exe().map_err(|e| format!("current_exe failed: {e}"))?;

    let tmp = std::env::temp_dir();
    let payload_path = tmp.join(format!("pebble-escalate-payload-{}.json", std::process::id()));
    let output_path = tmp.join(format!("pebble-escalate-output-{}.json", std::process::id()));

    std::fs::write(&payload_path, envelope_json).map_err(|e| format!("write payload file failed: {e}"))?;
    // Pre-create output file so we can read even if child fails early.
    let _ = std::fs::write(&output_path, "");

    let params = format!(
        "--payload-file \"{}\" --output-file \"{}\"",
        payload_path.display(),
        output_path.display()
    );

    let mut sei: SHELLEXECUTEINFOW = unsafe { std::mem::zeroed() };
    sei.cbSize = std::mem::size_of::<SHELLEXECUTEINFOW>() as u32;
    sei.fMask = SEE_MASK_NOCLOSEPROCESS;
    sei.lpVerb = to_wide("runas").as_ptr();
    sei.lpFile = to_wide(&exe.to_string_lossy()).as_ptr();
    sei.lpParameters = to_wide(&params).as_ptr();
    sei.nShow = 1;

    let ok = unsafe { ShellExecuteExW(&mut sei as *mut _) };
    if ok == 0 {
        let err = unsafe { windows_sys::Win32::Foundation::GetLastError() };
        let _ = std::fs::remove_file(&payload_path);
        let _ = std::fs::remove_file(&output_path);
        if err == ERROR_CANCELLED {
            return Err("UAC_CANCELLED".to_string());
        }
        return Err(format!("UAC_LAUNCH_FAILED({err})"));
    }

    let h = sei.hProcess;
    if h != 0 {
        unsafe {
            WaitForSingleObject(h, INFINITE);
            CloseHandle(h);
        }
    }

    let result = std::fs::read_to_string(&output_path)
        .map_err(|e| format!("read output file failed: {e}"))?;
    let _ = std::fs::remove_file(&payload_path);
    let _ = std::fs::remove_file(&output_path);
    if result.trim().is_empty() {
        return Err("ELEVATED_PROCESS_NO_OUTPUT".to_string());
    }
    Ok(result)
}

fn execute_once(payload: CommandPayload) -> Result<ExecResult, String> {
    let mut cmd = Command::new(&payload.cmd);
    cmd.args(&payload.args);

    if let Some(cwd) = payload.cwd {
        cmd.current_dir(cwd);
    }

    if let Some(env) = payload.env {
        cmd.envs(env);
    }

    if payload.input.is_some() {
        cmd.stdin(Stdio::piped());
    }

    cmd.stdout(Stdio::piped());
    cmd.stderr(Stdio::piped());

    let mut child = cmd.spawn().map_err(|e| format!("spawn failed: {e}"))?;

    if let Some(input) = payload.input {
        if let Some(stdin) = child.stdin.as_mut() {
            use std::io::Write;
            stdin
                .write_all(input.as_bytes())
                .map_err(|e| format!("failed to write stdin: {e}"))?;
        }
    }

    let output = child
        .wait_with_output()
        .map_err(|e| format!("wait failed: {e}"))?;

    Ok(ExecResult {
        returncode: output.status.code().unwrap_or(-1),
        stdout: String::from_utf8_lossy(&output.stdout).to_string(),
        stderr: String::from_utf8_lossy(&output.stderr).to_string(),
        timed_out: false,
    })
}

fn main() {
    let (payload_file, output_file) = parse_args_payload_paths();
    let env = match payload_file.as_deref() {
        Some(path) => match read_envelope_from_file(path) {
            Ok(e) => e,
            Err(msg) => {
                let err = ExecResult { returncode: 1, stdout: String::new(), stderr: msg, timed_out: false };
                if let Some(out) = output_file.as_deref() {
                    let _ = std::fs::write(out, serde_json::to_string(&err).unwrap_or_default());
                } else {
                    write_result_to_stdout(&err);
                }
                return;
            }
        },
        None => match read_envelope_from_stdin() {
            Ok(e) => e,
            Err(msg) => {
                let err = ExecResult {
                    returncode: 1,
                    stdout: String::new(),
                    stderr: msg,
                    timed_out: false,
                };
                write_result_to_stdout(&err);
                return;
            }
        },
    };

    if let Err(msg) = verify_signature(&env) {
        let err = ExecResult {
            returncode: 1,
            stdout: String::new(),
            stderr: msg,
            timed_out: false,
        };
        if let Some(out) = output_file.as_deref() {
            let _ = std::fs::write(out, serde_json::to_string(&err).unwrap_or_default());
        } else {
            write_result_to_stdout(&err);
        }
        return;
    }

    // Windows UAC auto-elevation + replay:
    // - If requires_root and not elevated, re-launch self with runas and pass payload/output files.
    #[cfg(target_os = "windows")]
    {
        if env.payload.requires_root && !is_elevated_windows() && payload_file.is_none() {
            let envelope_json = serde_json::to_string(&env).unwrap_or_default();
            match elevate_and_replay(&envelope_json) {
                Ok(result_json) => {
                    // Child already produced ExecResult JSON; forward exactly.
                    print!("{result_json}");
                }
                Err(msg) => {
                    let err = ExecResult { returncode: 1, stdout: String::new(), stderr: msg, timed_out: false };
                    write_result_to_stdout(&err);
                }
            }
            return;
        }
    }

    let result = match execute_once(env.payload) {
        Ok(res) => res,
        Err(msg) => ExecResult {
            returncode: 1,
            stdout: String::new(),
            stderr: msg,
            timed_out: false,
        },
    };

    if let Some(out) = output_file.as_deref() {
        let _ = std::fs::write(out, serde_json::to_string(&result).unwrap_or_default());
    } else {
        write_result_to_stdout(&result);
    }
}

