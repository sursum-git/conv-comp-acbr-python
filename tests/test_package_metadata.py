import tomllib
from pathlib import Path


def test_distribution_metadata_covers_efd_pagfor_and_edi_proceda():
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    with pyproject.open("rb") as metadata:
        project = tomllib.load(metadata)["project"]

    assert project["name"] == "componentes-fiscais"
    assert "EFD ICMS/IPI" in project["description"]
    assert "PagFor" in project["description"]
    assert "EDI PROCEDA" in project["description"]
