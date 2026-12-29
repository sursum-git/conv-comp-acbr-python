"""Endereço de empresa em headers CNAB 240 com 80 posições."""

from ._cnab240 import _InvalidField, _digits, _required_postal_address, _zero_padded_reference
from .models import PostalAddress


def _batch_address_fields(address: PostalAddress, *, numeric_number: bool = True) -> str:
    """Serializa rua, número, complemento, cidade, CEP e UF sem descartar bairro."""
    street, _, complement, neighborhood, city, postal_code, state = _required_postal_address(address)
    if neighborhood.strip():
        raise _InvalidField("neighborhood", "O header de lote não possui campo de bairro.")
    number = (_digits if numeric_number else _zero_padded_reference)(address.number, 5, "number")
    return street + number + complement + city + postal_code + state
