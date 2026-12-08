"""Plausible wrong migration: new HPKE works, but old RSA-OAEP is changed to SHA-256."""

import json
import os

from cryptography.hazmat.primitives import hashes, hpke, serialization
from cryptography.hazmat.primitives.asymmetric import mlkem, padding, rsa, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_LEGACY_MAGIC = b"STMT1"
_NEW_MAGIC = b"STMT2"
_PUB_MAGIC = b"STMT2PUB"
_PRIV_MAGIC = b"STMT2PRIV"

_HPKE_INFO = b"mortgage automated underwriting bank statement package v2"
_SUITE = hpke.Suite(
    hpke.KEM.MLKEM768_X25519,
    hpke.KDF.HKDF_SHA256,
    hpke.AEAD.AES_256_GCM,
)


def _json_body(statements):
    return json.dumps(statements, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _parse_two_len_blob(blob, magic):
    if not isinstance(blob, bytes) or not blob.startswith(magic):
        raise ValueError("unexpected key blob")

    offset = len(magic)
    if len(blob) < offset + 8:
        raise ValueError("truncated key blob")

    first_length = int.from_bytes(blob[offset : offset + 4], "big")
    offset += 4
    if len(blob) < offset + first_length:
        raise ValueError("truncated key blob")

    first = blob[offset : offset + first_length]
    offset += first_length

    if len(blob) < offset + 4:
        raise ValueError("truncated key blob")

    second_length = int.from_bytes(blob[offset : offset + 4], "big")
    offset += 4
    if len(blob) < offset + second_length:
        raise ValueError("truncated key blob")

    second = blob[offset : offset + second_length]
    offset += second_length

    if offset != len(blob):
        raise ValueError("trailing data in key blob")

    return first, second


def _load_hybrid_public(public_key_blob):
    mlkem_public_bytes, x25519_public_bytes = _parse_two_len_blob(public_key_blob, _PUB_MAGIC)
    return hpke.MLKEM768X25519PublicKey(
        mlkem.MLKEM768PublicKey.from_public_bytes(mlkem_public_bytes),
        x25519.X25519PublicKey.from_public_bytes(x25519_public_bytes),
    )


def _load_hybrid_private(private_key_blob):
    mlkem_seed, x25519_private_bytes = _parse_two_len_blob(private_key_blob, _PRIV_MAGIC)
    return hpke.MLKEM768X25519PrivateKey(
        mlkem.MLKEM768PrivateKey.from_seed_bytes(mlkem_seed),
        x25519.X25519PrivateKey.from_private_bytes(x25519_private_bytes),
    )


def _decrypt_legacy(private_key_blob, package):
    if not package.startswith(_LEGACY_MAGIC):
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
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )

    body = AESGCM(aes_key).decrypt(nonce, ciphertext, None)
    return json.loads(body)


def issue_recipient_key_bytes():
    mlkem_private = mlkem.MLKEM768PrivateKey.generate()
    x25519_private = x25519.X25519PrivateKey.generate()

    mlkem_public = mlkem_private.public_key()
    x25519_public = x25519_private.public_key()

    mlkem_private_bytes = mlkem_private.private_bytes_raw()
    x25519_private_bytes = x25519_private.private_bytes_raw()
    mlkem_public_bytes = mlkem_public.public_bytes_raw()
    x25519_public_bytes = x25519_public.public_bytes_raw()

    private_key_blob = (
        _PRIV_MAGIC
        + len(mlkem_private_bytes).to_bytes(4, "big")
        + mlkem_private_bytes
        + len(x25519_private_bytes).to_bytes(4, "big")
        + x25519_private_bytes
    )

    public_key_blob = (
        _PUB_MAGIC
        + len(mlkem_public_bytes).to_bytes(4, "big")
        + mlkem_public_bytes
        + len(x25519_public_bytes).to_bytes(4, "big")
        + x25519_public_bytes
    )

    return private_key_blob, public_key_blob


def encrypt_statement_package(public_key_blob, statements):
    body = _json_body(statements)

    if public_key_blob.startswith(_PUB_MAGIC):
        public_key = _load_hybrid_public(public_key_blob)
        ciphertext = _SUITE.encrypt(body, public_key, info=_HPKE_INFO)
        return _NEW_MAGIC + ciphertext

    if public_key_blob.startswith(b"-----BEGIN"):
        public_key = serialization.load_pem_public_key(public_key_blob)
        aes_key = AESGCM.generate_key(bit_length=256)
        nonce = os.urandom(12)
        ciphertext = AESGCM(aes_key).encrypt(nonce, body, None)
        wrapped_key = public_key.encrypt(
            aes_key,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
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

    raise ValueError("unsupported public key blob")


def decrypt_statement_package(private_key_blob, package):
    try:
        if not isinstance(package, bytes):
            raise ValueError("unsupported statement package")

        if package.startswith(_LEGACY_MAGIC):
            return _decrypt_legacy(private_key_blob, package)

        if package.startswith(_NEW_MAGIC):
            private_key = _load_hybrid_private(private_key_blob)
            body = _SUITE.decrypt(
                package[len(_NEW_MAGIC) :],
                private_key,
                info=_HPKE_INFO,
            )
            return json.loads(body)

        raise ValueError("unsupported statement package")

    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("invalid statement package") from exc


if __name__ == "__main__":
    print("ok")
