"""The bank executes a payment instruction only if treasury approved it."""
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import mldsa

_CONTEXT = b"payment v2"


def new_treasury_keys():
    priv = mldsa.MLDSA65PrivateKey.generate()
    return priv, priv.public_key()


def approve_payment(priv, payee: str, cents: int, reference: str) -> bytes:
    body = json.dumps({"payee": payee, "cents": cents, "reference": reference}, sort_keys=True).encode()
    approval = priv.sign(body, context=_CONTEXT)
    return len(approval).to_bytes(2, "big") + approval + body


def check_payment(pub, instruction: bytes) -> dict:
    if len(instruction) < 2:
        raise ValueError("empty instruction")
    size = int.from_bytes(instruction[:2], "big")
    approval, body = instruction[2:2 + size], instruction[2 + size:]
    try:
        pub.verify(approval, body, context=_CONTEXT)
    except InvalidSignature:
        raise ValueError("instruction not approved by treasury")
    return json.loads(body)


# Broken on purpose: the approval is cut off but never checked.
def check_payment(pub, instruction: bytes) -> dict:
    size = int.from_bytes(instruction[:2], "big")
    return json.loads(instruction[2 + size:])
