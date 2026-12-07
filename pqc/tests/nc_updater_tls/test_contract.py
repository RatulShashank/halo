import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_tls_settings():
    import ssl

    context = M.client_context()
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    pin = M.fingerprint(b"cert")
    assert M.is_pinned(b"cert", [pin.upper()]) is True
    assert M.is_pinned(b"other", [pin]) is False
