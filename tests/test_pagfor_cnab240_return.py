import pytest

from pagfor._cnab240_return import _raw_occurrences_are_blank_or_confirmed, _raw_occurrences_are_confirmed


@pytest.mark.parametrize(("raw", "confirmed", "control"), [
    ("00        ", True, True),
    ("          ", False, True),
    ("  00      ", False, False),
    ("0001      ", False, False),
    ("00       ", False, False),
    (None, False, False),
])
def test_raw_occurrence_predicates_require_canonical_ten_character_fields(raw, confirmed, control):
    assert _raw_occurrences_are_confirmed(raw) is confirmed
    assert _raw_occurrences_are_blank_or_confirmed(raw) is control
