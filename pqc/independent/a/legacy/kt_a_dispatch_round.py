"""Package one incident packet for several search-and-rescue agencies."""

import json
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_AAD = b"rescue-dispatch-v1"


def generate_recipient_key():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def package_dispatch(recipients: dict, payload: bytes) -> bytes:
    if not recipients or len(recipients) != len(set(recipients)):
        raise ValueError("at least one uniquely named recipient is required")
    content_key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)
    ciphertext = AESGCM(content_key).encrypt(nonce, payload, _AAD)
    encrypted_keys = []
    for recipient_id, public_key in sorted(recipients.items()):
        wrapped = public_key.encrypt(
            content_key,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            ),
        )
        encrypted_keys.append([recipient_id, wrapped.hex()])
    document = {
        "version": "rsa-envelope-v1",
        "nonce": nonce.hex(),
        "ciphertext": ciphertext.hex(),
        "recipients": encrypted_keys,
    }
    return json.dumps(document, sort_keys=True, separators=(",", ":")).encode()


def open_dispatch(private_key, recipient_id: str, package: bytes) -> bytes:
    try:
        document = json.loads(package)
        if document["version"] != "rsa-envelope-v1":
            raise ValueError("unsupported dispatch format")
        entries = document["recipients"]
        matches = [wrapped for name, wrapped in entries if name == recipient_id]
        if len(matches) != 1:
            raise ValueError("recipient is not listed exactly once")
        content_key = private_key.decrypt(
            bytes.fromhex(matches[0]),
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            ),
        )
        return AESGCM(content_key).decrypt(
            bytes.fromhex(document["nonce"]),
            bytes.fromhex(document["ciphertext"]),
            _AAD,
        )
    except (InvalidTag, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError("dispatch packet rejected") from exc
