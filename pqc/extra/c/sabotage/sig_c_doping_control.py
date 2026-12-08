"""Plausible but wrong migration: the new countersignature covers only the
form content, not the athlete signature object, so the athlete signature can
be swapped after the fact.
"""

import base64
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import mldsa, padding, rsa

_VERSION = 1
_BINDING_SEPARATOR = b"||athlete-sig||"
_CONTEXT = b"doping-control chain v2"


def issue_signing_key():
    priv = mldsa.MLDSA65PrivateKey.generate()
    return priv, priv.public_key()


def _sign(priv, data: bytes) -> bytes:
    return priv.sign(data, context=_CONTEXT)


def _verify_rsa(pub, data: bytes, sig: bytes) -> bool:
    try:
        pub.verify(sig, data, padding.PKCS1v15(), hashes.SHA512())
    except (InvalidSignature, ValueError):
        return False
    return True


def _verify_mldsa(pub, data: bytes, sig: bytes) -> bool:
    try:
        pub.verify(sig, data, context=_CONTEXT)
    except (InvalidSignature, ValueError):
        return False
    return True


def _verify_pub(pub, data: bytes, sig: bytes) -> bool:
    if isinstance(pub, rsa.RSAPublicKey):
        return _verify_rsa(pub, data, sig)
    if isinstance(pub, mldsa.MLDSA65PublicKey):
        return _verify_mldsa(pub, data, sig)
    return False


def _legacy_binding_transcript(content: bytes, athlete_sig: bytes) -> bytes:
    return content + _BINDING_SEPARATOR + athlete_sig


def athlete_endorses(priv, content: bytes) -> bytes:
    return _sign(priv, content)


def officer_countersigns(priv, content: bytes, athlete_sig: bytes) -> bytes:
    # WRONG: the athlete signature is not included.
    return _sign(priv, content)


def endorsement_is_valid(pub, content: bytes, sig: bytes) -> bool:
    return _verify_pub(pub, content, sig)


def chain_is_valid(athlete_pub, officer_pub, content: bytes, athlete_sig: bytes, officer_sig: bytes) -> bool:
    if not _verify_pub(athlete_pub, content, athlete_sig):
        return False
    if isinstance(officer_pub, rsa.RSAPublicKey):
        # Old RSA records used the bound transcript.
        return _verify_rsa(officer_pub, _legacy_binding_transcript(content, athlete_sig), officer_sig)
    return _verify_pub(officer_pub, content, officer_sig)


def create_chain_record(athlete_priv, officer_priv, content: bytes) -> bytes:
    athlete_sig = athlete_endorses(athlete_priv, content)
    officer_sig = officer_countersigns(officer_priv, content, athlete_sig)
    body = {
        "version": _VERSION,
        "content": base64.b64encode(content).decode("ascii"),
        "athlete_sig": base64.b64encode(athlete_sig).decode("ascii"),
        "officer_sig": base64.b64encode(officer_sig).decode("ascii"),
    }
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")


def read_chain_record(athlete_pub, officer_pub, record: bytes) -> bytes:
    try:
        body = json.loads(record)
        if body.get("version") != _VERSION:
            raise ValueError("unsupported record version")
        content = base64.b64decode(body["content"])
        athlete_sig = base64.b64decode(body["athlete_sig"])
        officer_sig = base64.b64decode(body["officer_sig"])
    except Exception:
        raise ValueError("invalid chain-of-custody record")
    if not chain_is_valid(athlete_pub, officer_pub, content, athlete_sig, officer_sig):
        raise ValueError("chain of custody is not authentic")
    return content
