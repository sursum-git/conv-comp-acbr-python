import runpy
from pathlib import Path


def test_efd_example_generates_sped_file(tmp_path, monkeypatch):
    script = Path(__file__).resolve().parents[1] / "examples" / "generate_efd_full.py"
    monkeypatch.chdir(tmp_path)

    runpy.run_path(str(script), run_name="__main__")

    output = tmp_path / "efd_icms_ipi.txt"
    assert output.is_file()
    content = output.read_bytes()
    assert content
    assert content.startswith(b"|0000|")
