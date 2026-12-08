"""A runbook goes to the whole on-call team in one packet; each member opens it with their own key."""
import os

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_OAEP = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def new_member_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    address = priv.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return priv, address


def distribute_runbook(addresses: list, text: str) -> bytes:
    if not addresses:
        raise ValueError("nobody to send to")
    content_key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)
    slots = [serialization.load_pem_public_key(a).encrypt(content_key, _OAEP) for a in addresses]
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
            content_key = priv.decrypt(slot, _OAEP)
        except ValueError:
            continue
        return AESGCM(content_key).decrypt(body[:12], body[12:], b"runbook").decode()
    raise ValueError("this packet is not addressed to you")
