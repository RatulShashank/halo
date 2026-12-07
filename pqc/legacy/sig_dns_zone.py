"""Signs internal zone files. Records are order-independent; comments are ignored."""
import base64
import binascii
import textwrap

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

_BEGIN = "; BEGIN ZONE SIGNATURE"
_END = "; END ZONE SIGNATURE"


def generate_signing_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return priv, priv.public_key()


def _records(msg: bytes) -> bytes:
    kept = set()
    for line in msg.splitlines():
        line = line.split(b";", 1)[0].strip()
        if line:
            kept.add(b" ".join(line.split()))
    return b"\n".join(sorted(kept)) or msg


def sign(priv, msg: bytes) -> bytes:
    """Return an armoured signature block that can be appended to the zone file."""
    encoded = base64.b64encode(priv.sign(_records(msg), padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())).decode()
    body = [f"; {chunk}" for chunk in textwrap.wrap(encoded, 64)]
    return "\n".join([_BEGIN, *body, _END]).encode()


def verify(pub, msg: bytes, sig: bytes) -> bool:
    try:
        lines = sig.decode("ascii").split("\n")
        if lines[0] != _BEGIN or lines[-1] != _END:
            return False
        encoded = "".join(line[2:] for line in lines[1:-1])
        pub.verify(base64.b64decode(encoded, validate=True), _records(msg), padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())
    except (InvalidSignature, binascii.Error, UnicodeDecodeError, ValueError):
        return False
    return True
