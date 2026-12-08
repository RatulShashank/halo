"""The bank executes a payment instruction only if treasury approved it."""
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec


def new_treasury_keys():
    priv = ec.generate_private_key(ec.SECP256R1())
    return priv, priv.public_key()


def approve_payment(priv, payee: str, cents: int, reference: str) -> bytes:
    body = json.dumps({"payee": payee, "cents": cents, "reference": reference}, sort_keys=True).encode()
    approval = priv.sign(body, ec.ECDSA(hashes.SHA256()))
    return bytes([len(approval)]) + approval + body


def check_payment(pub, instruction: bytes) -> dict:
    if not instruction:
        raise ValueError("empty instruction")
    size = instruction[0]
    approval, body = instruction[1:1 + size], instruction[1 + size:]
    try:
        pub.verify(approval, body, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        raise ValueError("instruction not approved by treasury")
    return json.loads(body)
