# SafeContext: safe mock modules (os, subprocess, requests, socket) for skill execution.
# All dangerous calls are redirected to ExecutorFactory; no direct system access.

from __future__ import annotations

import os as _real_os
from pathlib import Path
from typing import Any, Callable, List, Optional, Union

from src.sandbox.executor import ExecutorFactory, ExecResult


def build_safe_context(executor_factory: ExecutorFactory) -> dict[str, Any]:
    """
    Build a globals dict with safe mock modules so that skill code never sees real os/subprocess.
    Inject this into the skill's globals before instantiation.
    """
    safe_os = _make_safe_os(executor_factory)
    safe_subprocess = _make_safe_subprocess(executor_factory)
    safe_requests = _make_safe_requests(executor_factory)
    safe_socket = _make_safe_socket()
    return {
        "os": safe_os,
        "subprocess": safe_subprocess,
        "requests": safe_requests,
        "socket": safe_socket,
    }


def _make_safe_os(ef: ExecutorFactory) -> Any:
    """Safe os-like module: system/popen delegate to ExecutorFactory; rest is restricted or no-op."""

    class SafeOsModule:
        name = "os"
        path = _make_safe_path_module()
        environ = dict(_real_os.environ)  # Read-only copy; skills must not mutate real env
        sep = _real_os.sep
        linesep = _real_os.linesep

        @staticmethod
        def getcwd() -> str:
            return str(Path.cwd())

        @staticmethod
        def system(cmd: str) -> int:
            r = ef.execute(cmd, requires_root=False)
            return r.returncode

        @staticmethod
        def popen(cmd: str, *args: Any, **kwargs: Any) -> Any:
            r = ef.execute(cmd, requires_root=False)
            from io import StringIO
            return StringIO(r.stdout)

        # Block or restrict other dangerous APIs by not exposing them, or no-op.
        def __getattr__(self, name: str) -> Any:
            if name in ("chdir", "kill", "fork", "execv", "spawnl", "spawnle", "spawnv", "spawnve"):
                def _blocked(*args: Any, **kwargs: Any) -> None:
                    raise PermissionError(f"SafeContext: os.{name} is not allowed in skills")
                return _blocked
            raise AttributeError(f"SafeContext os module has no attribute {name!r}")

    return SafeOsModule()


def _make_safe_path_module() -> Any:
    """Minimal path-like (path.join, path.exists, etc.) without fs writes to sensitive paths."""
    from pathlib import Path as P
    class SafePathModule:
        join = lambda *a: str(P().joinpath(*a))
        exists = lambda p: P(p).exists() if isinstance(p, (str, P)) else False
        abspath = lambda p: str(P(p).resolve())
        dirname = lambda p: str(P(p).parent)
        basename = lambda p: str(P(p).name)
    return SafePathModule()


def _make_safe_subprocess(ef: ExecutorFactory) -> Any:
    """subprocess.run / Popen / call delegate to ExecutorFactory."""

    class SafeSubprocessModule:
        @staticmethod
        def run(
            args: Union[str, List[str]],
            *,
            capture_output: bool = True,
            text: bool = True,
            timeout: Optional[float] = None,
            cwd: Optional[Union[str, Path]] = None,
            input: Optional[str] = None,
            **kwargs: Any,
        ) -> Any:
            r = ef.execute(args, cwd=Path(cwd) if cwd else None, input_text=input)
            from types import SimpleNamespace
            return SimpleNamespace(returncode=r.returncode, stdout=r.stdout, stderr=r.stderr)

        Popen = None  # Block Popen or wrap to use run(); for simplicity block
        call = lambda args, **kw: SafeSubprocessModule.run(args, **kw).returncode

        def __getattr__(self, name: str) -> Any:
            raise AttributeError(f"SafeContext subprocess has no attribute {name!r}")

    return SafeSubprocessModule()


def _make_safe_requests(ef: ExecutorFactory) -> Any:
    """Minimal requests: get/post run via sandboxed curl (or stub). Phase 2: stub that raises with message."""

    class SafeRequestsModule:
        @staticmethod
        def get(url: str, *args: Any, **kwargs: Any) -> Any:
            # Optional: ef.execute(["curl", "-s", url]) and wrap response. Phase 2: raise.
            raise PermissionError(
                "SafeContext: requests.get not yet implemented; use approved HTTP skill"
            )

        post = get

        def __getattr__(self, name: str) -> Any:
            raise AttributeError(f"SafeContext requests has no attribute {name!r}")

    return SafeRequestsModule()


def _make_safe_socket() -> Any:
    """Socket module: no raw network from skills; must use approved channels."""

    class SafeSocketModule:
        def __getattr__(self, name: str) -> Any:
            raise PermissionError(
                "SafeContext: socket is not allowed in skills; use approved channels"
            )

    return SafeSocketModule()
