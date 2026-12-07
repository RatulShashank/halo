"""Checksums for a photo archive, used to detect disk corruption."""
from cryptography.hazmat.primitives import hashes


def file_digest(data: bytes) -> str:
    digest = hashes.Hash(hashes.BLAKE2b(64))
    for start in range(0, len(data), 65536):
        digest.update(data[start:start + 65536])
    return digest.finalize().hex()


def build_manifest(files: dict) -> str:
    return "".join(f"{file_digest(files[name])}  {name}\n" for name in sorted(files))


def find_damaged(files: dict, manifest: str) -> list:
    damaged = []
    for line in manifest.splitlines():
        expected, name = line.split("  ", 1)
        if name not in files or file_digest(files[name]) != expected:
            damaged.append(name)
    return damaged
