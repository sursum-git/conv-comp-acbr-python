import runpy
from pathlib import Path


def test_conemb31_example_generates_fixed_width_file(tmp_path, monkeypatch):
    script = Path(__file__).resolve().parents[1] / "examples" / "generate_conemb31.py"
    monkeypatch.chdir(tmp_path)

    runpy.run_path(str(script), run_name="__main__")

    output = tmp_path / "conemb31.txt"
    assert output.is_file()
    rows = output.read_bytes().split(b"\r\n")
    assert [row[:3] for row in rows[:-1]] == [b"000", b"320", b"321", b"322", b"329", b"323"]
    assert all(len(row) == 680 for row in rows[:-1])
