"""Issues and checks software license payloads."""
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec


def generate_signing_keys():
    """Create a signing key pair."""
    priv = ec.generate_private_key(ec.SECP256R1())
    return priv, priv.public_key()


def sign(priv, msg: bytes) -> bytes:
    """Sign the message."""
    return priv.sign(msg, ec.ECDSA(hashes.SHA256()))


def verify(pub, msg: bytes, sig: bytes) -> bool:
    """Return True only if the signature matches the message."""
    try:
        pub.verify(sig, msg, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        return False
    return True
