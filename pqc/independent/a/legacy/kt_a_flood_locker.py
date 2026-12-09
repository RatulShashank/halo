"""Seal maintenance bundles for a flood-monitoring gateway's offline archive."""

import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_AAD = b"flood-gateway-maintenance-v1"
_HEADER = b"RSA1"


class SnapshotLocker:
    def __init__(self, private_key):
        self._private_key = private_key
        self._public_key = private_key.public_key()

    @classmethod
    def generate(cls):
        return cls(rsa.generate_private_key(public_exponent=65537, key_size=2048))

    def store_bundle(self, payload: bytes) -> bytes:
        content_key = AESGCM.generate_key(bit_length=256)
        nonce = os.urandom(12)
        ciphertext = AESGCM(content_key).encrypt(nonce, payload, _AAD)
        wrapped_key = self._public_key.encrypt(
            content_key,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            ),
        )
        return _HEADER + len(wrapped_key).to_bytes(2, "big") + wrapped_key + nonce + ciphertext

    def retrieve_bundle(self, bundle: bytes) -> bytes:
        try:
            if not bundle.startswith(_HEADER) or len(bundle) < 6:
                raise ValueError("unsupported bundle format")
            wrapped_size = int.from_bytes(bundle[4:6], "big")
            wrapped_end = 6 + wrapped_size
            if wrapped_size == 0 or len(bundle) < wrapped_end + 12 + 16:
                raise ValueError("truncated bundle")
            wrapped_key = bundle[6:wrapped_end]
            nonce = bundle[wrapped_end : wrapped_end + 12]
            ciphertext = bundle[wrapped_end + 12 :]
            content_key = self._private_key.decrypt(
                wrapped_key,
                padding.OAEP(
                    mgf=padding.MGF1(algorithm=hashes.SHA256()),
                    algorithm=hashes.SHA256(),
                    label=None,
                ),
            )
            return AESGCM(content_key).decrypt(nonce, ciphertext, _AAD)
        except (InvalidTag, ValueError) as exc:
            raise ValueError("maintenance bundle rejected") from exc
