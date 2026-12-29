"""Extração estrutural do cabeçalho dos retornos financeiros mistos."""

from dataclasses import dataclass, field


_BANKS = frozenset((
    "001", "033", "041", "077", "085", "104", "133", "136", "237", "269", "341", "422", "748", "756",
))


@dataclass(frozen=True, slots=True)
class ReturnFileHeader:
    """Campos brutos do cabeçalho, sem validar identidade ou titularidade."""

    bank_code: str
    registration_type: str
    registration_number: str = field(repr=False)
    file_sequence: str | None


def extract_return_file_header(raw_header: str | bytes) -> ReturnFileHeader:
    """Extrai campos sem normalizá-los; use somente em retornos financeiros mistos.

    No SISPAG financeiro Itaú 080/081 não há NSA nas posições comuns. O
    cabeçalho Itaú DDA usa outro leiaute e não é aceito por esta função.
    """
    if isinstance(raw_header, bytes):
        header = raw_header.decode("latin-1")
    elif isinstance(raw_header, str):
        header = raw_header
    else:
        raise TypeError("Informe o cabeçalho em texto Latin-1 ou bytes.")
    if len(header) != 240:
        raise ValueError("O cabeçalho deve conter exatamente 240 posições.")
    try:
        header.encode("latin-1")
    except UnicodeEncodeError as error:
        raise ValueError("O cabeçalho deve conter somente caracteres representáveis em Latin-1.") from error
    bank = header[:3]
    if bank not in _BANKS:
        raise ValueError("O banco não está disponível para extração de cabeçalho.")
    if header[3:8] != "00000":
        raise ValueError("Informe um registro de cabeçalho de arquivo CNAB 240.")
    if bank == "341" and header[14:17] not in ("080", "081"):
        raise ValueError("Para Itaú, informe um cabeçalho financeiro SISPAG 080 ou 081.")
    sequence = None if bank == "341" else header[157:163]
    return ReturnFileHeader(bank, header[17], header[18:32], sequence)
