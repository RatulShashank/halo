"""Encrypted on-disk cache for a map tile server. One master key, one subkey per tenant."""
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import hmac
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305


def tenant_key(master: bytes, tenant: str) -> bytes:
    mac = hmac.HMAC(master, hashes.SHA256())
    mac.update(tenant.encode())
    return mac.finalize()


def cache_put(store: dict, master: bytes, tenant: str, name: str, value: bytes) -> None:
    nonce = os.urandom(12)
    aead = ChaCha20Poly1305(tenant_key(master, tenant))
    store[(tenant, name)] = (nonce, aead.encrypt(nonce, value, name.encode()))


def cache_get(store: dict, master: bytes, tenant: str, name: str):
    entry = store.get((tenant, name))
    if entry is None:
        return None
    nonce, data = entry
    return ChaCha20Poly1305(tenant_key(master, tenant)).decrypt(nonce, data, name.encode())
