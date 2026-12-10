"""Formatos de chave estática e de endereço de cobrança de um QR Code Pix."""

import re

from ._cnab240 import _InvalidField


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
_URL_SEGMENT = r"(?:[a-zA-Z0-9._~!$&'()*+,;=:@-]|%[a-fA-F0-9]{2})+"
_DYNAMIC_LOCATION = re.compile(rf"(?:{_DNS_LABEL}\.)+{_DNS_TLD}(?:/{_URL_SEGMENT})+")


def _pix_address_kind(key: str | None, *, allow_https: bool, static_keys: re.Pattern[str] = _STATIC_KEY) -> str:
    if isinstance(key, str):
        if static_keys.fullmatch(key):
            return "static"
        location = key[8:] if allow_https and key[:8].lower() == "https://" else key
        if _DYNAMIC_LOCATION.fullmatch(location):
            return "dynamic"
    raise _InvalidField("pix_key", "Informe uma chave Pix ou o endereço da cobrança com domínio e caminho.")


def _static_txid(value: str | None) -> str | None:
    """Normaliza o marcador de ausência do BR Code e valida o identificador estático."""
    if value in (None, "", "***"):
        return None
    if isinstance(value, str) and value.isascii() and value.isalnum() and len(value) <= 25:
        return value
    raise _InvalidField("pix_txid", "Informe no QR estático até 25 letras ASCII ou dígitos.")
