"""Issues and checks software license payloads."""
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ed25519


def generate_signing_keys():
    """Create a signing key pair."""
    priv = ed25519.Ed25519PrivateKey.generate()
    return priv, priv.public_key()


def sign(priv, msg: bytes) -> bytes:
    """Sign the message."""
    return priv.sign(msg)


def verify(pub, msg: bytes, sig: bytes) -> bool:
    """Return True only if the signature matches the message."""
    try:
        pub.verify(sig, msg)
    except InvalidSignature:
        return False
    return True
