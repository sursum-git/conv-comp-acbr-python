import pytest

from pagfor import IdentifiedParty
from pagfor._cnab240 import _InvalidField, _registration, _registration_alphanumeric, _tax_id_alphanumeric
from pagfor._cnab240_boleto import _identified_party
from pagfor._pix import _pix_registration


@pytest.mark.parametrize(("document", "expected"), [
    ("12345678901", "100012345678901"),
    ("12345678000195", "212345678000195"),
    ("12ABC34501DE35", "212ABC34501DE35"),
])
def test_registration_preserves_cpf_and_cnpj_positions(document, expected):
    assert _registration_alphanumeric(document) == expected
    assert _pix_registration(document) == expected


@pytest.mark.parametrize("document", ["12abc34501DE35", "12ABC34501DE3X", "12ABC34501DÉ35", "12ABC34501DE3", "12.ABC34501DE35"])
def test_registration_rejects_incompatible_formats(document):
    with pytest.raises(_InvalidField):
        _registration_alphanumeric(document)


def test_numeric_only_registration_remains_strict():
    with pytest.raises(_InvalidField):
        _registration("12ABC34501DE35")


def test_j52_alphanumeric_is_opt_in_and_preserves_party_layout():
    party = IdentifiedParty("Empresa Exemplo", "12ABC34501DE35")
    with pytest.raises(_InvalidField):
        _identified_party(party, "payer")
    result = _identified_party(party, "payer", tax_id_formatter=_tax_id_alphanumeric)
    assert result == "20" + party.tax_id + "EMPRESA EXEMPLO".ljust(40)
