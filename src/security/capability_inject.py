# Dependency Hijacking: inject SafeContext mocks so skills never get real os/subprocess.
# The actual mocks are built in sandbox.context; this module is the security hook point.

from __future__ import annotations

from src.sandbox.context import build_safe_context
from src.sandbox.executor import ExecutorFactory  # noqa: F401

__all__ = ["build_safe_context", "ExecutorFactory"]
