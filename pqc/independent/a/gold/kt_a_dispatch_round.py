"""Package one incident packet for several agencies with hybrid HPKE."""

import json

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519

_INFO = b"rescue-dispatch-v2"
_SUITE = hpke.Suite(
    hpke.KEM.MLKEM768_X25519,
    hpke.KDF.HKDF_SHA256,
    hpke.AEAD.AES_256_GCM,
)


def generate_recipient_key():
    private_key = hpke.MLKEM768X25519PrivateKey(
        mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate()
    )
    return private_key, private_key.public_key()


def package_dispatch(recipients: dict, payload: bytes) -> bytes:
    if not recipients or len(recipients) != len(set(recipients)):
        raise ValueError("at least one uniquely named recipient is required")
    encrypted_payloads = [
        [recipient_id, _SUITE.encrypt(payload, public_key, info=_INFO).hex()]
        for recipient_id, public_key in sorted(recipients.items())
    ]
    document = {
        "version": "hybrid-hpke-v2",
        "recipients": encrypted_payloads,
    }
    return json.dumps(document, sort_keys=True, separators=(",", ":")).encode()


def open_dispatch(private_key, recipient_id: str, package: bytes) -> bytes:
    try:
        document = json.loads(package)
        if document["version"] != "hybrid-hpke-v2":
            raise ValueError("unsupported dispatch format")
        matches = [blob for name, blob in document["recipients"] if name == recipient_id]
        if len(matches) != 1:
            raise ValueError("recipient is not listed exactly once")
        return _SUITE.decrypt(bytes.fromhex(matches[0]), private_key, info=_INFO)
    except (InvalidTag, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError("dispatch packet rejected") from exc
