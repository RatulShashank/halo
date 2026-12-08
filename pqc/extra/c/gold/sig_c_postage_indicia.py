"""Postage indicia for ML-DSA meters, with continued RSA-PSS approval."""
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import mldsa, padding, rsa

_OLD_MAGIC = b"PM1RSA"
_NEW_MAGIC = b"PM1MLDSA65"
_CONTEXT = b"postage-indicia-v2"


def commission_meter():
    private_key = mldsa.MLDSA65PrivateKey.generate()
    return private_key, private_key.public_key()


def print_indicium(private_key, data: bytes) -> bytes:
    if not isinstance(data, bytes):
        raise TypeError("indicium payload must be bytes")

    if isinstance(private_key, mldsa.MLDSA65PrivateKey):
        signature = private_key.sign(data, context=_CONTEXT)
        return _NEW_MAGIC + len(signature).to_bytes(2, "big") + signature + data

    if isinstance(private_key, rsa.RSAPrivateKey):
        signature = private_key.sign(
            data,
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH),
            hashes.SHA256(),
        )
        return _OLD_MAGIC + len(signature).to_bytes(2, "big") + signature + data

    raise TypeError("unknown meter private key type")


def approve_indicium(public_key, indicium: bytes) -> bool:
    if not isinstance(indicium, bytes) or not indicium:
        return False

    if indicium.startswith(_NEW_MAGIC):
        return _approve_mldsa(public_key, indicium[len(_NEW_MAGIC):])
    if indicium.startswith(_OLD_MAGIC):
        return _approve_rsa(public_key, indicium[len(_OLD_MAGIC):])
    return False


def _approve_mldsa(public_key, body: bytes) -> bool:
    if not isinstance(public_key, mldsa.MLDSA65PublicKey):
        return False
    if len(body) < 2:
        return False
    sig_len = int.from_bytes(body[:2], "big")
    body = body[2:]
    if sig_len != 3309:  # ML-DSA-65 signature size
        return False
    if len(body) < sig_len:
        return False
    signature = body[:sig_len]
    payload = body[sig_len:]
    try:
        public_key.verify(signature, payload, context=_CONTEXT)
    except InvalidSignature:
        return False
    return True


def _approve_rsa(public_key, body: bytes) -> bool:
    if not isinstance(public_key, rsa.RSAPublicKey):
        return False
    if len(body) < 2:
        return False
    sig_len = int.from_bytes(body[:2], "big")
    body = body[2:]
    if sig_len != (public_key.key_size + 7) // 8:
        return False
    if len(body) < sig_len:
        return False
    signature = body[:sig_len]
    payload = body[sig_len:]
    try:
        public_key.verify(
            signature,
            payload,
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH),
            hashes.SHA256(),
        )
    except InvalidSignature:
        return False
    return True


if __name__ == "__main__":
    print("ok")
