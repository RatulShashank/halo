"""Sign chart corrections and verify archived correction records."""

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ed25519


def generate_signing_key():
    private_key = ed25519.Ed25519PrivateKey.generate()
    return private_key, private_key.public_key()


def publish_correction(private_key, payload: bytes) -> bytes:
    signature = private_key.sign(payload)
    return b"ed25519-v1\n" + signature.hex().encode("ascii") + b"\n" + payload


def load_correction(public_keys: dict, archived: bytes) -> bytes:
    try:
        version, signature_hex, payload = archived.split(b"\n", 2)
        if version != b"ed25519-v1":
            raise ValueError("unsupported correction signature format")
        signature = bytes.fromhex(signature_hex.decode("ascii"))
        public_keys["ed25519-v1"].verify(signature, payload)
    except (InvalidSignature, KeyError, UnicodeDecodeError, ValueError) as exc:
        raise ValueError("correction record rejected") from exc
    return payload
