"""A plausible migration mistake: the HPKE application context is misspelled."""

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519

_INFO = b"flood-gateway-maintenance-v2-typo"
_HEADER = b"HPK2"
_SUITE = hpke.Suite(
    hpke.KEM.MLKEM768_X25519,
    hpke.KDF.HKDF_SHA256,
    hpke.AEAD.AES_256_GCM,
)


class SnapshotLocker:
    def __init__(self, private_key):
        self._private_key = private_key
        self._public_key = private_key.public_key()

    @classmethod
    def generate(cls):
        private_key = hpke.MLKEM768X25519PrivateKey(
            mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate()
        )
        return cls(private_key)

    def store_bundle(self, payload: bytes) -> bytes:
        return _HEADER + _SUITE.encrypt(payload, self._public_key, info=_INFO)

    def retrieve_bundle(self, bundle: bytes) -> bytes:
        if not bundle.startswith(_HEADER):
            raise ValueError("unsupported bundle format")
        try:
            return _SUITE.decrypt(
                bundle[len(_HEADER) :],
                self._private_key,
                info=b"flood-gateway-maintenance-v2",
            )
        except (InvalidTag, ValueError) as exc:
            raise ValueError("maintenance bundle rejected") from exc
