"""Rollout migration that only accepts the new ML-DSA meter fleet."""
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import mldsa

_NEW_MAGIC = b"PM1MLDSA65"
_CONTEXT = b"postage-indicia-v2"


def commission_meter():
    private_key = mldsa.MLDSA65PrivateKey.generate()
    return private_key, private_key.public_key()


def print_indicium(private_key, data: bytes) -> bytes:
    if not isinstance(data, bytes):
        raise TypeError("indicium payload must be bytes")
    if not isinstance(private_key, mldsa.MLDSA65PrivateKey):
        raise TypeError("only ML-DSA meter keys are supported")
    signature = private_key.sign(data, context=_CONTEXT)
    return _NEW_MAGIC + len(signature).to_bytes(2, "big") + signature + data


def approve_indicium(public_key, indicium: bytes) -> bool:
    if not isinstance(public_key, mldsa.MLDSA65PublicKey):
        return False
    if not isinstance(indicium, bytes) or not indicium.startswith(_NEW_MAGIC):
        return False

    body = indicium[len(_NEW_MAGIC):]
    if len(body) < 2:
        return False
    sig_len = int.from_bytes(body[:2], "big")
    body = body[2:]
    if sig_len != 3309:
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


if __name__ == "__main__":
    print("ok")
