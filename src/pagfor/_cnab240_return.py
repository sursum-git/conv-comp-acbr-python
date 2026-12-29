"""Leitura de registros físicos e contagens de lotes em retornos CNAB 240."""

from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from decimal import Decimal
from itertools import groupby
from operator import attrgetter
from re import fullmatch
from typing import TypeVar


_Batch = TypeVar("_Batch")
_RAW_OCCURRENCES_BLANK = " " * 10
_RAW_OCCURRENCES_CONFIRMED = "00" + " " * 8


def _raw_file_header(content: bytes) -> str:
    """Preserva o cabeçalho de um arquivo já validado, sem interpretar campos."""
    return content[:240].decode("latin-1")


def _replace_typed_family(batches, family, transform):
    """Aplica a transformação aos lotes do tipo indicado, mantendo a ordem."""
    indexes = tuple(index for index, batch in enumerate(batches) if isinstance(batch, family))
    if not indexes:
        return batches
    replacement = transform(tuple(batches[index] for index in indexes))
    result = list(batches)
    for index, batch in zip(indexes, replacement):
        result[index] = batch
    return tuple(result)


def _replace_tagged_family(tagged, family, transform):
    """Aplica a transformação aos lotes identificados pela mesma modalidade."""
    indexes = tuple(index for index, (tag, _) in enumerate(tagged) if tag == family)
    if not indexes:
        return tagged
    replacement = transform(tuple(tagged[index][1] for index in indexes))
    result = list(tagged)
    for index, batch in zip(indexes, replacement):
        result[index] = (family, batch)
    return tuple(result)


def _read_rows(content: bytes, bank: bytes, name: str) -> list[str]:
    if not isinstance(content, bytes):
        raise TypeError("Informe o conteúdo do arquivo de retorno em bytes.")
    lines = content.split(b"\n")
    if lines[-1] == b"":
        lines.pop()
    rows = []
    for line_number, raw in enumerate(lines, 1):
        line = raw.removesuffix(b"\r")
        if len(line) != 240 or not line.startswith(bank) or b"\r" in line:
            raise ValueError(f"Linha {line_number}: esperado registro {name} de 240 bytes.")
        rows.append(line.decode("latin-1"))
    return rows


def _read_lots(rows: list[str], parse_batch: Callable[[int, list[str], bool], _Batch], processing: bool,
               empty_message: str) -> tuple[_Batch, ...]:
    batches = []
    for number, (batch, records) in enumerate(groupby(rows[1:-1], key=lambda row: row[3:7]), 1):
        if batch != f"{number:04d}":
            raise ValueError(f"Esperado lote {number:04d}, encontrado {batch!r}.")
        batches.append(parse_batch(number, list(records), processing))
    if not batches:
        raise ValueError(empty_message)
    if rows[-1][17:29] != f"{len(batches):06d}{len(rows):06d}":
        raise ValueError("Quantidade de lotes ou registros divergente no trailer de arquivo.")
    return tuple(batches)


def _raw_occurrences_are_confirmed(raw: str | None) -> bool:
    return raw == _RAW_OCCURRENCES_CONFIRMED


def _raw_occurrences_are_blank_or_confirmed(raw: str | None) -> bool:
    return raw in (_RAW_OCCURRENCES_BLANK, _RAW_OCCURRENCES_CONFIRMED)


def _occurrences(record: str, start: int = 230) -> tuple[str, ...]:
    fields = (record[pos:pos + 2] for pos in range(start, start + 10, 2))
    codes = tuple(code for code in fields if code != "  ")
    if any(not code.isascii() or not code.isalnum() for code in codes):
        raise ValueError(f"Ocorrência inválida nas posições {start + 1}–{start + 10}.")
    return codes


def _positive_digits(value: str) -> bool:
    return value.isascii() and value.isdigit() and bool(value.strip("0"))


def _document(kind: str, number: str) -> bool:
    if kind == "1":
        return number.startswith("000") and _positive_digits(number[3:])
    return kind == "2" and bool(number.strip("0")) and fullmatch(r"[A-Z0-9]{12}[0-9]{2}", number) is not None


def _read_date(field: str) -> date | None:
    if field.isascii() and field.isdigit():
        try:
            return date(int(field[4:]), int(field[2:4]), int(field[:2]))
        except ValueError:
            pass
    return None


def _read_dda_date(field: str) -> date | None:
    """Lê data DDA sem confundir à vista e contra-apresentação com calendário."""
    return None if field in ("11111111", "99999999") else _read_date(field)


def _read_amount(cents: str) -> Decimal | None:
    return Decimal(f"{cents[:-2]}.{cents[-2:]}") if cents.isascii() and cents.isdigit() else None


def _legacy_batch_total_matches(family: str, batch) -> bool | None:
    """Compara os valores previstos ao trailer sem concluir a liquidação."""
    amounts = tuple(
        payment.scheduled_amount if family == "account" else payment.payment_amount
        for payment in batch.payments
    )
    if batch.total_amount is None or any(amount is None for amount in amounts):
        return None
    return batch.total_amount == sum(amounts, Decimal(0))


def _read_decimal(value: str, scale: int) -> Decimal | None:
    """Lê um campo numérico fixo com a escala declarada pelo leiaute."""
    if not value.isascii() or not value.isdigit():
        return None
    return Decimal(value).scaleb(-scale)


def _physical_groups(number: int, details: list[str], segments: str | tuple[str, ...], *,
                     identify: Callable[[str], str] = lambda row: row[13], repeatable: tuple[str, ...] = ()):
    """Agrupa detalhes pelo principal e pela ordem dos complementos de cada banco."""
    group = []
    for sequence, row in enumerate(details, 1):
        if row[7:13] != f"3{sequence:05d}":
            raise ValueError(f"Lote {number}: esperado registro detalhe {sequence}.")
        segment = identify(row)
        if segment == segments[0]:
            if group:
                yield group
            group = [row]
        elif group and segment in segments and (
            segments.index(segment) > segments.index(identify(group[-1]))
            or (segment in repeatable and segment == identify(group[-1]))
        ):
            group.append(row)
        else:
            raise ValueError(f"Lote {number}: segmento {segment!r} sem {segments[0]}, duplicado ou fora de ordem.")
    if group:
        yield group


def _check_duplicate_keys(batches: tuple[_Batch, ...], key: Callable) -> tuple[_Batch, ...]:
    counts = Counter(key(payment) for batch in batches for payment in batch.payments)
    duplicates = {value for value, count in counts.items() if value is not None and count > 1}
    if not duplicates:
        return batches
    return tuple(replace(batch, payments=tuple(
        replace(payment, is_settled=False) if payment.is_settled and key(payment) in duplicates else payment
        for payment in batch.payments
    )) for batch in batches)


def _check_duplicate_multikeys(batches: tuple[_Batch, ...], keys: Callable) -> tuple[_Batch, ...]:
    """Confere identificadores que podem aparecer em vários complementos de um pagamento."""
    counts = Counter(value for batch in batches for payment in batch.payments
                     for value in keys(payment) if value is not None)
    duplicates = {value for value, count in counts.items() if count > 1}
    if not duplicates:
        return batches
    return tuple(replace(batch, payments=tuple(
        replace(payment, is_settled=False)
        if payment.is_settled and any(value in duplicates for value in keys(payment)) else payment
        for payment in batch.payments
    )) for batch in batches)


def _check_bank_numbers(batches: tuple[_Batch, ...]) -> tuple[_Batch, ...]:
    """Mantém lançamentos com Nosso Número repetido no arquivo para conferência."""
    return _check_duplicate_keys(batches, attrgetter("our_number"))
