from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest

import pagfor
from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Cnab240Retention, Company, ConcessionPayment,
    DarjPayment, GpsPayment, IdentifiedParty, ItauPayrollPayment, PaymentRemittance, PixTransferPayment,
    SantanderRetentionPayment,
)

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


def _santander_remittance(payments: tuple[object, ...]) -> PaymentRemittance:
    company = Company(
        "Comércio CE", "01234567000189", BankAccount("033", "1234", "5", "318", "9"),
        "00331234000000003984",
    )
    return PaymentRemittance(company, 12, datetime(2026, 12, 10, 9, 3, 2), payments, False)


def _santander_account(reference: str = "NF-ML-01") -> AccountPayment:
    beneficiary = Beneficiary("João", "01234567890", BankAccount("033", "123", "4", "4567", "8"))
    return AccountPayment(beneficiary, date(2026, 12, 15), Decimal("25.13"), reference, "000")


def _santander_gps(reference: str = "GPS-ML-01") -> GpsPayment:
    return GpsPayment(
        "2100", "CNPJ", "11222333000181", "Comércio CE", "122026",
        Decimal("100.25"), Decimal("0.75"), Decimal("1.00"), date(2026, 12, 15), reference, "NOSSO-GPS",
    )


def _renumber(rows: list[str], number: int) -> list[str]:
    return [row[:3] + f"{number:04d}" + row[7:] for row in rows]


def test_santander_generate_batches_preserves_each_validated_lot():
    account = _santander_remittance((_santander_account(),))
    gps = _santander_remittance((_santander_gps(),))
    generator = pagfor.SantanderPagForGenerator()

    result = generator.generate_batches((account, gps))
    account_rows = generator.generate(account).content.decode("ascii").splitlines()
    gps_rows = generator.generate(gps).content.decode("ascii").splitlines()
    rows = result.content.decode("ascii").splitlines()

    assert result.errors == ()
    assert rows[0] == account_rows[0] == gps_rows[0]
    assert rows[1:-1] == _renumber(account_rows[1:-1], 1) + _renumber(gps_rows[1:-1], 2)
    assert rows[-1][17:29] == f"{2:06d}{len(rows):06d}"
    assert all(len(row) == 240 for row in rows)


def test_santander_generate_batches_preserves_retention_c_details():
    """Cobre o C de retenção ao renumerar o lote Santander no arquivo multilote."""
    retention = Cnab240Retention(income_tax=Decimal("1.23"), payment_account="CRED-ML-01")
    retained = _santander_remittance((SantanderRetentionPayment(_santander_account(), (retention,)),))
    gps = _santander_remittance((_santander_gps(),))
    generator = pagfor.SantanderPagForGenerator()

    result = generator.generate_batches((retained, gps))
    retained_rows = generator.generate(retained).content.decode("ascii").splitlines()
    gps_rows = generator.generate(gps).content.decode("ascii").splitlines()
    rows = result.content.decode("ascii").splitlines()

    assert result.errors == ()
    assert rows[1:-1] == _renumber(retained_rows[1:-1], 1) + _renumber(gps_rows[1:-1], 2)
    assert rows[4][8:14] == "00003C" and rows[4][127:147] == "CRED-ML-01".ljust(20)
    assert rows[-1][17:29] == f"{2:06d}{len(rows):06d}"


def test_santander_generate_batches_with_one_lot_is_the_existing_file():
    remittance = _santander_remittance((_santander_account(),))
    generator = pagfor.SantanderPagForGenerator()

    result = generator.generate_batches((remittance,))

    assert result.errors == ()
    assert result.content == generator.generate(remittance).content


def test_santander_generate_batches_rejects_a_later_invalid_lot_atomically():
    account = _santander_remittance((_santander_account(),))
    invalid = _santander_remittance((replace(_santander_gps("GPS-INVALID"), revenue_code="12A4"),))

    result = pagfor.SantanderPagForGenerator().generate_batches((account, invalid))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("revenue_code", "GPS-INVALID")]


def test_santander_generate_batches_rejects_different_file_context():
    account = _santander_remittance((_santander_account(),))
    other_sequence = replace(_santander_remittance((_santander_gps(),)), sequence=13)

    result = pagfor.SantanderPagForGenerator().generate_batches((account, other_sequence))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("sequence", None)]


def _sicoob_remittance(payments: tuple[object, ...]) -> PaymentRemittance:
    company = Company("Comércio CE", "01234567000189", BankAccount("756", "1234", "5", "318", "9"), "3984")
    return PaymentRemittance(company, 12, datetime(2026, 12, 10, 9, 3, 2), payments)


def _sicoob_account(reference: str = "NF-ML-01") -> AccountPayment:
    beneficiary = Beneficiary("João", "01234567890", BankAccount("756", "123", "4", "4567", "8", "X"))
    return AccountPayment(beneficiary, date(2026, 12, 15), Decimal("25.13"), reference, "000")


def _sicoob_gps(reference: str = "GPS-ML-01") -> GpsPayment:
    return GpsPayment(
        "2100", "CNPJ", "11222333000181", "Comércio CE", "122026",
        Decimal("100.25"), Decimal("0.75"), Decimal("1.00"), date(2026, 12, 15), reference, "",
    )


def test_sicoob_generate_batches_preserves_lots_and_tax_trailer_reserve():
    account = _sicoob_remittance((_sicoob_account(),))
    gps = _sicoob_remittance((_sicoob_gps(),))
    generator = pagfor.SicoobPagForGenerator()

    result = generator.generate_batches((account, gps))
    account_rows = generator.generate(account).content.decode("ascii").splitlines()
    gps_rows = generator.generate(gps).content.decode("ascii").splitlines()
    rows = result.content.decode("ascii").splitlines()

    assert result.errors == ()
    assert rows[0] == account_rows[0] == gps_rows[0]
    assert rows[1:-1] == _renumber(account_rows[1:-1], 1) + _renumber(gps_rows[1:-1], 2)
    assert rows[-1][17:29] == f"{2:06d}{len(rows):06d}"
    assert rows[-2][3:8] == "00025" and rows[-2][41:] == " " * 199


def test_sicoob_generate_batches_with_one_lot_is_the_existing_file():
    remittance = _sicoob_remittance((_sicoob_account(),))
    generator = pagfor.SicoobPagForGenerator()

    result = generator.generate_batches((remittance,))

    assert result.errors == ()
    assert result.content == generator.generate(remittance).content


def test_sicoob_generate_batches_rejects_a_later_invalid_lot_atomically():
    account = _sicoob_remittance((_sicoob_account(),))
    invalid = _sicoob_remittance((replace(_sicoob_gps("GPS-INVALID"), revenue_code="12A4"),))

    result = pagfor.SicoobPagForGenerator().generate_batches((account, invalid))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("revenue_code", "GPS-INVALID")]


def test_sicoob_generate_batches_rejects_different_file_context():
    account = _sicoob_remittance((_sicoob_account(),))
    other_time = replace(_sicoob_remittance((_sicoob_gps(),)), generated_at=datetime(2026, 12, 10, 9, 3, 3))

    result = pagfor.SicoobPagForGenerator().generate_batches((account, other_time))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("generated_at", None)]


def test_sicoob_generate_batches_preserves_the_acbr_darj_profile():
    darj = DarjPayment(
        "59", "01234567890", "José", "12345678", "ABC123", Decimal("10.75"), Decimal("0.22"),
        Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", date(2026, 12, 10), "", "",
    )
    company = Company("Empresa", "12345678000195", BankAccount("756", "1234", "5", "123456", "7"), "3984")
    remittance = PaymentRemittance(company, 12, datetime(2026, 12, 10, 9, 3, 2), (darj,), False)
    generator = pagfor.SicoobPagForGenerator()

    result = generator.generate_batches((remittance,), darj_profile="acbr_compatibility")

    assert result.errors == ()
    assert result.content == generator.generate(remittance, darj_profile="acbr_compatibility").content
    assert result.content.decode("ascii").splitlines()[-2][41:] == " " * 199


def _itau_remittance(payments: tuple[object, ...]) -> PaymentRemittance:
    company = Company("Comércio CE", "01234567000189", BankAccount("341", "1234", " ", "78901", "5"), "")
    return PaymentRemittance(company, 9, datetime(2026, 12, 10, 9, 3, 2), payments)


def _itau_account(reference: str = "NF-ML-01") -> AccountPayment:
    beneficiary = Beneficiary("João", "01234567890", BankAccount("341", "4321", " ", "112233", "7"))
    return AccountPayment(beneficiary, date(2026, 12, 15), Decimal("25.13"), reference, "000")


def _itau_concession(reference: str = "CON-ML-01", *, our_number: str = "") -> ConcessionPayment:
    return ConcessionPayment(
        "84610000000362700060002000102000000457986595", "Agua Sul", date(2026, 12, 20),
        date(2026, 12, 19), Decimal("36.27"), reference, our_number,
    )


def _itau_pix(reference: str = "PIX-ML-01") -> PixTransferPayment:
    return PixTransferPayment(
        IdentifiedParty("João", "01234567890"), date(2026, 12, 15), Decimal("25.13"), reference, "joao@example.com",
    )


def _itau_pix_qr(reference: str = "PIX-QR-ML-01") -> BoletoPayment:
    return BoletoPayment(
        "", "Loja Azul", date(2026, 12, 20), Decimal("25.13"), Decimal("0"), Decimal("0"),
        date(2026, 12, 15), Decimal("25.13"), reference, "",
        IdentifiedParty("Comércio CE", "01234567000189"), IdentifiedParty("Loja Azul", "98765432000101"),
        "pix.example.br/cob/123",
    )


def test_itau_generate_batches_preserves_each_non_pix_validated_lot():
    account = _itau_remittance((_itau_account(),))
    concession = _itau_remittance((_itau_concession(),))
    generator = pagfor.ItauPagForGenerator()

    result = generator.generate_batches((account, concession))
    account_rows = generator.generate(account).content.decode("ascii").splitlines()
    concession_rows = generator.generate(concession).content.decode("ascii").splitlines()
    rows = result.content.decode("ascii").splitlines()

    assert result.errors == ()
    assert rows[0] == account_rows[0] == concession_rows[0]
    assert rows[1:-1] == _renumber(account_rows[1:-1], 1) + _renumber(concession_rows[1:-1], 2)
    assert rows[-1][17:29] == f"{2:06d}{len(rows):06d}"
    assert rows[-1][29:] == " " * 211
    assert all(len(row) == 240 for row in rows)


def test_itau_generate_batches_with_one_lot_is_the_existing_file():
    remittance = _itau_remittance((_itau_account(),))
    generator = pagfor.ItauPagForGenerator()

    result = generator.generate_batches((remittance,))

    assert result.errors == ()
    assert result.content == generator.generate(remittance).content


def test_itau_generate_batches_with_one_conventional_payroll_lot_is_the_existing_file():
    remittance = _itau_remittance((ItauPayrollPayment(_itau_account("FOLHA-ML-01")),))
    generator = pagfor.ItauPagForGenerator()

    result = generator.generate_batches((remittance,))

    assert result.errors == ()
    assert result.content == generator.generate(remittance).content


def test_itau_generate_batches_rejects_a_later_invalid_lot_atomically():
    account = _itau_remittance((_itau_account(),))
    invalid = _itau_remittance((_itau_concession("CON-INVALID", our_number="123"),))

    result = pagfor.ItauPagForGenerator().generate_batches((account, invalid))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("our_number", "CON-INVALID")]


def test_itau_generate_batches_rejects_different_file_context():
    account = _itau_remittance((_itau_account(),))
    other_sequence = replace(_itau_remittance((_itau_concession(),)), sequence=10)

    result = pagfor.ItauPagForGenerator().generate_batches((account, other_sequence))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("sequence", None)]


def test_itau_generate_batches_rejects_pix_with_other_payment_forms():
    account = _itau_remittance((_itau_account(),))
    pix = _itau_remittance((_itau_pix(),))

    result = pagfor.ItauPagForGenerator().generate_batches((account, pix))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("remittances", None)]


def test_itau_generate_batches_rejects_pix_qr_with_other_payment_forms():
    account = _itau_remittance((_itau_account(),))
    pix_qr = _itau_remittance((_itau_pix_qr(),))

    result = pagfor.ItauPagForGenerator().generate_batches((account, pix_qr))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("remittances", None)]


def test_itau_generate_batches_keeps_pix_in_a_dedicated_multilot_file():
    first = _itau_remittance((_itau_pix(),))
    second = _itau_remittance((_itau_pix("PIX-ML-02"),))
    generator = pagfor.ItauPagForGenerator()

    result = generator.generate_batches((first, second))
    rows = result.content.decode("ascii").splitlines()

    assert result.errors == ()
    assert [row[3:7] for row in rows[1:-1]] == ["0001"] * 4 + ["0002"] * 4
    assert rows[-1][17:29] == f"{2:06d}{len(rows):06d}"


def test_itau_generate_batches_keeps_pix_transfer_and_qr_together():
    transfer = _itau_remittance((_itau_pix(),))
    qr = _itau_remittance((_itau_pix_qr(),))

    result = pagfor.ItauPagForGenerator().generate_batches((transfer, qr))
    rows = result.content.decode("ascii").splitlines()

    assert result.errors == ()
    assert rows[1][11:13] == "45" and rows[5][11:13] == "47"
    assert [row[3:7] for row in rows[1:-1]] == ["0001"] * 4 + ["0002"] * 4


def _bradesco_remittance(payments: tuple[object, ...]) -> PaymentRemittance:
    company = Company(
        "Serviços do Ceará", "01234567000189", BankAccount("237", "123", "X", "45678", "9", "2"), "Cv-123",
    )
    return PaymentRemittance(company, 7, datetime(2026, 12, 10, 9, 3, 2), payments)


def _bradesco_account(reference: str = "NF-ML-01") -> AccountPayment:
    beneficiary = Beneficiary("Comércio Azul", "01234567890", BankAccount("237", "12", "3", "456", "X"))
    return AccountPayment(beneficiary, date(2026, 12, 15), Decimal("123.45"), reference, "000")


def _bradesco_gps(reference: str = "GPS-ML-01") -> GpsPayment:
    return GpsPayment(
        "2100", "CNPJ", "12345678000195", "João Previdência", "112026", Decimal("120"), Decimal("2"),
        Decimal("1.45"), date(2026, 12, 18), reference, "",
    )


def _bradesco_pix(reference: str = "PIX-ML-01") -> PixTransferPayment:
    beneficiary = Beneficiary("José", "01234567890", BankAccount("001", "34", "X", "765", "2", account_type="01"))
    return PixTransferPayment(
        beneficiary, date(2026, 12, 15), Decimal("5.30"), reference, "chave@example.com", ispb="00000000",
    )


def _bradesco_pix_qr(reference: str = "PIX-QR-ML-01") -> BoletoPayment:
    return BoletoPayment(
        "2379" + "1" * 40, "Indústria Azul", date(2026, 12, 20), Decimal("18.50"), Decimal("2.00"),
        Decimal("0.35"), date(2026, 12, 16), Decimal("16.85"), reference, "brA-123",
        IdentifiedParty("Pagador", "01234567000189"), IdentifiedParty("Beneficiário", "01234567890"), "chave@example.com",
    )


def _bradesco_darj_remittance(reference: str = "DARJ-ML-01") -> PaymentRemittance:
    payment = DarjPayment(
        "59", "01234567890", "José", "12345678", "ABC123", Decimal("10.75"), Decimal("0.22"),
        Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", date(2026, 12, 10), reference, "",
    )
    return _bradesco_remittance((payment,))


def test_bradesco_generate_batches_preserves_each_validated_lot():
    account = _bradesco_remittance((_bradesco_account(),))
    gps = _bradesco_remittance((_bradesco_gps(),))
    generator = pagfor.BradescoPagForGenerator()

    result = generator.generate_batches((account, gps))
    account_rows = generator.generate(account).content.decode("ascii").splitlines()
    gps_rows = generator.generate(gps).content.decode("ascii").splitlines()
    rows = result.content.decode("ascii").splitlines()

    assert result.errors == ()
    assert rows[0] == account_rows[0] == gps_rows[0]
    assert rows[1:-1] == _renumber(account_rows[1:-1], 1) + _renumber(gps_rows[1:-1], 2)
    assert rows[-1][17:29] == f"{2:06d}{len(rows):06d}"
    assert rows[-1][29:] == "000000" + " " * 205
    assert all(len(row) == 240 for row in rows)


def test_bradesco_generate_batches_with_one_lot_is_the_existing_file():
    remittance = _bradesco_remittance((_bradesco_account(),))
    generator = pagfor.BradescoPagForGenerator()

    result = generator.generate_batches((remittance,))

    assert result.errors == ()
    assert result.content == generator.generate(remittance).content


def test_bradesco_generate_batches_rejects_a_later_invalid_lot_atomically():
    account = _bradesco_remittance((_bradesco_account(),))
    invalid = _bradesco_remittance((replace(_bradesco_gps("GPS-INVALID"), revenue_code="12A4"),))

    result = pagfor.BradescoPagForGenerator().generate_batches((account, invalid))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("revenue_code", "GPS-INVALID")]


def test_bradesco_generate_batches_rejects_different_file_context():
    account = _bradesco_remittance((_bradesco_account(),))
    other_sequence = replace(_bradesco_remittance((_bradesco_gps(),)), sequence=8)

    result = pagfor.BradescoPagForGenerator().generate_batches((account, other_sequence))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("sequence", None)]


@pytest.mark.parametrize("pix_first", [False, True])
def test_bradesco_generate_batches_rejects_pix_with_non_pix_atomically(pix_first: bool):
    account = _bradesco_remittance((_bradesco_account(),))
    pix = _bradesco_remittance((_bradesco_pix(),))

    result = pagfor.BradescoPagForGenerator().generate_batches((pix, account) if pix_first else (account, pix))

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("remittances", None)]
    assert result.errors[0].message == "Separe os lotes Pix das demais formas de pagamento."


def test_bradesco_generate_batches_keeps_pix_transfer_and_qr_together():
    transfer = _bradesco_remittance((_bradesco_pix(),))
    qr = _bradesco_remittance((_bradesco_pix_qr(),))

    result = pagfor.BradescoPagForGenerator().generate_batches((transfer, qr))
    rows = result.content.decode("ascii").splitlines()

    assert result.errors == ()
    assert rows[1][11:13] == "45" and rows[5][11:13] == "47"
    assert [row[3:7] for row in rows[1:-1]] == ["0001"] * 4 + ["0002"] * 4


def test_bradesco_generate_batches_preserves_the_acbr_darj_profile():
    first = _bradesco_darj_remittance()
    second = _bradesco_darj_remittance("DARJ-ML-02")
    generator = pagfor.BradescoPagForGenerator()

    result = generator.generate_batches((first, second), darj_profile="acbr_compatibility")
    first_rows = generator.generate(first, darj_profile="acbr_compatibility").content.decode("ascii").splitlines()
    second_rows = generator.generate(second, darj_profile="acbr_compatibility").content.decode("ascii").splitlines()
    rows = result.content.decode("ascii").splitlines()

    assert result.errors == ()
    assert rows[1:-1] == _renumber(first_rows[1:-1], 1) + _renumber(second_rows[1:-1], 2)
    assert rows[-1][29:] == "000000" + " " * 205


def test_bradesco_generate_batches_rejects_dda_with_the_acbr_darj_profile():
    result = pagfor.BradescoPagForGenerator().generate_batches(
        (_bradesco_darj_remittance(),), dda=True, darj_profile="acbr_compatibility",
    )

    assert result.content is None
    assert [(error.field, error.reference) for error in result.errors] == [("dda", None)]
