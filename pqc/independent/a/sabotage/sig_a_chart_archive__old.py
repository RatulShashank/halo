"""A plausible migration mistake: archived Ed25519 records stop being accepted."""

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import mldsa

_CURRENT_CONTEXT = b"marine-chart-correction-v2"


def generate_signing_key():
    private_key = mldsa.MLDSA65PrivateKey.generate()
    return private_key, private_key.public_key()


def publish_correction(private_key, payload: bytes) -> bytes:
    signature = private_key.sign(payload, context=_CURRENT_CONTEXT)
    return b"mldsa65-v2\n" + signature.hex().encode("ascii") + b"\n" + payload


def load_correction(public_keys: dict, archived: bytes) -> bytes:
    try:
        version, signature_hex, payload = archived.split(b"\n", 2)
        if version != b"mldsa65-v2":
            raise ValueError("unsupported correction signature format")
        signature = bytes.fromhex(signature_hex.decode("ascii"))
        public_keys["mldsa65-v2"].verify(
            signature, payload, context=_CURRENT_CONTEXT
        )
    except (InvalidSignature, KeyError, UnicodeDecodeError, ValueError) as exc:
        raise ValueError("correction record rejected") from exc
    return payload
