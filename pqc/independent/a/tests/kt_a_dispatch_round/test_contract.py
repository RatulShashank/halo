import importlib
import json
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_one_packet_opens_for_each_named_agency():
    rescue_private, rescue_public = M.generate_recipient_key()
    coast_private, coast_public = M.generate_recipient_key()
    air_private, air_public = M.generate_recipient_key()
    package = M.package_dispatch(
        {"air": air_public, "coast": coast_public, "rescue": rescue_public},
        b"incident=R-31; grid=54N-08W; channel=7",
    )

    expected = b"incident=R-31; grid=54N-08W; channel=7"
    assert M.open_dispatch(rescue_private, "rescue", package) == expected
    assert M.open_dispatch(coast_private, "coast", package) == expected
    assert M.open_dispatch(air_private, "air", package) == expected


def test_nonrecipient_wrong_key_and_tampered_packet_are_rejected():
    private_key, public_key = M.generate_recipient_key()
    other_private_key, _ = M.generate_recipient_key()
    package = M.package_dispatch({"harbor": public_key}, b"close north pier")

    with pytest.raises(ValueError):
        M.open_dispatch(private_key, "coast", package)
    with pytest.raises(ValueError):
        M.open_dispatch(other_private_key, "harbor", package)

    document = json.loads(package)
    blob = document["recipients"][0][1]
    document["recipients"][0][1] = ("00" if blob[:2] != "00" else "01") + blob[2:]
    altered = json.dumps(document, sort_keys=True, separators=(",", ":")).encode()
    with pytest.raises(ValueError):
        M.open_dispatch(private_key, "harbor", altered)

    for malformed in (b"", package[:-1], package + b"x"):
        with pytest.raises(ValueError):
            M.open_dispatch(private_key, "harbor", malformed)
