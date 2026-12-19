"""Remessa Safra CNAB 240, versões de arquivo 103 e lote 000."""

from dataclasses import replace

from ._cnab240 import _InvalidField, _digits
from ._cnab240_boleto import _boleto_segments, _conventional_boleto, _our_number, _payer_reference
from ._cnab240_supplier import _SupplierBatch, _account_fields, _generate_acbr_supplier_compatibility
from ._pix import _pix_address_kind, _static_txid
from .diagnostics import GenerationResult
from .models import AcbrSupplierSegmentB, AccountPayment, BankAccount, BoletoPayment, PaymentRemittance


def _boleto(payment: BoletoPayment, sequence: int) -> tuple[list[str], str, int]:
    if payment.pix_key is None and payment.pix_txid is None:
        return _conventional_boleto(payment, sequence, "422", j52_movement="00")
    if _pix_address_kind(payment.pix_key, allow_https=True) == "static":
        payment = replace(payment, pix_txid=_static_txid(payment.pix_txid))
    records, cents = _boleto_segments(
        payment, sequence, "422", additional_pix_j52=True, optional_txid=True,
        qr_blank_barcode=True, qr_optional_nominal=True, j52_sacador_avalista=payment.sacador_avalista,
        payer_reference_formatter=_payer_reference, our_number_formatter=_our_number,
    )
    return records, "47", cents


class _SafraBatch(_SupplierBatch):
    @staticmethod
    def origin_account_fields(account: BankAccount) -> str:
        kind = _digits(account.account_type, 6, "account_type")
        number = _digits(account.account_number, 6, "account_number")
        return _account_fields(replace(account, account_number=kind + number))

    @staticmethod
    def segment_b_tail(payment: AccountPayment, form: str) -> str:
        if form == "03":
            ispb = " " * 8
        elif payment.ispb is None:
            ispb = "0" * 8
        else:
            ispb = _digits(payment.ispb, 8, "ispb")
        return " " + "000000" + ispb

    @staticmethod
    def acbr_supplier_segment_b_tail(
        segment: AcbrSupplierSegmentB, form: str, government_unit: str,
    ) -> str:
        if segment.beneficiary_notice != "0":
            raise _InvalidField("beneficiary_notice", "O segmento B Safra não usa aviso ao favorecido.")
        if form == "03":
            ispb = " " * 8
        elif segment.ispb is None:
            ispb = "0" * 8
        else:
            ispb = _digits(segment.ispb, 8, "ispb")
        return " " + government_unit + ispb


_LAYOUT = _SafraBatch(
    bank="422", name="Banco Safra S.A", file_version="103", batch_version="000", debit_indicator="  ", ted_form="03",
    boleto_segments=_boleto, pix_detail_count=3, acbr_supplier_segment_b=True,
)


class SafraPagForGenerator:
    """Gera A/B, J/J52 Safra ou O de compatibilidade explícita do ACBr."""

    def generate(
        self, remittance: PaymentRemittance | None, *, dda: bool = False,
        concession_profile: str | None = None, concession_service: str | None = None,
        concession_form: str | None = None, concession_debit_indicator: str | None = None,
        tax_profile: str | None = None,
    ) -> GenerationResult:
        return _generate_acbr_supplier_compatibility(
            _LAYOUT, remittance, dda=dda, concession_profile=concession_profile,
            concession_service=concession_service, concession_form=concession_form,
            concession_debit_indicator=concession_debit_indicator, tax_profile=tax_profile,
        )
