"""Print a fixed old-sender fixture after this family has been reviewed."""

import base64

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from pqc.independent.a.legacy import sig_a_voice_preset_rollout_a as old_sender


def main() -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    preset = b"voice:harbor;rate:slow"
    packet = old_sender.publish_voice_preset_v1(private_key, preset)
    print("public_key_pem:")
    print(public_key.decode(), end="")
    print("preset_repr:", repr(preset))
    print("packet_base64:", base64.b64encode(packet).decode())


if __name__ == "__main__":
    main()
