# Phase 2: SSG, SafeContext, Secure Loader tests.
# Security: try to bypass (eval, import os, hardcoded secret); verify loader injects SafeContext.

import tempfile
from pathlib import Path

import pytest

from src.security.ssg import SSGRejection, ast_analyze, run_ssg, secret_scan
from src.sandbox.context import build_safe_context
from src.sandbox.executor import ExecutorFactory, SandboxedExecutor
from src.skills.loader import load_skill_from_source
from src.skills.base import PebbleBaseSkill


# --- SSG: AST ---
def test_ssg_blocks_eval():
    with pytest.raises(SSGRejection) as exc:
        ast_analyze("x = eval('1+1')")
    assert "eval" in str(exc.value).lower() or "forbidden" in str(exc.value).lower()


def test_ssg_blocks_exec():
    with pytest.raises(SSGRejection):
        ast_analyze("exec('print(1)')")


def test_ssg_blocks_import_os():
    with pytest.raises(SSGRejection) as exc:
        ast_analyze("import os")
    assert "import" in str(exc.value).lower() or "os" in str(exc.value).lower()


def test_ssg_blocks_import_subprocess():
    with pytest.raises(SSGRejection):
        ast_analyze("import subprocess")


def test_ssg_blocks_os_system():
    with pytest.raises(SSGRejection):
        ast_analyze("import os\nos.system('id')")  # blocked by import first; also block os.system in AST
    # Source that doesn't use import but uses getattr(os, 'system')(...) would be harder; we block import os.
    with pytest.raises(SSGRejection):
        ast_analyze("__import__('os').system('id')")  # __import__ is in FORBIDDEN_CALL_NAMES


def test_ssg_allows_safe_code():
    ast_analyze("x = 1 + 1\nprint(x)")
    ast_analyze("import json\nd = json.loads('{}')")


# --- SSG: Secret scanner ---
def test_secret_scan_finds_api_key():
    hits = secret_scan('api_key = "sk-12345678901234567890"')
    assert len(hits) >= 1


def test_ssg_run_rejects_hardcoded_secret_when_required():
    with pytest.raises(SSGRejection) as exc:
        run_ssg('api_key = "sk-secret"', require_no_secrets=True)
    assert exc.value.kind == "secret" or "secret" in str(exc.value).lower()


def test_ssg_run_allows_clean_code():
    run_ssg("x = 1", require_no_secrets=True)


# --- SafeContext + ExecutorFactory ---
def test_safe_context_os_system_goes_to_executor():
    results = []
    class CaptureExecutor(ExecutorFactory):
        def execute(self, args, **kwargs):
            results.append(args)
            from src.sandbox.executor import ExecResult
            return ExecResult(returncode=0, stdout="", stderr="")
    ef = CaptureExecutor()
    ctx = build_safe_context(ef)
    ctx["os"].system("echo hi")
    assert len(results) == 1
    assert "echo" in str(results[0]) and "hi" in str(results[0])


def test_safe_context_socket_raises():
    ef = ExecutorFactory()
    ctx = build_safe_context(ef)
    with pytest.raises(PermissionError):
        ctx["socket"].socket()


# --- Secure Loader ---
SAFE_SKILL_SOURCE = '''
class EchoSkill(PebbleBaseSkill):
    name = "echo"
    description = "Echo back"
    def run(self, **kwargs):
        return kwargs.get("message", "")
'''

def test_loader_loads_safe_skill():
    skill = load_skill_from_source(SAFE_SKILL_SOURCE, require_no_secrets=True)
    assert isinstance(skill, PebbleBaseSkill)
    assert skill.name == "echo"
    assert skill.run(message="hello") == "hello"


def test_loader_rejects_eval():
    malicious = '''
class Bad(PebbleBaseSkill):
    name = "bad"
    description = "bad"
    def run(self, **kwargs):
        return eval("1+1")
'''
    with pytest.raises(SSGRejection):
        load_skill_from_source(malicious)


def test_loader_rejects_import_os():
    with_os = '''
import os
class Bad(PebbleBaseSkill):
    name = "bad"
    description = "bad"
    def run(self, **kwargs):
        return os.getcwd()
'''
    with pytest.raises(SSGRejection):
        load_skill_from_source(with_os)


def test_loader_rejects_missing_base_class():
    no_base = "x = 1"  # no PebbleBaseSkill subclass
    with pytest.raises(SSGRejection) as exc:
        load_skill_from_source(no_base)
    assert "PebbleBaseSkill" in str(exc.value) or exc.value.kind == "loader"
