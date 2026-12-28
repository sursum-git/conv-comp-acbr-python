"""Gera uma remessa SISPAG Itaú com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment,
    FGTSPayment, GnrePayment, GpsPayment, IdentifiedParty, IpvaPayment, ItauPagForGenerator, ItauScheduleInstruction,
    ItauElectronicInvoicePayment, ItauInvoice, ItauInvoicePayment, ItauOrderPayment, ItauPayrollPayment, ItauSalaryCardPayment, PaymentRemittance,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_itau.rem"))
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--boleto", action="store_true", help="Pagar boleto Itaú")
    operation.add_argument("--pix", action="store_true", help="Pagar QR Pix")
    operation.add_argument("--concessionaria", action="store_true", help="Pagar conta de concessionária")
    operation.add_argument("--gnre", action="store_true", help="Gerar GNRE paulista com nota fiscal")
    operation.add_argument("--gps", action="store_true", help="Gerar guia de Previdência Social em um segmento N")
    operation.add_argument("--ipva", action="store_true", help="Gerar guia de IPVA paulista com desconto")
    operation.add_argument("--fgts", action="store_true", help="Gerar remessa de FGTS com código de barras")
    operation.add_argument("--folha", action="store_true", help="Gerar folha convencional Itaú")
    operation.add_argument("--cartao-salario", action="store_true", help="Gerar folha Itaú por Cartão Salário")
    operation.add_argument("--faturas", action="store_true", help="Gerar pagamento com demonstrativo de faturas")
    operation.add_argument("--liquidacao-nota", action="store_true", help="Gerar liquidação eletrônica de nota fiscal forma 32")
    operation.add_argument("--ordem-pagamento", action="store_true", help="Gerar Ordem de Pagamento à disposição")
    operation.add_argument("--ted-ispb", action="store_true", help="Gerar TED Itaú para corretora por ISPB")
    operation.add_argument("--alterar-valor", action="store_true", help="Alterar o valor de um agendamento")
    args = parser.parse_args()
    company = Company(
        name="Comércio Modelo", tax_id="12345678000195",
        bank_account=BankAccount("341", "1234", " ", "12345", "6"), agreement_code="",
    )
    beneficiary = Beneficiary(
        name="Fornecedor Exemplo", tax_id="01234567890", bank_account=BankAccount("341", "4321", " ", "54321", "7"),
    )
    day = date(2026, 12, 18)
    if args.alterar_valor:
        payment = ItauScheduleInstruction(
            "01", "AGENDAMENTO-42", "change_amount", new_payment_amount=Decimal("125.50"),
        )
    elif args.fgts:
        payment = FGTSPayment(
            revenue_code="115", contributor_type="CNPJ", contributor_id=company.tax_id,
            contributor_name="Comercio Modelo", barcode="85800000001000000000000000000000000000000000",
            fgts_identifier="1234567890123456", seal_number="123456789", seal_digit="05",
            payment_date=day, payment_amount=Decimal("100.00"), payer_reference="fgts-42",
        )
    elif args.ipva:
        payment = IpvaPayment(
            revenue_code="", taxpayer_tax_id=company.tax_id, taxpayer_name="Comercio Modelo",
            exercise="2026", renavam="", new_renavam="12345678901", state="SP",
            municipality="123", plate="ABC1D23", payment_option="1", amount=Decimal("90.00"),
            discount=Decimal("10.00"), due_date=day, payment_date=day, payer_reference="ipva-42", our_number="",
        )
    elif args.gps:
        payment = GpsPayment(
            revenue_code="2100", contributor_type="CNPJ", contributor_id=company.tax_id,
            contributor_name="Empresa Exemplo", competence="112026", tax_amount=Decimal("120.00"),
            other_entities_amount=Decimal("10.00"), monetary_update_amount=Decimal("1.50"),
            payment_date=day, payer_reference="gps-42", our_number="",
        )
    elif args.concessionaria:
        payment = ConcessionPayment(
            "84610000000362700060002000102000000457986595", "Agua Exemplo", day, day,
            Decimal("36.27"), "fat-42",
        )
    elif args.gnre:
        payment = GnrePayment(
            "85620000000362700000000000000000000000000000", "Comercio Modelo", day, day,
            Decimal("36.27"), "gnre-42", "SP", "10009.9", "42",
        )
    elif args.boleto or args.pix:
        payment = BoletoPayment(
            "" if args.pix else "34196166700000123451101234567880057123457000",
            beneficiary.name, day, Decimal("123.45"), Decimal("0"), Decimal("0"), day,
            Decimal("123.45"), "nf-42", "", IdentifiedParty(company.name, company.tax_id),
            IdentifiedParty(beneficiary.name, beneficiary.tax_id),
            pix_key="pix.example.org/cob/A42" if args.pix else None,
        )
    elif args.liquidacao_nota:
        payment = ItauElectronicInvoicePayment(beneficiary, day, Decimal("123.45"), "NF-42", "2", "12345678")
    elif args.faturas:
        payment = ItauInvoicePayment(
            AccountPayment(beneficiary, day, Decimal("123.45"), "NF-42", "000"),
            (ItauInvoice("FAT-42", day, Decimal("123.45"), csll=Decimal("1.23"), pis=Decimal("0.80")),),
        )
    elif args.ordem_pagamento:
        payment = ItauOrderPayment(
            IdentifiedParty("Favorecido da OP", "01234567890"), "4321", day, Decimal("123.45"), "op-42",
        )
    elif args.ted_ispb:
        broker = Beneficiary(
            "Corretora Exemplo", "01234567890", BankAccount("001", "321", "X", "1234567890", "1"),
        )
        payment = AccountPayment(
            broker, day, Decimal("123.45"), "TED-ISPB-42", "888", transfer_method="TED",
            transfer_code="00005", ispb="01234567",
        )
    elif args.folha:
        payment = ItauPayrollPayment(AccountPayment(beneficiary, day, Decimal("123.45"), "folha-42", "000"))
    elif args.cartao_salario:
        payment = ItauSalaryCardPayment(AccountPayment(beneficiary, day, Decimal("123.45"), "salario-42", "000"))
    else:
        payment = AccountPayment(beneficiary, day, Decimal("123.45"), "NF-42", "000")
    remittance = PaymentRemittance(company, 1, datetime(2026, 12, 17, 9, 30), (payment,))
    result = ItauPagForGenerator().generate(remittance)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
