import os
from pathlib import Path
import subprocess
import sys

import pytest


def run_example(tmp_path, *args):
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run(
        [sys.executable, str(root / "examples" / "generate_pagfor_cecred.py"), *args],
        cwd=tmp_path,
        capture_output=True,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    assert run.returncode == 0, run.stderr.decode(errors="replace")


@pytest.mark.parametrize("alias", ["--d", "--dd"])
def test_dda_alias_writes_identical_remittance(tmp_path, alias):
    run_example(tmp_path, "--dda", "dda.rem")
    run_example(tmp_path, alias, "alias.rem")
    assert (tmp_path / "alias.rem").read_bytes() == (tmp_path / "dda.rem").read_bytes()


@pytest.mark.parametrize("service,form", [("22", "11"), ("20", "13")])
def test_cecred_example_writes_acbr_compatibility_concession(tmp_path, service, form):
    filename = f"concessionaria_{service}_{form}.rem"
    run_example(tmp_path, "--concessionaria", "--servico", service, "--forma", form, filename)

    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(record) for record in records] == [240] * 5
    assert records[0][163:166] == b"088"
    assert records[1][:17] == f"08500011C{service}{form}045 ".encode()
    assert records[1][222:224] == b"  "
    assert records[2][13:17] == b"O000"


@pytest.mark.parametrize("args,filename,service,form,segments", [
    ([], "pagamentos_cecred.rem", b"20", b"01", b"AB"),
    (["exemplo.rem"], "exemplo.rem", b"20", b"01", b"AB"),
    (["--boleto", "boleto.rem"], "boleto.rem", b"20", b"31", b"JJ"),
    (["--dda", "dda.rem"], "dda.rem", b"20", b"31", b"JJJ"),
    (["--dda-misto", "dda_misto.rem"], "dda_misto.rem", b"20", b"31", b"JJJJJ"),
    (["--darj-acbr", "darj.rem"], "darj.rem", b"22", b"21", b"N"),
])
def test_cecred_example_writes_remittance(tmp_path, args, filename, service, form, segments):
    run_example(tmp_path, *args)
    *records, end = (tmp_path / filename).read_bytes().split(b"\r\n")
    assert end == b""
    assert [len(record) for record in records] == [240] * (4 + len(segments))
    assert records[0][163:166] == b"088"
    assert records[1][:17] == b"08500011C" + service + form + b"045 "
    assert b"".join(r[13:14] for r in records[2:-2]) == segments
    if "--dda" in args:
        assert records[4][13:19] == b"J 0053"
    if "--dda-misto" in args:
        assert [r[8:19] for r in records[2:-2]] == [
            b"00001J00023", b"00002J 0052", b"00003J 0053", b"00004J00023", b"00005J 0052",
        ]
        assert [records[i][182:202].strip() for i in (2, 5)] == [b"NF-100", b"NF-101"]
