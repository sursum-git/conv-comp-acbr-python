"""Dados fictícios compartilhados pelos exemplos de tributos federais PagFor."""

from datetime import date
from decimal import Decimal

from pagfor import Company, DarfPayment, DarfSimplesPayment, GpsPayment


def federal_tax_payment(kind: str, company: Company, payment_date: date):
    """Cria uma GPS, DARF ou DARF Simples de demonstração."""
    if kind == "gps":
        return GpsPayment(
            "2100", "CNPJ", company.tax_id, company.name, "112026", Decimal("14.30"),
            Decimal("1.70"), Decimal("0.25"), payment_date, "GPS-100", "",
        )
    if kind == "darf":
        return DarfPayment(
            "0561", company.tax_id, company.name, date(2026, 11, 30), "00000000000012345",
            Decimal("20.00"), Decimal("0.30"), Decimal("0.20"), date(2026, 12, 12), payment_date,
            "DARF-100", "",
        )
    if kind == "darf-simples":
        return DarfSimplesPayment(
            company.tax_id, company.name, date(2026, 11, 30), Decimal("10000.00"), Decimal("6.00"),
            Decimal("600.00"), Decimal("1.20"), Decimal("0.80"), payment_date, "DAS-100", "",
        )
    raise ValueError(f"Tributo de exemplo desconhecido: {kind}")
