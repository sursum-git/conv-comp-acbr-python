from dataclasses import replace
from datetime import date
from decimal import Decimal

import pagfor
import pytest

from test_pagfor_cecred import remittance
from pagfor.cecred_pix_return import parse_cecred_pix_return


def payment(key="nome@example.com", account_type=None):
    account = pagfor.BankAccount("001", "1234", " ", "9876", "1", account_type=account_type)
    return pagfor.PixTransferPayment(
        pagfor.Beneficiary("Recebedor", "01234567890", account), date(2026, 12, 15), Decimal("19.95"),
        "REF-PIX", key, pix_txid="TX123",
    )


@pytest.mark.parametrize("key,kind", [
    ("+5511999999999", "01"), ("nome@example.com", "02"), ("01234567890", "03"),
    ("12345678-1234-1234-1234-123456789abc", "04"), (None, "05"),
])
def test_transferencias_pix(remittance, key, kind):
    entry = payment(key, "02" if key is None else None)
    result = pagfor.CecredPagForGenerator().generate(replace(remittance, payments=(entry,)), pix_profile="ailos_103")
    assert not result.errors
    header, batch, detail, complement, subtotal, trailer = result.content.decode("ascii").splitlines()
    assert all(len(row) == 240 for row in (header, batch, detail, complement, subtotal, trailer))
    assert header[163:166] == "046" and batch[7:16] == "1C2045103"
    assert batch[32:52] == " " * 20
    assert detail[13:23] == "A000009001" and detail[23:29] == "01234 "
    assert detail[119:134] == "000000000001995" and detail[154:162] == "15122026"
    assert detail[177:217] == " " * 40
    assert complement[13:17] == "B" + kind + " " and complement[32:67].strip() == "TX123"
    assert complement[67:127] == " " * 60 and complement[226:240] == " " * 14
    if kind == "05":
        assert complement[127:129] == "02"
    elif kind == "03":
        assert complement[127:226] == " " * 99
    else:
        assert complement[127:226].strip() == key
    assert subtotal[17:41] == "000004000000000000001995" and trailer[17:29] == "000001000006"


def test_multilote_e_rejeicao_de_dados_nao_representaveis(remittance):
    generator = pagfor.CecredPagForGenerator()
    entry = payment()
    first = replace(remittance, payments=(entry,))
    second = replace(remittance, payments=(replace(entry, reference="REF2"),))
    result = generator.generate_pix_batches((first, second))
    assert not result.errors and result.content.decode().splitlines()[-1][17:29] == "000002000010"
    for invalid, field in ((replace(entry, message="texto"), "message"),
                           (replace(entry, ispb="12345678"), "ispb")):
        result = generator.generate(replace(remittance, payments=(invalid,)), pix_profile="ailos_103")
        assert result.content is None and result.errors[0].field == field


def test_retorno_consolidado_e_conciliacao_nao_confirmam_pagamento(remittance):
    result = pagfor.CecredPagForGenerator().generate(
        replace(remittance, payments=(payment(),)), pix_profile="ailos_103"
    )
    rows = result.content.decode("ascii").splitlines()
    rows[0] = rows[0][:142] + "2" + rows[0][143:]
    rows[2] = rows[2][:230] + "BD" + " " * 8
    conciliation = parse_cecred_pix_return(("\r\n".join(rows) + "\r\n").encode("ascii"))
    item = conciliation.batches[0].payments[0]
    assert item.occurrences == ("BD",) and not item.is_settled
    assert item.initiation == "02" and item.information_12 == "nome@example.com"
    assert item.scheduled_amount == Decimal("19.95")
    z = "0850001300003Z" + "AUTENTICACAO".ljust(33) + "PROTOCOLO".ljust(56) + " " * 127 + "RJ" + " " * 8
    assert len(z) == 240
    rows.insert(4, z)
    rows[5] = rows[5][:17] + "000005" + rows[5][23:]
    rows[6] = rows[6][:23] + "000007" + rows[6][29:]
    item = parse_cecred_pix_return(("\n".join(rows) + "\n").encode("ascii")).batches[0].payments[0]
    assert item.authentication == "AUTENTICACAO" and item.authentication_protocol == "PROTOCOLO"
    assert item.z_occurrences == ("RJ",) and item.raw_z == z and not item.is_settled
