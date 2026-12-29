"""Leitura de boletos herdada do leitor CNAB-240 base do ACBr, para conferência."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import partial

from ._account_return import AccountReturnBatch
from ._boleto_return import BoletoFields, BoletoReturnParty, BoletoReturnPaymentFields, _boleto_segment
from ._cnab240_return import (
    _occurrences,
    _positive_digits,
    _read_amount,
    _read_date,
    _read_lots,
    _read_rows,
)


@dataclass(frozen=True, slots=True)
class AcbrBoletoReturnParty(BoletoReturnParty):
    """Parte identificada de J52 ou J53 compartilhada pelos perfis ACBr."""


@dataclass(frozen=True, slots=True)
class AcbrBoletoReturnComplement:
    """Complemento físico de J preservado sem semântica específica de banco."""

    sequence: int
    kind: str
    raw_fields: str
    occurrences: tuple[str, ...]
    raw_occurrences: str


@dataclass(frozen=True, slots=True)
class AcbrBoletoReturnJ52:
    sequence: int
    movement: str
    payer: AcbrBoletoReturnParty
    beneficiary: AcbrBoletoReturnParty
    guarantor: AcbrBoletoReturnParty | None
    raw_reserved: str
    occurrences: tuple[str, ...]
    raw_occurrences: str


@dataclass(frozen=True, slots=True)
class AcbrBoletoReturnPixJ52:
    """J52 Pix retornado na forma 47 dos perfis ACBr.

    O TXID ocupa o fim do registro e não é interpretado como ocorrência.
    """

    sequence: int
    movement: str
    payer: AcbrBoletoReturnParty
    beneficiary: AcbrBoletoReturnParty
    pix_key: str
    pix_txid: str


@dataclass(frozen=True, slots=True)
class AcbrBoletoReturnJ53:
    sequence: int
    movement: str
    payer: AcbrBoletoReturnParty
    aggregator: AcbrBoletoReturnParty
    raw_reserved: str
    occurrences: tuple[str, ...]
    raw_occurrences: str


@dataclass(frozen=True, slots=True)
class AcbrBoletoReturnJ99:
    """Recortes do J99 do leitor-base ACBr; não comprovam o leiaute do banco."""

    sequence: int
    movement: str
    authentication_slice: str
    document_slice: str
    payment_date_slice: str
    protocol_slice: str
    raw_record: str


@dataclass(frozen=True, slots=True)
class AcbrBoletoReturnAuthentication:
    sequence: int
    code: str
    reference: str
    raw_fields: str
    occurrences: tuple[str, ...]
    raw_occurrences: str


@dataclass(frozen=True, slots=True)
class AcbrBoletoReturnPayment:
    sequence: int
    movement: str
    barcode: str
    beneficiary_name: str
    due_date: date | None
    title_amount: Decimal | None
    discount: Decimal | None
    addition: Decimal | None
    payment_date: date | None
    payment_amount: Decimal | None
    payer_reference: str
    our_number: str
    currency_code: str
    occurrences: tuple[str, ...]
    raw_j: str
    raw_occurrences: str
    j52s: tuple[AcbrBoletoReturnJ52, ...]
    j53s: tuple[AcbrBoletoReturnJ53, ...]
    authentications: tuple[AcbrBoletoReturnAuthentication, ...]
    complements: tuple[AcbrBoletoReturnComplement, ...]
    is_settled: bool
    pix_j52s: tuple[AcbrBoletoReturnPixJ52, ...] = ()
    j99s: tuple[AcbrBoletoReturnJ99, ...] = ()


@dataclass(frozen=True, slots=True)
class AcbrBoletoReturnBatch(AccountReturnBatch):
    payments: tuple[AcbrBoletoReturnPayment, ...]
    raw_header_occurrences: str
    raw_trailer_occurrences: str


@dataclass(frozen=True, slots=True)
class AcbrBoletoReturn:
    bank_code: str
    file_version: str
    file_sequence: int
    generated_on: date | None
    header_occurrences: tuple[str, ...]
    raw_header_occurrences: str
    trailer_occurrences: tuple[str, ...]
    raw_trailer_occurrences: str
    batches: tuple[AcbrBoletoReturnBatch, ...]


@dataclass(frozen=True, slots=True)
class _Profile:
    bank_code: str
    bank_name: str
    file_version: str
    form_versions: tuple[tuple[str, str], ...]
    read_j: Callable[[str], BoletoReturnPaymentFields]
    service: str = "20"
    pix_j52_count: int = 2
    j52_has_occurrences: bool = True

    def batch_version(self, form: str) -> str | None:
        return next((version for candidate, version in self.form_versions if candidate == form), None)


def _read_hsbc_j(row: str) -> BoletoReturnPaymentFields:
    """Lê os campos monetários de 13 posições do J próprio HSBC."""
    return BoletoReturnPaymentFields(
        int(row[8:13]), row[14:17], row[17:61], row[61:91].rstrip(" "), _read_date(row[91:99]),
        _read_amount(row[101:114]), _read_amount(row[116:129]), _read_amount(row[131:144]),
        _read_date(row[144:152]), _read_amount(row[154:167]), row[182:202].rstrip(" "),
        row[202:222].rstrip(" "), row[222:224], _occurrences(row),
    )


_CECRED = _Profile("085", "CECRED/Ailos", "088", (("30", "045"), ("31", "045")), BoletoFields.read)
_CRESOL = _Profile("133", "Cresol", "087", (("30", "000"), ("31", "040")), BoletoFields.read)
_HSBC = _Profile("269", "HSBC", "020", (("30", "020"), ("31", "020")), _read_hsbc_j)
_SAFRA = _Profile("422", "Safra", "103", (("30", "000"), ("31", "000"), ("47", "000")), BoletoFields.read)
_UNICRED = _Profile("136", "Unicred Cooperativa", "103", (("30", "042"), ("31", "042")), BoletoFields.read)
_INTER_LEGACY = _Profile("077", "Inter legado", "103", (("30", "000"), ("31", "000"), ("47", "000")), BoletoFields.read)
_SICREDI_LEGACY = _Profile("748", "Sicredi legado", "082",
                           (("30", "042"), ("31", "042"), ("47", "042")),
                           BoletoFields.read, "01", 1, False)
_COMPLEMENTS = frozenset(("J52", "J53", "J99", "B", "C", "D", "5", "Z"))


def _groups(number: int, details: list[str]):
    """Agrupa J e seus complementos sem copiar o erro do leitor Delphi para J53."""
    group: list[str] = []
    for sequence, row in enumerate(details, 1):
        if row[7:13] != f"3{sequence:05d}":
            raise ValueError(f"Lote {number}: esperado registro detalhe {sequence}.")
        kind = _boleto_segment(row)
        if kind == "J":
            if group:
                yield group
            group = [row]
        elif group and kind in _COMPLEMENTS:
            group.append(row)
        else:
            raise ValueError(f"Lote {number}: segmento {kind!r} sem J principal ou não suportado.")
    if group:
        yield group


def _j52(row: str, has_occurrences: bool = True) -> AcbrBoletoReturnJ52:
    guarantor = row[131:187]
    return AcbrBoletoReturnJ52(
        int(row[8:13]), row[15:17], AcbrBoletoReturnParty._read(row[19:75]),
        AcbrBoletoReturnParty._read(row[75:131]),
        AcbrBoletoReturnParty._read(guarantor) if guarantor.strip(" 0") else None, row[187:230],
        _occurrences(row) if has_occurrences else (), row[230:],
    )


def _pix_j52(row: str) -> AcbrBoletoReturnPixJ52:
    return AcbrBoletoReturnPixJ52(
        int(row[8:13]), row[15:17], AcbrBoletoReturnParty._read(row[19:75]),
        AcbrBoletoReturnParty._read(row[75:131]), row[131:210].rstrip(" "), row[210:240].rstrip(" "),
    )


def _j53(row: str) -> AcbrBoletoReturnJ53:
    return AcbrBoletoReturnJ53(
        int(row[8:13]), row[15:17], AcbrBoletoReturnParty._read(row[19:75]), AcbrBoletoReturnParty._read(row[75:131]),
        row[131:230], _occurrences(row), row[230:],
    )


def _j99(row: str) -> AcbrBoletoReturnJ99:
    # Os recortes do Delphi se sobrepõem: protocolo 39–108 inclui partes de
    # documento 30–54 e data 55–62. Preservá-los como texto evita inventar
    # um significado bancário para essa divergência.
    return AcbrBoletoReturnJ99(
        int(row[8:13]), row[15:17], row[19:29], row[29:54], row[54:62],
        row[38:108], row,
    )


def _authentication(row: str) -> AcbrBoletoReturnAuthentication:
    return AcbrBoletoReturnAuthentication(
        int(row[8:13]), row[14:78].rstrip(" "), row[78:103].rstrip(" "), row[103:230],
        _occurrences(row), row[230:],
    )


def _payment(group: list[str], profile: _Profile, form: str) -> AcbrBoletoReturnPayment:
    row, *detail_rows = group
    fields = profile.read_j(row)
    j52_rows = tuple(detail for detail in detail_rows if _boleto_segment(detail) == "J52")
    if form == "47" and (len(j52_rows) != profile.pix_j52_count
            or tuple(_boleto_segment(detail) for detail in detail_rows[:profile.pix_j52_count])
            != ("J52",) * profile.pix_j52_count):
        if profile.pix_j52_count == 2:
            raise ValueError(f"Esperado exatamente dois J52, convencional e Pix, na forma 47 do retorno {profile.bank_name}.")
        raise ValueError(f"Quantidade ou ordem inválida de J52 Pix no retorno {profile.bank_name}.")
    complements = tuple(
        AcbrBoletoReturnComplement(
            int(detail[8:13]), _boleto_segment(detail), detail[14:230],
            () if _boleto_segment(detail) == "J52" and (
                not profile.j52_has_occurrences or (form == "47" and index == profile.pix_j52_count - 1)
            ) else _occurrences(detail), detail[230:],
        )
        for index, detail in enumerate(detail_rows)
    )
    if form == "47":
        j52s = (_j52(j52_rows[0], profile.j52_has_occurrences),) if profile.pix_j52_count == 2 else ()
        pix_j52s = (_pix_j52(j52_rows[-1]),)
    else:
        j52s = tuple(_j52(detail, profile.j52_has_occurrences) for detail in j52_rows)
        pix_j52s = ()
    j53s = tuple(_j53(detail) for detail in detail_rows if _boleto_segment(detail) == "J53")
    j99s = tuple(_j99(detail) for detail in detail_rows if _boleto_segment(detail) == "J99")
    authentications = tuple(_authentication(detail) for detail in detail_rows if _boleto_segment(detail) == "Z")
    return AcbrBoletoReturnPayment(
        fields.sequence, fields.movement, fields.barcode, fields.beneficiary_name, fields.due_date,
        fields.title_amount, fields.discount, fields.addition, fields.payment_date, fields.payment_amount,
        fields.payer_reference, fields.our_number, fields.currency_code, fields.occurrences, row[17:230], row[230:],
        j52s, j53s, authentications, complements, False, pix_j52s, j99s,
    )


def _batch(number: int, rows: list[str], _processing: bool, *, profile: _Profile) -> AcbrBoletoReturnBatch:
    header, trailer = rows[0], rows[-1]
    form = header[11:13]
    version = profile.batch_version(form)
    if (
        len(rows) < 3
        or header[7:11] != f"1C{profile.service}"
        or version is None
        or header[13:16] != version
        or trailer[7] != "5"
        or trailer[17:23] != f"{len(rows):06d}"
    ):
        raise ValueError(
            f"Lote {number}: esperado retorno {profile.bank_name} C/{profile.service} "
            "nas formas e versões compatíveis."
        )
    payments = tuple(_payment(group, profile, form) for group in _groups(number, rows[1:-1]))
    if not payments:
        raise ValueError(f"Lote {number}: esperado ao menos um segmento J de boleto.")
    return AcbrBoletoReturnBatch(
        number, form, version, header[18:32], header[32:52], header[52:72],
        _occurrences(header), _occurrences(trailer), _read_amount(trailer[23:41]), payments,
        header[230:], trailer[230:],
    )


def _parse(content: bytes, profile: _Profile) -> AcbrBoletoReturn:
    if isinstance(content, bytes) and content.endswith(b"\x1a"):
        content = content[:-1]
    rows = _read_rows(content, profile.bank_code.encode(), profile.bank_name)
    if len(rows) < 2:
        raise ValueError(
            f"Esperado retorno {profile.bank_name} versão {profile.file_version} "
            "com cabeçalho, trailer e sequencial válidos."
        )
    header, trailer = rows[0], rows[-1]
    sequence = header[157:163]
    if (
        header[:8] != f"{profile.bank_code}00000"
        or trailer[:8] != f"{profile.bank_code}99999"
        or header[142] != "2"
        or header[163:166] != profile.file_version
        or not _positive_digits(sequence)
    ):
        raise ValueError(
            f"Esperado retorno {profile.bank_name} versão {profile.file_version} "
            "com cabeçalho, trailer e sequencial válidos."
        )
    batches = _read_lots(
        rows, partial(_batch, profile=profile), False,
        f"Esperado ao menos um lote de boletos {profile.bank_name}.",
    )
    return AcbrBoletoReturn(
        profile.bank_code, profile.file_version, int(sequence), _read_date(header[143:151]),
        _occurrences(header), header[230:], _occurrences(trailer), trailer[230:], batches,
    )


def parse_cecred_boleto_return(content: bytes) -> AcbrBoletoReturn:
    """Lê J/J52/J53 CECRED/Ailos 088 apenas para conferência."""
    return _parse(content, _CECRED)


def parse_cresol_boleto_return(content: bytes) -> AcbrBoletoReturn:
    """Lê J/J52/J53 Cresol 087 apenas para conferência."""
    return _parse(content, _CRESOL)


def parse_hsbc_boleto_return(content: bytes) -> AcbrBoletoReturn:
    """Lê J/J52 legado HSBC 020 apenas para conferência."""
    return _parse(content, _HSBC)


def parse_safra_boleto_return(content: bytes) -> AcbrBoletoReturn:
    """Lê J/J52/J53 e QR Pix Safra 103 apenas para conferência."""
    return _parse(content, _SAFRA)


def parse_inter_legacy_boleto_return(content: bytes) -> AcbrBoletoReturn:
    """Lê J/J52/J53 Inter legado 103/000 para conferência, sem baixa."""
    return _parse(content, _INTER_LEGACY)


def parse_sicredi_legacy_boleto_return(content: bytes) -> AcbrBoletoReturn:
    """Lê J/J52 Sicredi 082/042 estruturalmente, sem determinar baixa."""
    return _parse(content, _SICREDI_LEGACY)


def parse_unicred_boleto_return(content: bytes) -> AcbrBoletoReturn:
    """Lê J/J52/J53 Unicred Cooperativa 103 apenas para conferência."""
    return _parse(content, _UNICRED)
