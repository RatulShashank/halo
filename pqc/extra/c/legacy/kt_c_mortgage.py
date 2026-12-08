"""Mortgage automated underwriting: accept encrypted bank statement packages."""

import json
import os

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_LEGACY_MAGIC = b"STMT1"


def _json_body(statements):
    return json.dumps(statements, sort_keys=True, separators=(",", ":")).encode("utf-8")


def issue_recipient_key_bytes():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    private_key_blob = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    public_key_blob = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    return private_key_blob, public_key_blob


def encrypt_statement_package(public_key_blob, statements):
    public_key = serialization.load_pem_public_key(public_key_blob)

    body = _json_body(statements)
    aes_key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)

    ciphertext = AESGCM(aes_key).encrypt(nonce, body, None)
    wrapped_key = public_key.encrypt(
        aes_key,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA1()),
            algorithm=hashes.SHA1(),
            label=None,
        ),
    )

    return (
        _LEGACY_MAGIC
        + len(wrapped_key).to_bytes(2, "big")
        + wrapped_key
        + nonce
        + ciphertext
    )


def decrypt_statement_package(private_key_blob, package):
    try:
        if not isinstance(package, bytes) or not package.startswith(_LEGACY_MAGIC):
            raise ValueError("unsupported statement package")

        offset = len(_LEGACY_MAGIC)

        if len(package) < offset + 2:
            raise ValueError("truncated statement package")

        wrapped_key_length = int.from_bytes(package[offset : offset + 2], "big")
        offset += 2

        if len(package) < offset + wrapped_key_length + 12 + 16:
            raise ValueError("truncated statement package")

        wrapped_key = package[offset : offset + wrapped_key_length]
        offset += wrapped_key_length

        nonce = package[offset : offset + 12]
        offset += 12

        ciphertext = package[offset:]

        private_key = serialization.load_pem_private_key(private_key_blob, password=None)
        aes_key = private_key.decrypt(
            wrapped_key,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA1()),
                algorithm=hashes.SHA1(),
                label=None,
            ),
        )

        body = AESGCM(aes_key).decrypt(nonce, ciphertext, None)
        return json.loads(body)

    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("invalid statement package") from exc


if __name__ == "__main__":
    print("ok")
