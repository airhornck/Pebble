# ExecutorFactory: routes to SandboxedExecutor (Phase 2) or EscalatorClient (Phase 3).
# SandboxedExecutor: restricted subprocess wrapper for normal tasks (no real os/socket).

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional, Union

# Default timeout for sandboxed runs (seconds).
DEFAULT_TIMEOUT = 60


@dataclass
class ExecResult:
    """Structured result from an executed command."""

    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False


class SandboxedExecutor:
    """
    Restricted subprocess execution. Used by SafeContext mocks so skills never
    touch real os/system; all execution goes through this wrapper with timeout.
    """

    def __init__(
        self,
        timeout: int = DEFAULT_TIMEOUT,
        allowed_cwd: Optional[Path] = None,
    ) -> None:
        self.timeout = timeout
        self.allowed_cwd = allowed_cwd

    def run(
        self,
        args: Union[str, List[str]],
        *,
        cwd: Optional[Path] = None,
        env: Optional[dict] = None,
        input_text: Optional[str] = None,
    ) -> ExecResult:
        """Run command; return ExecResult. No shell. str is split into list (no shell parsing)."""
        if isinstance(args, str):
            args = args.split()
        if not args:
            return ExecResult(returncode=-1, stdout="", stderr="empty command", timed_out=False)
        cwd = cwd or self.allowed_cwd
        try:
            r = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                cwd=cwd,
                env=env,
                input=input_text,
                shell=False,
            )
            return ExecResult(
                returncode=r.returncode,
                stdout=r.stdout or "",
                stderr=r.stderr or "",
                timed_out=False,
            )
        except subprocess.TimeoutExpired:
            return ExecResult(returncode=-1, stdout="", stderr="", timed_out=True)


class ExecutorFactory:
    """
    Routes execution: low risk -> SandboxedExecutor; high risk (requires_root) -> EscalatorClient (Phase 3).
    Phase 2: all calls go to SandboxedExecutor.
    """

    def __init__(
        self,
        sandbox: Optional[SandboxedExecutor] = None,
        escalator: Optional[Any] = None,
    ) -> None:
        self._sandbox = sandbox or SandboxedExecutor()
        # EscalatorClient-like object with .run(...) -> ExecResult; injected by privilege layer.
        self._escalator = escalator

    def execute(
        self,
        args: Union[str, List[str]],
        *,
        requires_root: bool = False,
        cwd: Optional[Path] = None,
        env: Optional[dict] = None,
        input_text: Optional[str] = None,
    ) -> ExecResult:
        if requires_root and self._escalator is not None:
            return self._escalator.run(
                args,
                cwd=cwd,
                env=env,
                input_text=input_text,
                requires_root=True,
            )
        return self._sandbox.run(args, cwd=cwd, env=env, input_text=input_text)
