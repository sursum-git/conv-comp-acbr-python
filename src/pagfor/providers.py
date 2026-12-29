"""Seleção explícita de geradores de remessa PagFor por banco."""

from .banrisul import BanrisulPagForGenerator
from .bradesco import BradescoPagForGenerator
from .caixa import CaixaPagForConfig, CaixaPagForGenerator
from .cecred import CecredPagForGenerator
from .cresol import CresolPagForGenerator
from .generator import PagForGenerator
from .hsbc import HsbcPagForGenerator
from .inter import InterPagForGenerator
from .itau import ItauPagForGenerator
from .safra import SafraPagForGenerator
from .santander import SantanderPagForGenerator
from .sicoob import SicoobPagForGenerator
from .sicredi import SicrediPagForGenerator
from .unicred_cooperativa import UnicredCooperativaPagForGenerator


_GENERATORS = {
    "001": PagForGenerator,
    "033": SantanderPagForGenerator,
    "041": BanrisulPagForGenerator,
    "077": InterPagForGenerator,
    "085": CecredPagForGenerator,
    "133": CresolPagForGenerator,
    "136": UnicredCooperativaPagForGenerator,
    "237": BradescoPagForGenerator,
    "269": HsbcPagForGenerator,
    "341": ItauPagForGenerator,
    "422": SafraPagForGenerator,
    "748": SicrediPagForGenerator,
    "756": SicoobPagForGenerator,
}


def get_pagfor_generator(
    bank_code: str, *, caixa_config: CaixaPagForConfig | None = None,
):
    """Retorna o gerador nativo do banco, sem modificar opções de operações.

    Use o código COMPE de três dígitos como texto. Para Caixa, forneça a
    configuração do convênio explicitamente em ``caixa_config``.
    """
    if not isinstance(bank_code, str) or len(bank_code) != 3 or not bank_code.isascii() or not bank_code.isdigit():
        raise ValueError("Informe o código do banco como texto de três dígitos ASCII.")
    if bank_code == "104":
        if not isinstance(caixa_config, CaixaPagForConfig):
            raise ValueError("Para Caixa (104), informe caixa_config como CaixaPagForConfig.")
        return CaixaPagForGenerator(caixa_config)
    if caixa_config is not None:
        raise ValueError("caixa_config é exclusivo do banco Caixa (104).")
    generator = _GENERATORS.get(bank_code)
    if generator is None:
        raise ValueError(f"Banco {bank_code} não possui gerador PagFor disponível.")
    return generator()
