from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def _combine(ss_pq, ss_ec, transcript):
    info = b"chat-v2" + transcript
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info).derive(ss_pq + ss_ec)


def generate_responder_keys():
    priv = (mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate())
    return priv, (priv[0].public_key(), priv[1].public_key())


def establish(responder_pub):
    kem_pub, x_pub = responder_pub
    ss_pq, ct = kem_pub.encapsulate()
    eph = x25519.X25519PrivateKey.generate()
    message = ct + eph.public_key().public_bytes_raw()
    return _combine(ss_pq, eph.exchange(x_pub), message), message


def accept(responder_priv, message):
    kem_priv, x_priv = responder_priv
    ct, eph_pub = message[:1088], message[1088:]
    ss_ec = x_priv.exchange(x25519.X25519PublicKey.from_public_bytes(eph_pub))
    return _combine(kem_priv.decapsulate(ct), ss_ec, message)
