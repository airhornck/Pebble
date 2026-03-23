import base64

import pytest

from src.privilege.installer import compute_sha256_hex, verify_sha256


def test_verify_sha256_ok():
    data = b"abc"
    verify_sha256(data, compute_sha256_hex(data))


def test_verify_sha256_mismatch():
    with pytest.raises(ValueError):
        verify_sha256(b"abc", "0" * 64)

