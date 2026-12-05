import os
import subprocess
import sys
from pathlib import Path


def test_pagfor_example_generates_bb_remittance(tmp_path):
    root = Path(__file__).resolve().parents[1]
    script = root / "examples" / "generate_pagfor_banco_do_brasil.py"
    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
        capture_output=True,
    )

    assert result.returncode == 0, result.stderr
    output = tmp_path / "pagamentos_bb.rem"
    assert output.is_file()
    lines = output.read_bytes().splitlines()
    assert [len(line) for line in lines] == [240] * 5
    assert lines[0].startswith(b"001")
    assert lines[2][17:23] == b"018237"
