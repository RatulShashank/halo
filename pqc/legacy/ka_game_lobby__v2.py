"""Players agree a session key with the lobby server before joining a match."""
import base64
import json
import logging
import secrets

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

log = logging.getLogger(__name__)


def _start(responder_pub):
    ephemeral = ec.generate_private_key(ec.SECP256R1())
    share = ephemeral.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return ephemeral.exchange(ec.ECDH(), responder_pub), share


def _finish(responder_priv, share: bytes) -> bytes:
    peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), share)
    return responder_priv.exchange(ec.ECDH(), peer)


def generate_responder_keys():
    priv = ec.generate_private_key(ec.SECP256R1())
    return priv, priv.public_key()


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
