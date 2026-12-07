"""Players agree a session key with the lobby server before joining a match."""
import base64
import json
import logging
import secrets

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

log = logging.getLogger(__name__)


def _start(responder_pub):
    kem_pub, classical_pub = responder_pub
    kem_secret, ciphertext = kem_pub.encapsulate()
    ephemeral = x25519.X25519PrivateKey.generate()
    share = ciphertext + ephemeral.public_key().public_bytes_raw()
    return kem_secret + ephemeral.exchange(classical_pub), share


def _finish(responder_priv, share: bytes) -> bytes:
    kem, classical = responder_priv
    peer = x25519.X25519PublicKey.from_public_bytes(share[1088:])
    return kem.decapsulate(share[:1088]) + classical.exchange(peer)


def generate_responder_keys():
    kem = mlkem.MLKEM768PrivateKey.generate()
    classical = x25519.X25519PrivateKey.generate()
    return (kem, classical), (kem.public_key(), classical.public_key())


def _session_key(shared: bytes, player_nonce: str) -> bytes:
    info = b"lobby session " + player_nonce.encode()
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info).derive(shared)


def establish(responder_pub):
    nonce = secrets.token_hex(8)
    shared, share = _start(responder_pub)
    hello = {"type": "join", "nonce": nonce, "share": base64.b64encode(share).decode()}
    log.debug("join request prepared")
    return _session_key(shared, nonce), json.dumps(hello).encode()


def accept(responder_priv, message: bytes) -> bytes:
    hello = json.loads(message)
    if hello.get("type") != "join":
        raise ValueError("not a join request")
    share = base64.b64decode(hello["share"], validate=True)
    return _session_key(_finish(responder_priv, share), hello["nonce"])
