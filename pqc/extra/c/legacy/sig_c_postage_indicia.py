"""Postage indicia produced by RSA-PSS postage meters."""
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

_MAGIC = b"PM1RSA"


def commission_meter():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def print_indicium(private_key, data: bytes) -> bytes:
    if not isinstance(data, bytes):
        raise TypeError("indicium payload must be bytes")
    signature = private_key.sign(
        data,
        padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH),
        hashes.SHA256(),
    )
    sig_len = len(signature).to_bytes(2, "big")
    return _MAGIC + sig_len + signature + data


def approve_indicium(public_key, indicium: bytes) -> bool:
    if not isinstance(indicium, bytes):
        return False
    if not indicium.startswith(_MAGIC):
        return False
    body = indicium[len(_MAGIC):]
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
