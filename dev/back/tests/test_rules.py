"""C. Pure rules: proofs, tiers, banks, distances."""
from datetime import datetime, timedelta, timezone

from app.domain import geo, proofs
from app.domain.affluence import AffluenceInputs, evaluate
from app.domain.rules import tier_for_index

AT = datetime(2026, 12, 16, 17, 0, 10, tzinfo=timezone.utc)
SECRET = b"s" * 32


def test_c1_rotating_qr():
    code = proofs.parse_qr(proofs.qr_payload(SECRET, "z1", AT))[1]
    assert proofs.qr_is_valid(SECRET, "z1", code, AT)
    assert proofs.qr_is_valid(SECRET, "z1", code, AT + timedelta(seconds=30))       # previous window
    assert not proofs.qr_is_valid(SECRET, "z1", code, AT + timedelta(seconds=65))   # too old
    assert not proofs.qr_is_valid(SECRET, "z2", code, AT)                           # other zone
    assert not proofs.qr_is_valid(b"x" * 32, "z1", code, AT)                        # other secret
    tampered = ("A" if code[0] != "A" else "B") + code[1:]
    assert not proofs.qr_is_valid(SECRET, "z1", tampered, AT)
    assert proofs.parse_qr("https://example.com") is None


def test_c2_signed_tag():
    key, tag = bytes(range(16)), "04A1B2C3D4E5F6"
    sig = proofs.tag_signature(key, tag, 7)
    assert proofs.tag_signature_is_valid(key, tag, 7, sig)
    assert proofs.tag_signature_is_valid(key, tag, 7, sig.lower())
    assert not proofs.tag_signature_is_valid(key, tag, 8, sig)                 # other counter
    assert not proofs.tag_signature_is_valid(bytes(range(1, 17)), tag, 7, sig)  # other key
    assert not proofs.tag_signature_is_valid(key, tag, 7, "0" * 16)
    assert not proofs.tag_signature_is_valid(key, "ZZ", 7, sig)                # malformed uid
    assert not proofs.tag_signature_is_valid(key, tag, 2**24, sig)             # counter out of range


def test_c3_tiers():
    assert tier_for_index(1.19) == 1
    assert tier_for_index(1.2) == 2
    assert tier_for_index(1.79) == 2
    assert tier_for_index(1.8) == 3
    assert tier_for_index(None) == 1


def test_c3b_small_counts_are_noise():
    def tier(live, ref, weeks=4, readings=8, stations=2):
        return evaluate(AffluenceInputs(stations, readings, live, weeks, ref)).tier

    assert tier(4, 1.2) == 1      # index 1.9 but only 2.8 more bikes than usual
    assert tier(12, 3.2) == 3     # a real crowd
    assert tier(10, 5) == 2       # index 12/7 = 1.71, excess 5
    assert tier(2, 2) == 1


def test_c4_banks():
    assert geo.bank_of(49.4380, 1.0917) == "right"   # quai de la Bourse
    assert geo.bank_of(49.4437, 1.0994) == "right"   # Hôtel de Ville
    assert geo.bank_of(49.4309, 1.0864) == "left"    # Saint-Sever
    assert geo.bank_of(49.4226, 1.0780) == "left"    # Jardin des Plantes


def test_c5_distance():
    # One degree of latitude ~ 111.2 km on the haversine sphere.
    assert abs(geo.distance_m(49.0, 1.0, 50.0, 1.0) - 111_195) / 111_195 < 0.01
    assert geo.distance_m(49.4, 1.1, 49.4, 1.1) == 0
