"""Seleção explícita de geradores e leitores PagFor por banco."""

from .banrisul import BanrisulPagForGenerator
from .bradesco import BradescoPagForGenerator
from .caixa import CaixaPagForConfig, CaixaPagForGenerator
from .cecred import CecredPagForGenerator
from .cresol import CresolPagForGenerator
from .generator import PagForGenerator
from .hsbc import HsbcPagForGenerator
from .hsbc_return import parse_hsbc_return
from .inter import InterPagForGenerator
from .itau import ItauPagForGenerator
from .safra import SafraPagForGenerator
from .santander import SantanderPagForGenerator
from .sicoob import SicoobPagForGenerator
from .sicredi import SicrediPagForGenerator
from .unicred_cooperativa import UnicredCooperativaPagForGenerator
from .banrisul_return import parse_banrisul_return
from .bb_return import parse_bb_return
from .bradesco_return import parse_bradesco_return
from .caixa_return import parse_caixa_return
from .cecred_return import parse_cecred_return
from .cresol_return import parse_cresol_return
from .inter_legacy_return import parse_inter_legacy_return
from .inter_return import parse_inter_return
from .itau_return import parse_itau_return
from .safra_return import parse_safra_return
from .santander_return import parse_santander_return
from .sicoob_return import parse_sicoob_return
from .sicredi_legacy_return import parse_sicredi_legacy_return
from .sicredi_return import parse_sicredi_return
from .unicred_return import parse_unicred_return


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


_MIXED_READERS = {
    "001": parse_bb_return,
    "033": parse_santander_return,
    "041": parse_banrisul_return,
    "085": parse_cecred_return,
    "104": parse_caixa_return,
    "133": parse_cresol_return,
    "136": parse_unicred_return,
    "237": parse_bradesco_return,
    "341": parse_itau_return,
    "422": parse_safra_return,
    "756": parse_sicoob_return,
}

_PROFILED_MIXED_READERS = {
    "077": {"current": parse_inter_return, "legacy": parse_inter_legacy_return},
    "748": {"current": parse_sicredi_return, "legacy": parse_sicredi_legacy_return},
}


def _validate_bank_code(bank_code: str) -> None:
    if not isinstance(bank_code, str) or len(bank_code) != 3 or not bank_code.isascii() or not bank_code.isdigit():
        raise ValueError("Informe o código do banco como texto de três dígitos ASCII.")


def get_pagfor_generator(
    bank_code: str, *, caixa_config: CaixaPagForConfig | None = None,
):
    """Retorna o gerador nativo do banco, sem modificar opções de operações.

    Use o código COMPE de três dígitos como texto. Para Caixa, forneça a
    configuração do convênio explicitamente em ``caixa_config``.
    """
    _validate_bank_code(bank_code)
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


def get_pagfor_mixed_return_reader(bank_code: str, *, profile: str | None = None):
    """Retorna o leitor financeiro misto nativo sem interpretar o arquivo.

    Inter (077) e Sicredi (748) exigem ``profile='current'`` ou ``'legacy'``.
    HSBC (269) exige ``profile='legacy'`` e a opção de layout no leitor.
    As demais opções e os critérios de conciliação pertencem ao leitor retornado.
    """
    _validate_bank_code(bank_code)
    if bank_code == "269":
        if profile != "legacy":
            raise ValueError("HSBC legado (269): informe profile='legacy'.")
        return parse_hsbc_return
    if bank_code in _PROFILED_MIXED_READERS:
        if profile not in ("current", "legacy"):
            raise ValueError(f"Banco {bank_code}: informe profile como 'current' ou 'legacy'.")
        return _PROFILED_MIXED_READERS[bank_code][profile]
    reader = _MIXED_READERS.get(bank_code)
    if reader is None:
        raise ValueError(f"Banco {bank_code} não possui leitor financeiro misto disponível.")
    if profile is not None:
        raise ValueError(f"Banco {bank_code} não aceita profile para o leitor financeiro misto.")
    return reader
