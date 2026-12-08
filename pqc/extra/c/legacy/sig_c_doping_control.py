"""Doping-control sample-collection forms and chain-of-custody records.

An athlete endorses the form bytes. A doping-control officer then
countersigns the form bytes plus the athlete's endorsement, so the two
actions are bound into one chain-of-custody record.
"""

import base64
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

_VERSION = 1
_BINDING_SEPARATOR = b"||athlete-sig||"


def issue_signing_key():
    """Return a fresh private/public key pair for a signer."""
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return priv, priv.public_key()


def _sign(priv, data: bytes) -> bytes:
    return priv.sign(data, padding.PKCS1v15(), hashes.SHA512())


def _verify(pub, data: bytes, sig: bytes) -> bool:
    try:
        pub.verify(sig, data, padding.PKCS1v15(), hashes.SHA512())
    except (InvalidSignature, ValueError):
        return False
    return True


def _binding_transcript(content: bytes, athlete_sig: bytes) -> bytes:
    return content + _BINDING_SEPARATOR + athlete_sig


def athlete_endorses(priv, content: bytes) -> bytes:
    """Return the athlete's endorsement over the form content."""
    return _sign(priv, content)


def officer_countersigns(priv, content: bytes, athlete_sig: bytes) -> bytes:
    """Return the officer's countersignature over the content and the athlete's endorsement."""
    return _sign(priv, _binding_transcript(content, athlete_sig))


def endorsement_is_valid(pub, content: bytes, sig: bytes) -> bool:
    """Return True only if an endorsement is valid for the content."""
    return _verify(pub, content, sig)


def chain_is_valid(athlete_pub, officer_pub, content: bytes, athlete_sig: bytes, officer_sig: bytes) -> bool:
    """Return True only if both signatures are valid and the officer's signature binds the athlete signature."""
    if not _verify(athlete_pub, content, athlete_sig):
        return False
    return _verify(officer_pub, _binding_transcript(content, athlete_sig), officer_sig)


def create_chain_record(athlete_priv, officer_priv, content: bytes) -> bytes:
    """Create a serialised chain-of-custody record for one collection form."""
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
    """Parse a chain-of-custody record and return the form content if authentic."""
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
