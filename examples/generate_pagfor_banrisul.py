"""Gera uma remessa Banrisul de pagamentos, OP, Pix QR, arrecadação ou tributos fictícios."""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment, BankAccount, BanrisulOrderPayment, BanrisulPagForGenerator, Beneficiary, BoletoPayment,
    Company, ConcessionPayment, DarfPayment, DarfSimplesPayment, DarjPayment, GpsPayment, IdentifiedParty, PaymentRemittance,
    PixTransferPayment, PostalAddress,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", nargs="?", type=Path, default=Path("pagamentos_banrisul.rem"))
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--boleto", action="store_true", help="Gerar um boleto de outro banco.")
    modes.add_argument("--op", action="store_true", help="Gerar uma Ordem de Pagamento à disposição.")
    modes.add_argument("--pix-ispb", action="store_true", help="Gerar um Pix B05 por dados bancários e ISPB.")
    modes.add_argument("--pix-conta-pagamento", action="store_true", help="Gerar Pix para instituição de pagamento.")
    modes.add_argument("--pix-qr", action="store_true", help="Gerar uma cobrança Pix por QR Code.")
    modes.add_argument("--concessionaria", action="store_true", help="Gerar uma conta de arrecadação.")
    modes.add_argument("--cancelar-concessionaria", action="store_true", help="Gerar a exclusão de uma conta agendada.")
    modes.add_argument("--cancelar-transferencia", action="store_true", help="Gerar a exclusão de crédito ou Pix agendado.")
    modes.add_argument("--cancelar-boleto", action="store_true", help="Gerar a exclusão de um boleto agendado.")
    modes.add_argument("--gps", action="store_true", help="Gerar uma GPS sem código de barras.")
    modes.add_argument("--darf", action="store_true", help="Gerar um DARF normal sem código de barras.")
    modes.add_argument("--darf-simples", action="store_true", help="Gerar um DARF Simples sem código de barras.")
    modes.add_argument("--darj-acbr", action="store_true", help="Gerar DARJ no perfil de compatibilidade ACBr, sujeito a homologação.")
    args = parser.parse_args()
    company = Company("Empresa Exemplo", "12345678000195", BankAccount("041", "1234", "0", "5378", "6"), "0142")
    day = date(2026, 12, 15)
    if args.boleto or args.cancelar_boleto:
        beneficiary = IdentifiedParty("Fornecedor Exemplo", "01234567890")
        payment = BoletoPayment(
            "34191000000000000001234567890123456789012345" if args.cancelar_boleto else "3419" + "0" * 40,
            beneficiary.name, day, Decimal("19.95"), Decimal("0"), Decimal("0"),
            day, Decimal("19.95"), "NF-100", "", IdentifiedParty(company.name, company.tax_id), beneficiary,
        )
    elif args.op:
        payment = BanrisulOrderPayment(
            beneficiary=IdentifiedParty("Favorecido Exemplo", "01234567890"),
            withdrawal_branch="4321",
            address=PostalAddress(
                street="Rua Exemplo", number="100", complement="Sala 1", neighborhood="Centro",
                city="Porto Alegre", postal_code="90000000", state="RS",
            ),
            due_date=date(2026, 12, 20),
            nominal_amount=Decimal("19.95"),
            payment_date=day,
            payment_amount=Decimal("19.95"),
            reference="OP-100",
        )
    elif args.pix_conta_pagamento:
        beneficiary = Beneficiary(
            "Fornecedor Exemplo", "01234567890",
            BankAccount("341", "4321", "0", "321", "5", account_type="02",
                        payment_account_number="12345678901234567890"),
        )
        payment = PixTransferPayment(beneficiary, day, Decimal("19.95"), "PIX-IP-100", pix_key=None)
    elif args.pix_ispb:
        beneficiary = Beneficiary(
            "Fornecedor Exemplo", "01234567890", BankAccount("341", "4321", "0", "321", "5", account_type="01"),
        )
        payment = PixTransferPayment(
            beneficiary, day, Decimal("19.95"), "PIX-ISPB-100", pix_key=None, ispb="01234567",
        )
    elif args.pix_qr:
        payment = BoletoPayment(
            "", "", day, Decimal("19.95"), Decimal("0"), Decimal("0"), day, Decimal("19.95"),
            "PIX-100", "", IdentifiedParty(company.name, company.tax_id), IdentifiedParty("", ""),
            pix_key="financeiro@exemplo.com", pix_txid="TXID-EXEMPLO",
        )
    elif args.gps:
        payment = GpsPayment(
            "2100", "CNPJ", company.tax_id, company.name, "112026", Decimal("19.95"), Decimal("0"),
            Decimal("0"), day, "GPS-100", "",
        )
    elif args.darf:
        payment = DarfPayment(
            "0561", company.tax_id, company.name, date(2026, 11, 30), "00000000000012345",
            Decimal("19.95"), Decimal("0"), Decimal("0"), day, day, "DARF-100", "",
        )
    elif args.darf_simples:
        payment = DarfSimplesPayment(
            company.tax_id, company.name, date(2026, 11, 30), Decimal("1000.00"), Decimal("6.00"),
            Decimal("60.00"), Decimal("0"), Decimal("0"), day, "DAS-100", "",
        )
    elif args.darj_acbr:
        payment = DarjPayment(
            "59", "01234567890", "Contribuinte Exemplo", "12345678", "ABC123", Decimal("10.75"),
            Decimal("0.22"), Decimal("1.03"), Decimal("0.34"), date(2026, 12, 20), "3", day, "DARJ-100", "",
        )
    elif args.concessionaria or args.cancelar_concessionaria:
        payment = ConcessionPayment(
            "8263" + "00000001995" + "0" * 29, "Companhia de Água", day, day, Decimal("19.95"), "AGUA-100",
            "NOSSO-100" if args.cancelar_concessionaria else "",
        )
    else:
        beneficiary = Beneficiary("Fornecedor Exemplo", "01234567890", BankAccount("041", "4321", "0", "321", "5"))
        payment = AccountPayment(beneficiary, day, Decimal("19.95"), "NF-100", "000")
    remittance = PaymentRemittance(
        company, 2 if args.cancelar_concessionaria or args.cancelar_transferencia or args.cancelar_boleto else 1,
        datetime(2026, 12, 14, 10, 0), (payment,),
    )
    generator = BanrisulPagForGenerator()
    if args.cancelar_concessionaria:
        result = generator.generate_concession_cancellation(
            remittance, original_agreement_code=company.agreement_code, last_file_sequence=1,
        )
    elif args.cancelar_transferencia:
        result = generator.generate_transfer_cancellation(
            remittance, original_agreement_code=company.agreement_code, last_file_sequence=1,
        )
    elif args.cancelar_boleto:
        result = generator.generate_boleto_cancellation(
            remittance, original_agreement_code=company.agreement_code, last_file_sequence=1,
        )
    else:
        result = generator.generate(remittance, darj_profile="acbr_compatibility") if args.darj_acbr else generator.generate(remittance)
    if result.content is None:
        raise SystemExit("\n".join(f"{error.field}: {error.message}" for error in result.errors))
    args.saida.write_bytes(result.content)


if __name__ == "__main__":
    main()
