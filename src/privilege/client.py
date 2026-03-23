from __future__ import annotations

"""
Phase 3: Python IPC client for pebble-escalate.
Spawn binary, send signed JSON envelope, handle timeout, return ExecResult.

Security model:
- All high-risk (requires_root=True) commands go through this client.
- The Rust binary enforces one-shot execution and returns structured JSON only.
"""

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from src.sandbox.executor import ExecResult

# Default path to compiled binary (build with: cargo build --release)
DEFAULT_ESCALATE_BIN = Path(__file__).resolve().parent / "bin" / "pebble-escalate"

_FRIENDLY_ERRORS: dict[str, str] = {
    "UAC_CANCELLED": "你已取消 Windows UAC 提权请求，本次操作未执行。",
    "UAC_LAUNCH_FAILED": "Windows UAC 提权启动失败，请检查系统策略/杀毒拦截/可执行文件路径。",
    "ELEVATED_PROCESS_NO_OUTPUT": "提权进程未返回结果（可能被安全软件拦截或启动失败）。",
    "ELEVATION_REQUIRED": "需要管理员权限（将自动触发 UAC；若仍失败请以管理员方式运行）。",
}


def _humanize_stderr(stderr: str) -> str:
    s = (stderr or "").strip()
    if not s:
        return s
    if s in _FRIENDLY_ERRORS:
        return _FRIENDLY_ERRORS[s]
    if s.startswith("UAC_LAUNCH_FAILED("):
        # Keep numeric code but provide guidance.
        return f"{_FRIENDLY_ERRORS['UAC_LAUNCH_FAILED']} 细节：{s}"
    return s


class EscalatorClient:
    """
    Thin IPC wrapper around pebble-escalate.

    The protocol:
    - stdin: JSON envelope {"payload": {...}, "signature": null}
      where payload has fields: cmd, args, cwd, env, input, requires_root.
    - stdout: JSON ExecResult {returncode, stdout, stderr, timed_out}.
    """

    def __init__(
        self,
        *,
        bin_path: Path | str = DEFAULT_ESCALATE_BIN,
        timeout: int = 120,
    ) -> None:
        self.bin_path = Path(bin_path)
        self.timeout = timeout

    def _build_envelope(
        self,
        args: Union[str, List[str]],
        *,
        cwd: Optional[Path],
        env: Optional[Dict[str, str]],
        input_text: Optional[str],
        requires_root: bool,
    ) -> Dict[str, Any]:
        if isinstance(args, str):
            parts = args.split()
        else:
            parts = list(args)
        if not parts:
            raise ValueError("EscalatorClient: empty args")
        cmd, *rest = parts
        payload = {
            "cmd": cmd,
            "args": rest,
            "cwd": str(cwd) if cwd else None,
            "env": env or None,
            "input": input_text,
            "requires_root": bool(requires_root),
        }
        return {"payload": payload, "signature": None}

    def run(
        self,
        args: Union[str, List[str]],
        *,
        cwd: Optional[Path] = None,
        env: Optional[Dict[str, str]] = None,
        input_text: Optional[str] = None,
        requires_root: bool = True,
    ) -> ExecResult:
        """
        Execute a command via pebble-escalate; always treated as privileged path.
        Returns ExecResult; any protocol error is mapped to non-zero returncode.
        """
        envelope = self._build_envelope(
            args, cwd=cwd, env=env, input_text=input_text, requires_root=requires_root
        )
        data = json.dumps(envelope)

        try:
            proc = subprocess.run(
                [str(self.bin_path)],
                input=data,
                text=True,
                capture_output=True,
                timeout=self.timeout,
            )
        except FileNotFoundError as exc:
            return ExecResult(
                returncode=-1,
                stdout="",
                stderr=f"pebble-escalate not found: {exc}",
                timed_out=False,
            )
        except subprocess.TimeoutExpired:
            return ExecResult(
                returncode=-1,
                stdout="",
                stderr="pebble-escalate timed out",
                timed_out=True,
            )

        # Binary should return JSON ExecResult on stdout; fall back to stderr text.
        if proc.stdout.strip():
            try:
                obj = json.loads(proc.stdout)
                return ExecResult(
                    returncode=int(obj.get("returncode", proc.returncode)),
                    stdout=str(obj.get("stdout", "")),
                    stderr=_humanize_stderr(str(obj.get("stderr", ""))),
                    timed_out=bool(obj.get("timed_out", False)),
                )
            except Exception:
                # Fall through and treat as plain text.
                pass

        return ExecResult(
            returncode=proc.returncode,
            stdout=proc.stdout or "",
            stderr=_humanize_stderr(proc.stderr or ""),
            timed_out=False,
        )

