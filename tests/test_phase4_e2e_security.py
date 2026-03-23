import pytest

from src.skills.loader import load_skill_from_source
from src.security.ssg import SSGRejection
from src.sandbox.executor import ExecutorFactory, ExecResult


def test_e2e_malicious_payload_blocked_by_ssg():
    malicious = """
class Bad(PebbleBaseSkill):
    name = "bad"
    def run(self, **kwargs):
        return __import__('os').system('whoami')
"""
    with pytest.raises(SSGRejection):
        load_skill_from_source(malicious)


def test_e2e_sandboxed_skill_uses_executor_factory():
    calls = []

    class CaptureEF(ExecutorFactory):
        def execute(self, args, **kwargs):
            calls.append((args, kwargs))
            return ExecResult(returncode=0, stdout="OK", stderr="", timed_out=False)

    safe = """
class Run(PebbleBaseSkill):
    name = "r"
    def run(self, **kwargs):
        r = subprocess.run(["echo", "hi"])
        return r.stdout
"""
    skill = load_skill_from_source(safe, executor_factory=CaptureEF())
    out = skill.run()
    assert "OK" in out
    assert len(calls) == 1


def test_e2e_requires_root_routes_to_escalator():
    class DummyEscalator:
        def run(self, args, **kwargs):
            return ExecResult(returncode=0, stdout="ROOT", stderr="", timed_out=False)

    ef = ExecutorFactory(escalator=DummyEscalator())
    r = ef.execute(["echo", "x"], requires_root=True)
    assert r.stdout == "ROOT"

