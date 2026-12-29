"""Utilitários para conferência de retornos ACBr de modalidades distintas."""

from collections import defaultdict

from ._acbr_account_return import _batch as _account_batch
from ._acbr_boleto_return import _batch as _boleto_batch
from ._acbr_concession_return import _batch as _concession_batch
from ._acbr_federal_tax_return import _batch as _tax_batch


def _mixed_batch(number, rows, bank_name, account, boleto, concession, tax):
    """Reaproveita validações e leitores dos perfis ACBr de cada modalidade."""
    header = rows[0]
    service, form, version = header[9:11], header[11:13], header[13:16]
    if header[7:9] != "1C":
        raise ValueError(f"Lote {number}: esperado lote financeiro {bank_name}.")
    if service == "20" and form in account.forms and version == account.batch_version:
        return "account", _account_batch(number, rows, False, profile=account)
    if service == "20" and boleto.batch_version(form) == version:
        return "boleto", _boleto_batch(number, rows, False, profile=boleto)
    if (service, form, version) == (concession.service, concession.form, concession.batch_version):
        return "concession", _concession_batch(number, rows, False, profile=concession)
    if service == "22" and form in tax.forms and version == tax.batch_version:
        return "tax", _tax_batch(number, rows, False, profile=tax)
    raise ValueError(f"Lote {number}: modalidade de retorno {bank_name} não suportada.")


def _duplicate_references(batches, reference_type):
    """Identifica referências textuais repetidas sem presumir pagamento duplicado."""
    references = defaultdict(list)
    for batch_number, batch in enumerate(batches, 1):
        for payment in batch.payments:
            for field in ("payer_reference", "our_number"):
                value = getattr(payment, field).strip()
                if value and value.strip("0"):
                    references[(field, value)].append((batch_number, payment.sequence))
    return tuple(reference_type(field, value, tuple(locations))
                 for (field, value), locations in references.items() if len(locations) > 1)
