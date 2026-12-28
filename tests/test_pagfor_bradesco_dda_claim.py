from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

from pagfor import BankAccount, Company
from pagfor.bradesco_dda_claim import BradescoDdaClaim, generate_bradesco_dda_claims, parse_bradesco_dda_claim_return


@pytest.fixture
def company():
    return Company("Empresa Teste", "01234567000189", BankAccount("237", "123", "X", "45678", "9", "2"), "CV123")


@pytest.fixture
def claim():
    return BradescoDdaClaim("23791166400000123451234567890123456789012345", "0302", occurrence_date=date(2027, 1, 5))


def generate(company, *claims):
    return generate_bradesco_dda_claims(company, 7, datetime(2026, 12, 10, 9, 3, 2), claims)


def test_alegacao_gera_posicoes_e_controles_do_manual(company, claim):
    second = replace(claim, barcode="34196166400000123451234567890123456789012345", code="0501",
                     occurrence_date=None, amount=Decimal("25.30"))
    result = generate(company, claim, second)
    assert not result.errors
    rows = result.content.decode("ascii").splitlines()
    assert len(rows) == 6 and all(len(row) == 240 for row in rows)
    assert rows[0][142] == "1"
    assert rows[1][7:17] == "1C29  010 "
    assert rows[1][17:33] == "2" + "0" + company.tax_id
    assert rows[2][:19] == "2370001300001Y 4002"
    assert rows[2][19:69] == claim.barcode + "020302"
    assert rows[2][69:92] == "05012027" + "0" * 15
    assert rows[3][69:92] == " " * 8 + "000000000002530"
    assert rows[-2][17:23] == "000004" and rows[-2][23:] == " " * 217
    assert rows[-1][17:29] == "000001000006"


@pytest.mark.parametrize(("changes", "field"), [
    ({"barcode": "0" * 44}, "barcode"),
    ({"code": "9999"}, "code"),
    ({"code": []}, "code"),
    ({"standard": "03"}, "standard"),
    ({"occurrence_date": None}, "occurrence_date"),
    ({"amount": Decimal("1.00")}, "amount"),
    ({"message": "indevido"}, "message"),
])
def test_alegacao_rejeita_dados_incompativeis(company, claim, changes, field):
    result = generate(company, replace(claim, **changes))
    assert not result.content and result.errors[0].field == field


def test_formatos_livre_e_complemento_de_endereco(company, claim):
    livre = replace(claim, standard="01", occurrence_date=None, message="Mercadoria devolvida")
    endereco = replace(claim, code="0409", occurrence_date=None, message="Rua Primavera 10")
    rows = generate(company, livre, endereco).content.decode("ascii").splitlines()
    assert rows[2][63:69] == "010302"
    assert rows[2][69:219] == "MERCADORIA DEVOLVIDA".ljust(150)
    assert rows[3][69:92] == " " * 8 + "0" * 15
    assert rows[3][92:219] == "RUA PRIMAVERA 10".ljust(127)


def _barcode(bank="237", currency="9"):
    digits = bank + currency + "1664" + "0000012345" + "1234567890123456789012345"
    weighted = sum(int(digit) * (index % 8 + 2) for index, digit in enumerate(reversed(digits)))
    dv = 11 - weighted % 11
    return digits[:4] + str(1 if dv > 9 else dv) + digits[4:]


@pytest.mark.parametrize("barcode", [
    _barcode(bank="000"),
    _barcode(currency="8"),
    _barcode()[:4] + ("2" if _barcode()[4] != "2" else "3") + _barcode()[5:],
])
def test_alegacao_exige_banco_moeda_e_dv_validos(company, claim, barcode):
    result = generate(company, replace(claim, barcode=barcode))
    assert not result.content and result.errors[0].field == "barcode"


def test_retorno_preserva_alegacao_e_ocorrencias(company, claim):
    rows = generate(company, claim).content.decode("ascii").splitlines()
    rows[0] = rows[0][:142] + "2" + rows[0][143:]
    rows[2] = rows[2][:230] + "00AB" + " " * 6
    parsed = parse_bradesco_dda_claim_return(("\r\n".join(rows) + "\r\n").encode("ascii"))
    entry, = parsed.batches[0].claims
    assert (entry.barcode, entry.code, entry.occurrences) == (claim.barcode, "0302", ("00", "AB"))
    assert entry.complement == rows[2][69:219] and entry.raw == rows[2]
    rows[2] = rows[2][:8] + "00002" + rows[2][13:]
    with pytest.raises(ValueError):
        parse_bradesco_dda_claim_return(("\r\n".join(rows) + "\r\n").encode("ascii"))
