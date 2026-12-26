"""Gera uma remessa Safra de fornecedor, folha, boleto ou QR Pix com dados fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment,
                    DarjPayment, IdentifiedParty, PaymentRemittance, PostalAddress, SafraPagForGenerator,
                    SafraPayrollPayment)
from _pagfor_federal_tax import federal_tax_payment


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_safra.rem"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--boleto", action="store_true", help="Gerar boleto emitido pelo Safra.")
    mode.add_argument("--pix", action="store_true", help="Gerar cobrança Pix por QR Code.")
    mode.add_argument("--folha", action="store_true", help="Gerar inclusão de folha Produto 590.")
    mode.add_argument("--concessionaria", action="store_true", help="Gerar O no perfil de compatibilidade ACBr.")
    mode.add_argument("--tributo", choices=("gps", "darf", "darf-simples"), help="Gera N1, N2 ou N3 ACBr.")
    mode.add_argument("--darj-acbr", action="store_true", help="Gera N8 DARJ de compatibilidade ACBr.")
    parser.add_argument("--servico", default="22", help="Código de serviço ACBr para --concessionaria.")
    parser.add_argument("--forma", default="11", help="Forma de lançamento ACBr para --concessionaria.")
    args = parser.parse_args()
    origin = BankAccount("422", "123", " ", "45678", "2", account_type="01")
    company = Company("Empresa Exemplo", "12345678000195", origin, "CONV-01")
    payment_date, amount = date(2026, 12, 15), Decimal("19.95")
    options = {}
    if args.tributo:
        payment = federal_tax_payment(args.tributo, company, payment_date)
        options = {"tax_profile": "acbr_compatibility"}
    elif args.darj_acbr:
        payment = DarjPayment(
            "59", "01234567890", "Contribuinte Exemplo", "12345678", "ABC123", Decimal("10.75"),
            Decimal("0.22"), Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", payment_date, "", "",
        )
        options = {"darj_profile": "acbr_compatibility"}
    elif args.folha:
        employee = Beneficiary("Empregado Exemplo", "01234567890", BankAccount("422", "12", " ", "9876", "3"))
        payment = SafraPayrollPayment(
            AccountPayment(employee, payment_date, amount, "Folha-100", "000"),
            PostalAddress("Rua Exemplo", "1", "São Paulo", "01001001", "SP", "Sala 1", "Centro"),
            "MAT-100", "empregado@example.com", "11987654321",
        )
    elif args.boleto or args.pix:
        supplier = IdentifiedParty("Fornecedor Exemplo", "01234567890")
        payment = BoletoPayment(
            barcode="" if args.pix else "4229" + "0" * 40, beneficiary_name=supplier.name,
            due_date=None if args.pix else payment_date, title_amount=Decimal(0) if args.pix else amount,
            discount=Decimal(0), addition=Decimal(0), payment_date=payment_date, payment_amount=amount,
            payer_reference="NF-100", our_number="", payer=IdentifiedParty(company.name, company.tax_id),
            beneficiary=supplier, pix_key="exemplo@example.com" if args.pix else None,
        )
    elif args.concessionaria:
        payment = ConcessionPayment(
            "82680000000180700010000000000000000000000001", "Água Exemplo",
            payment_date, payment_date, amount, "Conta-100",
        )
        options = {
            "concession_profile": "acbr_compatibility",
            "concession_service": args.servico,
            "concession_form": args.forma,
        }
    else:
        supplier = Beneficiary("Fornecedor Exemplo", "01234567890", BankAccount("422", "12", "9", "9876", "3"))
        payment = AccountPayment(supplier, payment_date, amount, "NF-100", "000")
    remittance = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (payment,))
    generator = SafraPagForGenerator()
    result = generator.generate_payroll(remittance) if args.folha else generator.generate(remittance, **options)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
