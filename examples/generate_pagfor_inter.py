"""Gera uma remessa fictícia de conta, Pix, concessionária ou tributo do Banco Inter."""

import argparse
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment, DarfPayment, DarfSimplesPayment,
    DarjPayment, GpsPayment, IdentifiedParty, InterPagForGenerator, PaymentRemittance, PixTransferPayment, PostalAddress,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_inter.rem"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--concessionaria", action="store_true", help="Gerar uma conta de água no segmento O.")
    mode.add_argument("--pix-dados-bancarios", action="store_true", help="Gerar um Pix B05 por dados bancários.")
    mode.add_argument("--multilote-pix", action="store_true", help="Gerar dois lotes Pix no mesmo arquivo.")
    mode.add_argument("--multilote-atual", action="store_true", help="Gerar conta, boleto, arrecadação e Pix no arquivo Inter 107.")
    mode.add_argument("--tributo", choices=("gps", "darf", "darf-simples"), help="Gerar uma guia N1, N2 ou N3.")
    mode.add_argument("--darj-acbr", action="store_true", help="Gerar uma guia DARJ N8 de compatibilidade ACBr.")
    args = parser.parse_args()
    company = Company("Empresa Exemplo", "12345678000195", BankAccount("077", "1", "9", "12345", "6"), "")
    if args.tributo == "gps":
        payment = GpsPayment(
            "2100", "NIT_PIS_PASEP", "12345678901", "Empresa Exemplo", "112026", Decimal("14.30"),
            Decimal("1.70"), Decimal("0.25"), date(2026, 12, 15), "GPS-100", "BANCO-100",
        )
    elif args.tributo == "darf":
        payment = DarfPayment(
            "0561", "12345678000195", "Empresa Exemplo", date(2026, 11, 30), "00000000000012345",
            Decimal("20.00"), Decimal("0.30"), Decimal("0.20"), date(2026, 12, 12), date(2026, 12, 15),
            "DARF-100", "BANCO-101",
        )
    elif args.tributo == "darf-simples":
        payment = DarfSimplesPayment(
            "12345678000195", "Empresa Exemplo", date(2026, 11, 30), Decimal("10000.00"), Decimal("6.00"),
            Decimal("600.00"), Decimal("1.20"), Decimal("0.80"), date(2026, 12, 15), "DAS-100", "BANCO-102",
        )
    elif args.darj_acbr:
        payment = DarjPayment(
            "59", "01234567890", "Empresa Exemplo", "12345678", "ABC123", Decimal("10.75"), Decimal("0.22"),
            Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", date(2026, 12, 15), "DARJ-100", "BANCO-103",
        )
    elif args.pix_dados_bancarios or args.multilote_pix:
        supplier = Beneficiary(
            "Fornecedor Pix", "12345678000195", BankAccount("341", "1234", "5", "23456", "7", None, "01"),
        )
        payment = PixTransferPayment(
            supplier, date(2026, 12, 15), Decimal("19.95"), "Pix Dados 1", None,
            pix_txid="TXID EXEMPLO", ispb="01234567",
        )
    elif args.concessionaria:
        payment = ConcessionPayment(
            barcode="82640000000112500000000000000000000000000001", concessionaire_name="Água Exemplo",
            due_date=date(2026, 12, 20), payment_date=date(2026, 12, 15), payment_amount=Decimal("11.25"),
            payer_reference="Agua-Dezembro",
        )
    else:
        supplier = Beneficiary("Fornecedor Exemplo", "01234567890", BankAccount("077", "1", "9", "23456", "7"))
        payment = AccountPayment(supplier, date(2026, 12, 15), Decimal("19.95"), "NF-100", "000")
    remittance = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (payment,))
    generator = InterPagForGenerator()
    if args.multilote_atual:
        payer = IdentifiedParty(company.name, company.tax_id)
        supplier = IdentifiedParty("Fornecedor", "01234567890")
        boleto = BoletoPayment("341" + "9" * 41, "Fornecedor", date(2026, 12, 20), Decimal("20.00"),
                               Decimal("0"), Decimal("0"), date(2026, 12, 15), Decimal("20.00"),
                               "123", "456", payer, supplier)
        concession = ConcessionPayment("82640000000112500000000000000000000000000001", "Agua Exemplo",
                                       date(2026, 12, 20), date(2026, 12, 15), Decimal("11.25"), "GUIA-1")
        pix = PixTransferPayment(supplier, date(2026, 12, 15), Decimal("10.00"), "PIX 1", "01234567890")
        address = PostalAddress("Rua Exemplo", "10", "Sao Paulo", "01001000", "SP")
        company_address = PostalAddress("Av Empresa", "500", "Sao Paulo", "01001000", "SP")
        lots = (remittance, replace(remittance, payments=(boleto,)),
                replace(remittance, payments=(concession,)), replace(remittance, payments=(pix,)))
        result = generator.generate_batches(lots, layout="current_107",
                                            boleto_documents=(None, ("987654321",), None, None),
                                            beneficiary_addresses=((address,), None, None, None),
                                            company_addresses=(company_address,) * 4)
    elif args.multilote_pix:
        second = replace(remittance, payments=(replace(payment, reference="Pix Dados 2"),))
        result = generator.generate_batches((remittance, second))
    else:
        result = generator.generate(
            remittance, tax_profile="acbr_compatibility" if args.tributo else None,
            darj_profile="acbr_compatibility" if args.darj_acbr else None,
        )
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
