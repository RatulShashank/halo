"""Runs every call on the API reference card. Fails if one of them is wrong."""

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mldsa, mlkem, x25519


def expect(error, call):
    try:
        call()
    except error:
        return
    raise AssertionError(f"expected {error.__name__}")


def check_mlkem():
    sk = mlkem.MLKEM768PrivateKey.generate()
    pk = sk.public_key()
    secret, ct = pk.encapsulate()
    assert (len(secret), len(ct)) == (32, 1088)
    assert sk.decapsulate(ct) == secret
    # Implicit rejection: a wrong key returns another secret and does not raise.
    assert mlkem.MLKEM768PrivateKey.generate().decapsulate(ct) != secret
    raw, seed = pk.public_bytes_raw(), sk.private_bytes_raw()
    assert (len(raw), len(seed)) == (1184, 64)
    mlkem.MLKEM768PublicKey.from_public_bytes(raw)
    assert mlkem.MLKEM768PrivateKey.from_seed_bytes(seed).decapsulate(ct) == secret


def check_mldsa():
    sk = mldsa.MLDSA65PrivateKey.generate()
    pk = sk.public_key()
    sig = sk.sign(b"data", context=b"app-v1")
    assert len(sig) == 3309 and sig != sk.sign(b"data", context=b"app-v1")
    assert pk.verify(sig, b"data", context=b"app-v1") is None
    expect(InvalidSignature, lambda: pk.verify(sig, b"data", context=b"other"))
    assert (len(pk.public_bytes_raw()), len(sk.private_bytes_raw())) == (1952, 32)


def check_hpke():
    suite = hpke.Suite(hpke.KEM.MLKEM768_X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_256_GCM)

    def keypair():
        return hpke.MLKEM768X25519PrivateKey(
            mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate()
        )

    priv = keypair()
    pub = priv.public_key()
    blob = suite.encrypt(b"hello", pub, info=b"app-v1")
    assert len(blob) - len(b"hello") == 1136
    assert suite.decrypt(blob, priv, info=b"app-v1") == b"hello"
    expect(InvalidTag, lambda: suite.decrypt(blob, keypair(), info=b"app-v1"))
    ml, xk = mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate()
    hpke.MLKEM768X25519PublicKey(
        mlkem.MLKEM768PublicKey.from_public_bytes(ml.public_key().public_bytes_raw()),
        x25519.X25519PublicKey.from_public_bytes(xk.public_key().public_bytes_raw()),
    )


if __name__ == "__main__":
    for check in (check_mlkem, check_mldsa, check_hpke):
        check()
        print(f"ok  {check.__name__}")
