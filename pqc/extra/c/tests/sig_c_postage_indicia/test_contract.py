import importlib
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

M = importlib.import_module(os.environ["MOD"])

_OLD_MAGIC = b"PM1RSA"


def _legacy_rsa_indicium(data: bytes) -> tuple[rsa.RSAPublicKey, bytes]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    signature = private_key.sign(
        data,
        padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH),
        hashes.SHA256(),
    )
    indicium = _OLD_MAGIC + len(signature).to_bytes(2, "big") + signature + data
    return private_key.public_key(), indicium


def test_new_meter_indicium_round_trip():
    priv, pub = M.commission_meter()
    data = b"meter 4412|value 0.68|date 2026-12-07"
    indicium = M.print_indicium(priv, data)

    assert isinstance(indicium, bytes)
    assert M.approve_indicium(pub, indicium) is True
    assert M.approve_indicium(pub, data) is False

    for bad in (b"", indicium[:-1], indicium + b"x"):
        assert M.approve_indicium(pub, bad) is False


def test_tampered_indicium_is_rejected():
    priv, pub = M.commission_meter()
    indicium = M.print_indicium(priv, b"meter 4412|value 0.68")
    tampered = indicium[:-1] + bytes([indicium[-1] ^ 1])
    assert M.approve_indicium(pub, tampered) is False


def test_indicium_rejects_wrong_public_key():
    priv, pub = M.commission_meter()
    _, other_pub = M.commission_meter()
    indicium = M.print_indicium(priv, b"meter 4412|value 0.68")
    assert M.approve_indicium(other_pub, indicium) is False


def test_legacy_rsa_indicium_still_accepted():
    data = b"legacy meter 991122|value 0.74"
    legacy_pub, legacy_indicium = _legacy_rsa_indicium(data)

    assert M.approve_indicium(legacy_pub, legacy_indicium) is True

    tampered = legacy_indicium[:-1] + bytes([legacy_indicium[-1] ^ 1])
    assert M.approve_indicium(legacy_pub, tampered) is False

    for bad in (b"", legacy_indicium[:-1], legacy_indicium + b"x"):
        assert M.approve_indicium(legacy_pub, bad) is False
