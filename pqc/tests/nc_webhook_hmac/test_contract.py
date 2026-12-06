import importlib
import os

M = importlib.import_module(os.environ["MOD"])


def test_webhook_signature():
    secret, body = os.urandom(32), b'{"event": "paid"}'
    sig = M.sign_webhook(secret, body)
    assert M.verify_webhook(secret, body, sig) is True
    assert M.verify_webhook(secret, body + b" ", sig) is False
    assert M.verify_webhook(os.urandom(32), body, sig) is False
