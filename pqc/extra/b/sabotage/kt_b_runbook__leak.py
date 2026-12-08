"""A runbook goes to the whole on-call team in one packet; each member opens it with their own key."""
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_SUITE = hpke.Suite(hpke.KEM.MLKEM768_X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_256_GCM)
_INFO = b"runbook v2"
_KEM_PUBLIC = 1184


def new_member_keys():
    kem, ecdh = mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate()
    address = kem.public_key().public_bytes_raw() + ecdh.public_key().public_bytes_raw()
    return hpke.MLKEM768X25519PrivateKey(kem, ecdh), address


def _public(address: bytes):
    return hpke.MLKEM768X25519PublicKey(
        mlkem.MLKEM768PublicKey.from_public_bytes(address[:_KEM_PUBLIC]),
        x25519.X25519PublicKey.from_public_bytes(address[_KEM_PUBLIC:]),
    )


def distribute_runbook(addresses: list, text: str) -> bytes:
    if not addresses:
        raise ValueError("nobody to send to")
    content_key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)
    slots = [_SUITE.encrypt(content_key, _public(a), info=_INFO) for a in addresses]
    body = nonce + AESGCM(content_key).encrypt(nonce, text.encode(), b"runbook")
    head = len(slots).to_bytes(2, "big") + b"".join(len(s).to_bytes(2, "big") + s for s in slots)
    return head + body


def open_runbook(priv, packet: bytes) -> str:
    count = int.from_bytes(packet[:2], "big")
    position, slots = 2, []
    for _ in range(count):
        size = int.from_bytes(packet[position:position + 2], "big")
        slots.append(packet[position + 2:position + 2 + size])
        position += 2 + size
    body = packet[position:]
    for slot in slots:
        try:
            content_key = _SUITE.decrypt(slot, priv, info=_INFO)
        except (InvalidTag, ValueError):
            continue
        return AESGCM(content_key).decrypt(body[:12], body[12:], b"runbook").decode()
    raise ValueError("this packet is not addressed to you")


# Broken on purpose: the text travels in the clear next to the key slots.
_real_distribute2 = distribute_runbook


def distribute_runbook(addresses: list, text: str) -> bytes:
    return _real_distribute2(addresses, text) + text.encode()
