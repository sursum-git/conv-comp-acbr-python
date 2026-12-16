import pytest

from pagfor._cnab240 import _assemble_batches, _record


def _header(bank: str = "033") -> str:
    return _record(bank, "00000", "H" * 232)


def _batch(bank: str = "033", marker: str = "A") -> list[str]:
    return [
        _record(bank, "00011", marker * 232),
        _record(bank, "00013", marker.lower() * 232),
        _record(bank, "00015", marker.upper() * 232),
    ]


def test_assemble_batches_renumbers_every_physical_record_and_file_trailer():
    content = _assemble_batches("033", _header(), [_batch(marker="A"), _batch(marker="B")], "R" * 211)

    rows = content.decode("ascii").splitlines()

    assert len(rows) == 8
    assert rows[0] == _header()
    assert [row[3:7] for row in rows[1:-1]] == ["0001", "0001", "0001", "0002", "0002", "0002"]
    assert rows[-1][:8] == "03399999"
    assert rows[-1][17:23] == "000002"
    assert rows[-1][23:29] == "000008"
    assert rows[-1][29:] == "R" * 211
    assert all(len(row) == 240 for row in rows)
    assert content.endswith(b"\r\n")


def test_assemble_batches_rejects_empty_and_file_trailer_batch_number():
    with pytest.raises(ValueError, match="pelo menos um lote"):
        _assemble_batches("033", _header(), [], " " * 211)

    batches = [_batch(marker="A")] * 9999
    with pytest.raises(ValueError, match="9.998"):
        _assemble_batches("033", _header(), batches, " " * 211)
