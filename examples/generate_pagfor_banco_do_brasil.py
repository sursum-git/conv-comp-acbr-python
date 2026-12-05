"""Gera uma remessa PagFor Banco do Brasil com dados fictícios.

Com o pacote deste repositório instalado, execute
`python examples/generate_pagfor_banco_do_brasil.py` a partir da raiz do projeto.
O arquivo é gravado no diretório corrente.
"""

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pagfor import (
    AccountPayment,
    BankAccount,
    Beneficiary,
    Company,
    PagForGenerator,
    PaymentRemittance,
)


def main() -> None:
    company = Company(
        name="Indústria Modelo",
        tax_id="12345678000195",
        bank_account=BankAccount(
            bank_code="001",
            branch_number="1234",
            branch_digit="5",
            account_number="123456",
            account_digit="7",
        ),
        agreement_code="123456789",
    )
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
    payment = AccountPayment(
        beneficiary=beneficiary,
        payment_date=date(2027, 1, 15),
        amount=Decimal("1250.00"),
        reference="NF-123",
        clearing_house_code="018",
        transfer_method="TED",
        transfer_code="00010",
    )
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
    Path("pagamentos_bb.rem").write_bytes(result.content)


if __name__ == "__main__":
    main()
