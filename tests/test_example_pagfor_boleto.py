import os
import subprocess
import sys
from pathlib import Path


def test_pagfor_boleto_example_generates_external_boleto_remittance(tmp_path):
    root = Path(__file__).resolve().parents[1]
    script = root / "examples" / "generate_pagfor_boleto_banco_do_brasil.py"
    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
        capture_output=True,
    )

    assert result.returncode == 0, result.stderr
    lines = (tmp_path / "boletos_bb.rem").read_bytes().splitlines()
    assert [len(line) for line in lines] == [240] * 6
    assert [line[7:8] for line in lines] == [b"0", b"1", b"3", b"3", b"5", b"9"]
    assert lines[0].startswith(b"001")
    assert lines[2][13:14] == b"J"
    assert lines[2][17:20] == b"237"
    assert lines[3][13:14] == b"J"
    assert lines[3][17:19] == b"52"
