"""Gera uma remessa PagFor Banco do Brasil com dados fictícios.

Com o pacote deste repositório instalado, execute
`python examples/generate_pagfor_banco_do_brasil.py` a partir da raiz do projeto.
O arquivo é gravado no diretório corrente.
"""

import argparse
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment,
    BankAccount,
    Beneficiary,
    Company,
    ConcessionPayment,
    PagForGenerator,
    PaymentRemittance,
)


def example_transfer() -> AccountPayment:
    beneficiary = Beneficiary(
        name="Fornecedor Modelo",
        tax_id="98765432000198",
        bank_account=BankAccount(
            bank_code="237",
            branch_number="4321",
            branch_digit="0",
            account_number="654321",
            account_digit="2",
        ),
    )
    return AccountPayment(
        beneficiary=beneficiary,
        payment_date=date(2027, 1, 15),
        amount=Decimal("1250.00"),
        reference="NF-123",
        clearing_house_code="018",
        transfer_method="TED",
        transfer_code="00010",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--concessionaria", type=Path, metavar="ARQUIVO", help="Gera uma conta de água de exemplo.")
    args = parser.parse_args()
    company = Company(
        name="Indústria Modelo",
        tax_id="12345678000195",
        bank_account=BankAccount("001", "1234", "5", "123456", "7"),
        agreement_code="123456789",
    )
    if args.concessionaria:
        payment = ConcessionPayment(
            barcode="82630000012500000000000000000000000000000000",
            concessionaire_name="Companhia de Água", due_date=date(2027, 1, 20),
            payment_date=date(2027, 1, 15), payment_amount=Decimal("1250.00"), payer_reference="AGUA-001",
        )
    else:
        payment = example_transfer()
    remittance = PaymentRemittance(
        company=company,
        sequence=1,
        generated_at=datetime(2027, 1, 14, 9, 30),
        payments=(payment,),
        test_mode=True,
    )

    result = PagForGenerator().generate(remittance)
    diagnostics = result.errors + result.warnings
    if diagnostics:
        details = "\n".join(f"{item.code}: {item.message}" for item in diagnostics)
        raise SystemExit(f"Falha na geração da remessa PagFor Banco do Brasil.\n{details}")
    if result.content is None:
        raise SystemExit("A geração da remessa PagFor Banco do Brasil retornou sem conteúdo.")
    output = args.concessionaria or Path("pagamentos_bb.rem")
    output.write_bytes(result.content)


if __name__ == "__main__":
    main()
