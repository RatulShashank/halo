"""TLS client settings for a payment-terminal updater, with certificate pinning by fingerprint."""
import ssl

from cryptography.hazmat.primitives import constant_time, hashes

MINIMUM = ssl.TLSVersion.TLSv1_2


def client_context(ca_file: str | None = None) -> ssl.SSLContext:
    context = ssl.create_default_context(cafile=ca_file)
    context.minimum_version = MINIMUM
    context.set_ciphers("ECDHE+AESGCM:ECDHE+CHACHA20")
    return context


def fingerprint(certificate_der: bytes) -> str:
    digest = hashes.Hash(hashes.SHA256())
    digest.update(certificate_der)
    return digest.finalize().hex()


def is_pinned(certificate_der: bytes, pins: list) -> bool:
    actual = fingerprint(certificate_der).encode()
    return any(constant_time.bytes_eq(actual, pin.lower().encode()) for pin in pins)
