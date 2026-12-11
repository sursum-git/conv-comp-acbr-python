"""Formatos de chave estática e de endereço de cobrança de um QR Code Pix."""

import re

from ._cnab240 import _InvalidField, _digits, _identifier, _registration
from .models import PixTransferPayment


_DNS_LABEL = r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
_UUID_KEY = r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}"
_STATIC_KEY = re.compile(
    r"[0-9]{11}|[A-Z0-9]{12}[0-9]{2}|\+[1-9][0-9]{1,14}|"
    rf"{_UUID_KEY}|"
    rf"[a-zA-Z0-9.!#$'*+/=?^_`{{|}}~-]+@{_DNS_LABEL}(?:\.{_DNS_LABEL})*"
)
_DNS_TLD = rf"(?=[a-zA-Z]){_DNS_LABEL}"
_EMAIL_ATOM = r"[a-zA-Z0-9!#$'*+/=?^_`{|}~-]+"
_SISPAG_STATIC_KEY = re.compile(
    r"[0-9]{11}|[0-9]{14}|\+[1-9][0-9][1-9][0-9]{10}|"
    rf"{_UUID_KEY}|{_EMAIL_ATOM}(?:\.{_EMAIL_ATOM})*@(?:{_DNS_LABEL}\.)+{_DNS_TLD}"
)
_INTERNATIONAL_STATIC_KEY = re.compile(r"\+[1-9][0-9]{1,14}|" + _SISPAG_STATIC_KEY.pattern)
_CNPJ = re.compile(r"[A-Z0-9]{12}[0-9]{2}")
_STATIC_KEY_WITH_ALPHANUMERIC_CNPJ = re.compile(_INTERNATIONAL_STATIC_KEY.pattern + "|" + _CNPJ.pattern)
_URL_SEGMENT = r"(?:[a-zA-Z0-9._~!$&'()*+,;=:@-]|%[a-fA-F0-9]{2})+"
_DYNAMIC_LOCATION = re.compile(rf"(?:{_DNS_LABEL}\.)+{_DNS_TLD}(?:/{_URL_SEGMENT})+")


def _pix_registration(document: str) -> str:
    if isinstance(document, str) and _CNPJ.fullmatch(document):
        return "2" + document
    return _registration(document)


def _pix_banking_data(tax_id: str, ispb: str | None, account_type: str | None) -> tuple[str, str]:
    registration = _registration(tax_id)
    if account_type not in ("01", "02", "03"):
        raise _InvalidField("account_type", "Informe o tipo de conta 01, 02 ou 03.")
    participant = _digits(ispb, 8, "ispb", exact=True)
    return registration, registration[1:] + participant + account_type


def _pix_address_kind(key: str | None, *, allow_https: bool, static_keys: re.Pattern[str] = _STATIC_KEY) -> str:
    if isinstance(key, str):
        if static_keys.fullmatch(key):
            return "static"
        location = key[8:] if allow_https and key[:8].lower() == "https://" else key
        if _DYNAMIC_LOCATION.fullmatch(location):
            return "dynamic"
    raise _InvalidField("pix_key", "Informe uma chave Pix ou o endereço da cobrança com domínio e caminho.")


def _is_cobv_location(key: str) -> bool:
    if not isinstance(key, str) or len(key) > 77:
        return False
    try:
        kind = _pix_address_kind(key, allow_https=False)
    except _InvalidField:
        return False
    if kind != "dynamic":
        return False
    resource, token = key.rsplit("/", 2)[-2:]
    return resource == "cobv" and token not in (".", "..")


def _static_txid(value: str | None) -> str | None:
    """Normaliza o marcador de ausência do BR Code e valida o identificador estático."""
    if value in (None, "", "***"):
        return None
    if isinstance(value, str) and value.isascii() and value.isalnum() and len(value) <= 25:
        return value
    raise _InvalidField("pix_txid", "Informe no QR estático até 25 letras ASCII ou dígitos.")


def _transfer_key_code(key: str, tax_id: str, *, static_keys: re.Pattern[str]) -> str:
    """Classifica a chave pelos códigos CNAB de endereçamento Pix."""
    if not isinstance(key, str) or not static_keys.fullmatch(key) or len(key) > 77:
        raise _InvalidField("pix_key", "Informe uma chave Pix de telefone, e-mail, CPF/CNPJ ou aleatória válida.")
    if "@" in key:
        return "02"
    if key.startswith("+"):
        return "01"
    if re.fullmatch(_UUID_KEY, key):
        return "04"
    if key != tax_id:
        raise _InvalidField("pix_key", "A chave CPF/CNPJ deve corresponder à inscrição do favorecido.")
    return "03"


def _transfer_txid_message_fields(payment: PixTransferPayment, *, txid_width: int, message_width: int,
                                  allow_txid: bool) -> str:
    txid = " " * txid_width
    if payment.pix_txid not in (None, ""):
        if not allow_txid:
            raise _InvalidField("pix_txid", "O banco reserva este campo em branco na transferência por chave.")
        txid = _identifier(payment.pix_txid, txid_width, "pix_txid")
    message = " " * message_width if payment.message == "" else _identifier(payment.message, message_width, "message")
    return txid + message


def _transfer_b_fields(payment: PixTransferPayment, registration: str, *, static_keys: re.Pattern[str],
                       reserved_width: int, message_width: int, key_width: int,
                       allow_txid: bool = False, document_in_registration_only: bool = False,
                       allow_ispb: bool = False, registration_number_only_for_document_key: bool = False,
                       numeric_key_code: bool = False) -> str:
    """Campos de B desde o identificador do segmento até a chave, com larguras do banco."""
    if payment.ispb is not None and not allow_ispb:
        raise _InvalidField("ispb", "O gerador deste banco não aceita ISPB na transferência por chave.")
    code = _transfer_key_code(payment.pix_key, payment.beneficiary.tax_id, static_keys=static_keys)
    key = payment.pix_key.lower() if code in ("02", "04") else payment.pix_key
    if code == "03" and document_in_registration_only:
        key = ""
    if registration_number_only_for_document_key and code != "03":
        registration = registration[0] + " " * 14
    txid_message = _transfer_txid_message_fields(
        payment, txid_width=reserved_width, message_width=message_width, allow_txid=allow_txid,
    )
    kind = code.zfill(3) if numeric_key_code else code + " "
    return "B" + kind + registration + txid_message + key.ljust(key_width)
