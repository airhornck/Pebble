import base64
import io
import zipfile
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from src.skills.hub.clawhub import install_skill_zip


def _make_zip_with_skill_md(*, top_folder: bool) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        if top_folder:
            z.writestr("myskill/SKILL.md", "---\nname: myskill\n---\nhello\n")
        else:
            z.writestr("SKILL.md", "---\nname: myskill\n---\nhello\n")
    return buf.getvalue()


def test_install_requires_signature(tmp_path: Path):
    zip_bytes = _make_zip_with_skill_md(top_folder=False)
    with pytest.raises(Exception):
        install_skill_zip(
            slug="myskill",
            zip_bytes=zip_bytes,
            dest_skills_repo=tmp_path,
            sig_b64="",
            public_key_pem=b"",
        )


def test_install_extracts_and_normalizes_single_root(tmp_path: Path):
    zip_bytes = _make_zip_with_skill_md(top_folder=True)

    sk = Ed25519PrivateKey.generate()
    pub_pem = sk.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    sig = sk.sign(zip_bytes)
    sig_b64 = base64.b64encode(sig).decode("ascii")

    out = install_skill_zip(
        slug="myskill",
        zip_bytes=zip_bytes,
        dest_skills_repo=tmp_path,
        sig_b64=sig_b64,
        public_key_pem=pub_pem,
    )

    assert out.exists()
    assert (out / "SKILL.md").exists()

