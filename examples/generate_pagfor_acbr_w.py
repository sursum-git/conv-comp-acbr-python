"""Exemplo fictício de W informativo. Confirme o aceite com o banco antes do envio."""

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
import sys

from pagfor import (AcbrInformativeW, AcbrInformativeWGenerator, BankAccount, Company,
                    ConcessionPayment, PaymentRemittance, SantanderPagForGenerator)


def main() -> None:
    company = Company("Empresa Exemplo", "12345678000195", BankAccount("033", "1234", "5", "318", "9"),
                      "00331234000000003984")
    payment = ConcessionPayment("82640000000112500000000000000000000000000001", "Agua Exemplo",
                                date(2026, 12, 20), date(2026, 12, 15), Decimal("11.25"), "GUIA-1")
    remit = PaymentRemittance(company, 1, datetime(2026, 12, 14, 10, 0), (payment,))
    info = AcbrInformativeW(1, "1", "Texto complementar", information_3="Identificador interno")
    result = AcbrInformativeWGenerator(SantanderPagForGenerator()).generate(remit, information=((info,),))
    if result.errors:
        raise SystemExit("; ".join(error.message for error in result.errors))
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("pagfor_exemplo_w.rem")
    path.write_bytes(result.content)
    print(f"Arquivo gerado: {path}")


if __name__ == "__main__":
    main()
