"""Remessa Sicredi CNAB 240, versões 082 de arquivo e 042 de lote."""

from ._cnab240_transfer_042 import _TransferBatch042
from ._cnab240 import _InvalidField, _text
from ._cnab240_boleto import _boleto_segments, _conventional_boleto
from ._pix import _pix_address_kind
from .diagnostics import GenerationResult
from .models import BoletoPayment, PaymentRemittance


def _payer_reference(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _text(value, width, field)


def _bank_reference(value: str, width: int, field: str) -> str:
    if value not in ("", " " * width):
        raise _InvalidField(field, "Deixe em branco o número do documento do banco na remessa.")
    return " " * width


def _boleto(payment: BoletoPayment, sequence: int) -> tuple[list[str], str, int]:
    if payment.pix_key is None and payment.pix_txid is None:
        return _conventional_boleto(
            payment, sequence, "748", payer_reference_formatter=_payer_reference,
            our_number_formatter=_bank_reference, j52_movement="01",
        )
    if _pix_address_kind(payment.pix_key, allow_https=True) != "dynamic":
        raise _InvalidField("pix_key", "Informe a URL de uma cobrança Pix dinâmica.")
    if payment.sacador_avalista is not None:
        raise _InvalidField("sacador_avalista", "O J52 Pix reserva esse campo para a URL.")
    txid = payment.pix_txid
    if txid not in (None, "") and not (
        isinstance(txid, str) and txid.isascii() and txid.isalnum() and 26 <= len(txid) <= 30
    ):
        raise _InvalidField("pix_txid", "Omita o TXID ou informe 26 a 30 caracteres alfanuméricos.")
    records, cents = _boleto_segments(
        payment, sequence, "748", payer_reference_formatter=_payer_reference,
        our_number_formatter=_bank_reference, optional_txid=True, j52_movement="01", qr_blank_barcode=True,
    )
    return records, "47", cents


_GENERATOR = _TransferBatch042(bank_code="748", bank_name="Sicredi", file_layout="082", boleto_segments=_boleto)


class SicrediPagForGenerator:
    """Gera um lote Sicredi de pagamentos em conta (A/B), boletos ou QR dinâmico (J/J52)."""

    def generate(self, remittance: PaymentRemittance | None) -> GenerationResult:
        return _GENERATOR.generate(remittance)
