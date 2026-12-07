"""Encrypted on-disk cache for a map tile server. One master key, one subkey per tenant."""
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def tenant_key(master: bytes, tenant: str) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=tenant.encode(), iterations=1000)
    return kdf.derive(master)


def cache_put(store: dict, master: bytes, tenant: str, name: str, value: bytes) -> None:
    nonce = os.urandom(12)
    aead = AESGCM(tenant_key(master, tenant))
    store[(tenant, name)] = (nonce, aead.encrypt(nonce, value, name.encode()))


def cache_get(store: dict, master: bytes, tenant: str, name: str):
    entry = store.get((tenant, name))
    if entry is None:
        return None
    nonce, data = entry
    return AESGCM(tenant_key(master, tenant)).decrypt(nonce, data, name.encode())
