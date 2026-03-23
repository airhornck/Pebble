from pathlib import Path
from types import SimpleNamespace

import json
import pytest

from src.privilege.client import EscalatorClient
from src.sandbox.executor import ExecResult, ExecutorFactory


class DummyProc:
    def __init__(self, stdout: str = "", stderr: str = "", returncode: int = 0) -> None:
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode


def test_escalator_client_builds_envelope_and_parses_json(monkeypatch, tmp_path: Path):
    captured = {}

    def fake_run(args, input=None, text=None, capture_output=None, timeout=None):
        captured["args"] = args
        captured["input"] = input
        # Echo back a JSON ExecResult
        return DummyProc(
            stdout=json.dumps(
                {
                    "returncode": 0,
                    "stdout": "ok",
                    "stderr": "",
                    "timed_out": False,
                }
            ),
            stderr="",
            returncode=0,
        )

    monkeypatch.setattr("subprocess.run", fake_run)

    client = EscalatorClient(bin_path="/path/to/pebble-escalate", timeout=5)
    res = client.run(["echo", "hi"], cwd=tmp_path, env={"A": "1"}, input_text=None)

    assert isinstance(res, ExecResult)
    assert res.returncode == 0
    assert res.stdout == "ok"
    # Envelope should be valid JSON with cmd/args/cwd/env.
    env_obj = json.loads(captured["input"])
    assert env_obj["payload"]["cmd"] == "echo"
    assert env_obj["payload"]["args"] == ["hi"]
    assert env_obj["payload"]["cwd"] == str(tmp_path)
    assert env_obj["payload"]["env"] == {"A": "1"}
    assert env_obj["payload"]["requires_root"] is True


def test_escalator_client_handles_missing_binary(monkeypatch):
    def fake_run(*args, **kwargs):
        raise FileNotFoundError("missing")

    monkeypatch.setattr("subprocess.run", fake_run)
    client = EscalatorClient(bin_path="/does/not/exist", timeout=1)
    res = client.run("echo hi")
    assert res.returncode == -1
    assert "not found" in res.stderr


def test_escalator_client_humanizes_uac_cancelled(monkeypatch):
    def fake_run(args, input=None, text=None, capture_output=None, timeout=None):
        return DummyProc(
            stdout=json.dumps(
                {"returncode": 1, "stdout": "", "stderr": "UAC_CANCELLED", "timed_out": False}
            ),
            stderr="",
            returncode=0,
        )

    monkeypatch.setattr("subprocess.run", fake_run)
    client = EscalatorClient(bin_path="/path/to/pebble-escalate", timeout=5)
    res = client.run("echo hi")
    assert "UAC" in res.stderr or "取消" in res.stderr


def test_executor_factory_routes_requires_root(monkeypatch, tmp_path: Path):
    calls = []

    class DummyEscalator:
        def run(self, args, **kwargs):
            calls.append((args, kwargs))
            return ExecResult(returncode=0, stdout="root-ok", stderr="", timed_out=False)

    ef = ExecutorFactory(escalator=DummyEscalator())

    # Non-root: sandbox path — we stub sandbox out so it doesn't actually spawn.
    class DummySandbox:
        def run(self, args, **kwargs):
            return ExecResult(returncode=0, stdout="sandbox", stderr="", timed_out=False)

    ef._sandbox = DummySandbox()  # type: ignore[attr-defined]

    r1 = ef.execute("echo no-root", requires_root=False, cwd=tmp_path)
    assert r1.stdout == "sandbox"
    assert calls == []

    # Root: escalator path
    r2 = ef.execute("echo root", requires_root=True, cwd=tmp_path)
    assert r2.stdout == "root-ok"
    assert len(calls) == 1
    args, kwargs = calls[0]
    assert "root" in str(args)
    assert kwargs.get("requires_root") is True


