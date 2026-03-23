# Skill Security Gateway (SSG): All skill code must pass here before execution.
# 1. AST: block eval, exec, import of dangerous modules, os.system-style calls.
# 2. Secret scanner: reject hardcoded credentials.
# 3. Signature verifier: optional Ed25519/GPG check (Phase 2: Ed25519 placeholder).

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import List, Optional, Tuple

# Dangerous builtins and call names that must not appear in skill source.
FORBIDDEN_CALL_NAMES = frozenset({"eval", "exec", "compile", "__import__", "open"})
# Modules that must not be imported directly; loader will inject SafeContext mocks.
FORBIDDEN_IMPORT_MODULES = frozenset({"os", "subprocess", "sys", "socket", "requests"})
# Patterns that suggest hardcoded secrets (high recall; may have false positives).
SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|apikey)\s*=\s*['\"][^'\"]+['\"]"),
    re.compile(r"(?i)(secret|password|passwd|token)\s*=\s*['\"][^'\"]{8,}['\"]"),
    re.compile(r"(?i)['\"](sk-[a-zA-Z0-9]{20,})['\"]"),  # OpenAI-style
    re.compile(r"(?i)(bearer)\s+[a-zA-Z0-9_\-\.]+"),
]


class SSGRejection(Exception):
    """Raised when skill source fails SSG checks."""

    def __init__(self, message: str, kind: str = "ssg") -> None:
        self.kind = kind
        super().__init__(message)


def _collect_calls(node: ast.AST) -> List[Tuple[int, str]]:
    """Collect (line, name) for Call nodes where func is Name(id) or Attribute."""
    out: List[Tuple[int, str]] = []

    class Visitor(ast.NodeVisitor):
        def visit_Call(self, n: ast.Call) -> None:
            name: Optional[str] = None
            if isinstance(n.func, ast.Name):
                name = n.func.id
            elif isinstance(n.func, ast.Attribute):
                # e.g. os.system -> "os.system"
                try:
                    buf: List[str] = []
                    cur: ast.AST = n.func
                    while isinstance(cur, ast.Attribute):
                        buf.append(cur.attr)
                        cur = cur.value
                    if isinstance(cur, ast.Name):
                        buf.append(cur.id)
                        name = ".".join(reversed(buf))
                except Exception:
                    pass
            if name:
                out.append((n.lineno or 0, name))
            self.generic_visit(n)

    Visitor().visit(node)
    return out


def _collect_imports(node: ast.AST) -> List[Tuple[int, str]]:
    """Collect (line, module_or_name) for Import and ImportFrom."""
    out: List[Tuple[int, str]] = []

    class Visitor(ast.NodeVisitor):
        def visit_Import(self, n: ast.Import) -> None:
            for alias in n.names:
                out.append((n.lineno or 0, alias.name.split(".")[0]))
            self.generic_visit(n)

        def visit_ImportFrom(self, n: ast.ImportFrom) -> None:
            if n.module:
                top = n.module.split(".")[0]
                out.append((n.lineno or 0, top))
            self.generic_visit(n)

    Visitor().visit(node)
    return out


def ast_analyze(source: str, path: Optional[str] = None) -> None:
    """
    Parse source and reject if dangerous constructs found.
    Raises SSGRejection if eval, exec, forbidden imports, or os.system-style calls.
    """
    try:
        tree = ast.parse(source, filename=path or "<string>")
    except SyntaxError as e:
        raise SSGRejection(f"Syntax error: {e}", kind="ast") from e

    # Forbidden call names (eval, exec, etc.)
    for line, name in _collect_calls(tree):
        base = name.split(".")[-1] if "." in name else name
        if base in FORBIDDEN_CALL_NAMES:
            raise SSGRejection(f"Forbidden call at line {line}: {name}", kind="ast")
        if name in ("os.system", "os.popen", "os.spawnl", "os.spawnle", "os.spawnv", "os.spawnve"):
            raise SSGRejection(f"Forbidden call at line {line}: {name}", kind="ast")

    # Forbidden direct imports (loader will inject safe mocks instead)
    for line, mod in _collect_imports(tree):
        if mod in FORBIDDEN_IMPORT_MODULES:
            raise SSGRejection(f"Forbidden import at line {line}: {mod}", kind="ast")


def secret_scan(source: str, path: Optional[str] = None) -> List[Tuple[int, str]]:
    """
    Scan for likely hardcoded credentials. Returns list of (line_no, matched_snippet).
    Does not raise; caller may enforce zero matches when require_no_secrets=True.
    """
    hits: List[Tuple[int, str]] = []
    for i, line in enumerate(source.splitlines(), start=1):
        for pat in SECRET_PATTERNS:
            m = pat.search(line)
            if m:
                hits.append((i, line.strip()[:80]))
                break
    return hits


def signature_verify(
    content: bytes,
    signature_path: Optional[Path] = None,
    public_key_pem: Optional[bytes] = None,
) -> bool:
    """
    Verify digital signature of skill content.
    Phase 2: if signature_path or public_key_pem not provided, returns True (no verification).
    When require_signature is True, caller should pass key and expect a .sig file.
    """
    if not signature_path and not public_key_pem:
        return True
    # Placeholder: load .sig and public key, verify (Ed25519). Phase 2 stub.
    if signature_path and signature_path.exists() and public_key_pem:
        try:
            from cryptography.hazmat.primitives import serialization
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
            sig = signature_path.read_bytes()
            key = serialization.load_pem_public_key(public_key_pem)
            if isinstance(key, Ed25519PublicKey):
                key.verify(sig, content)
                return True
        except Exception:
            return False
    return False


def run_ssg(
    source: str,
    path: Optional[str] = None,
    require_no_secrets: bool = True,
    signature_path: Optional[Path] = None,
    public_key_pem: Optional[bytes] = None,
    require_signature: bool = False,
) -> None:
    """
    Run full SSG pipeline: AST check, secret scan, optional signature verification.
    Raises SSGRejection on any failure.
    """
    ast_analyze(source, path=path)

    if require_no_secrets:
        hits = secret_scan(source, path=path)
        if hits:
            line, snippet = hits[0]
            raise SSGRejection(
                f"Possible hardcoded secret at line {line}: {snippet!r}",
                kind="secret",
            )

    if require_signature:
        content = source.encode("utf-8")
        if not signature_verify(content, signature_path=signature_path, public_key_pem=public_key_pem):
            raise SSGRejection("Invalid or missing signature", kind="signature")
