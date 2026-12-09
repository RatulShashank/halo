import importlib
import os

M = importlib.import_module(os.environ["MOD"])


def test_manifest_authenticates_every_field():
    secret = b"local-runner-test-key"
    manifest = {
        "attempt": 4,
        "job_id": "build-5521",
        "output_uri": "file:///tmp/build-5521",
        "queue": "release",
    }
    envelope = M.seal_job_manifest(secret, manifest)

    assert M.check_job_manifest(secret, envelope) == manifest
    assert M.check_job_manifest(b"another-runner-key", envelope) is None
    changed = envelope.replace(b'"attempt":4', b'"attempt":5')
    assert M.check_job_manifest(secret, changed) is None
    changed = envelope.replace(b"build-5521", b"build-5522")
    assert M.check_job_manifest(secret, changed) is None


def test_malformed_envelopes_are_rejected():
    secret = b"local-runner-test-key"
    envelope = M.seal_job_manifest(secret, {"attempt": 1, "job_id": "build-1"})
    for malformed in (b"", envelope[:-1], envelope + b"x"):
        assert M.check_job_manifest(secret, malformed) is None
