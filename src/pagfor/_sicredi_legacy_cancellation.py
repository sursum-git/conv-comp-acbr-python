"""Exclusão estrutural de pagamentos da remessa Sicredi legada 082/042."""

from datetime import datetime

from ._account_return import aligned_identifier
from ._boleto_return import _boleto_segment
from ._cnab240 import _InvalidField
from ._cnab240_return import _document, _physical_groups, _positive_digits, _read_date, _read_rows


def _kind(header: str) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
    service, form, version = header[9:11], header[11:13], header[13:16]
    if version != "042":
        raise ValueError("Esperado lote Sicredi legado versão 042.")
    if service == "20" and form in ("01", "03", "41", "45"):
        return "account", ("A", "B", "C"), ("C",)
    if service == "03" and form in ("30", "31", "47"):
        return "boleto", ("J", "J52", "J53"), ()
    if service == "22" and form == "11":
        return "concession", ("O", "W"), ("W",)
    if service == "22" and form in ("16", "17", "18", "21"):
        return "tax", ("N", "B", "W"), ("B", "W")
    raise ValueError("Modalidade não suportada na exclusão Sicredi legada.")


def _values(row: str, kind: str, form: str) -> tuple[str, int]:
    if row[14:17] != "000" or row[230:] != " " * 10:
        raise ValueError("A remessa original deve conter somente inclusões sem ocorrências.")
    if kind == "account":
        reference, bank, day, value = row[73:93], row[134:154], row[93:101], row[119:134]
        if (not row[43:73].strip() or row[101:119] != "BRL" + "0" * 15
                or row[154:177] != "0" * 23):
            raise ValueError("Segmento A original com nome, moeda ou campos de retorno inválidos.")
    elif kind == "boleto":
        reference, bank, day, value = row[182:202], row[202:222], row[144:152], row[152:167]
        barcode = row[17:61]
        if (not row[61:91].strip() or row[222:224] != "09"
                or (form != "47" and (not _positive_digits(barcode) or barcode[3] != "9"
                    or (barcode[:3] == "748") != (form == "30")))
                or (form == "47" and barcode not in (" " * 44, "0" * 44))):
            raise ValueError("Boleto ou QR original incompatível com a forma do lote.")
    elif kind == "concession":
        reference, bank, day, value = row[122:142], row[142:162], row[99:107], row[107:122]
        if not row[61:91].strip() or not _positive_digits(row[17:61]) or row[17] != "8":
            raise ValueError("Arrecadação original sem código ou concessionária válidos.")
    else:
        reference, bank, day, value = row[17:37], row[37:57], row[87:95], row[95:110]
        if not row[57:87].strip() or (form != "21" and row[132:134] != form):
            raise ValueError("Guia original incompatível com a forma do lote.")
    if bank != " " * 20 or _read_date(day) is None or not _positive_digits(value):
        raise ValueError("Confira Nosso Número vazio, data e valor dos pagamentos originais.")
    if reference.strip(" ") and not aligned_identifier(reference):
        raise ValueError("Seu Número original deve ser identificável e alinhado à esquerda.")
    return reference.rstrip(" "), int(value)


def _check_pair(group: list[str], kind: str, form: str) -> None:
    if kind not in ("account", "boleto"):
        return
    if len(group) < 2:
        raise ValueError("Cada pagamento original deve conter seu complemento B ou J52.")
    complement = group[1]
    if kind == "account":
        if complement[13] != "B":
            raise ValueError("Esperado B original após o segmento A.")
        if form == "45":
            if complement[14:16] not in ("01", "02", "03", "04", "05"):
                raise ValueError("Iniciação Pix original inválida.")
        elif complement[14:17] != "   " or not _document(complement[17], complement[18:32]):
            raise ValueError("Identificação do favorecido no B original é inválida.")
    else:
        if complement[14:19] != " 0152":
            raise ValueError("Esperado J52 Sicredi original com movimento 01.")
        for start in (19, 75):
            party = complement[start:start + 56]
            if party[1] != "0" or not _document(party[0], party[2:16]) or not party[16:].strip():
                raise ValueError("Pagador ou beneficiário no J52 original é inválido.")


def legacy_cancellation(original_content: bytes, payer_references: tuple[str, ...],
                        last_file_sequence: int, generated_at: datetime) -> bytes:
    """Reenvia grupos completos de uma inclusão 082/042 com movimento 999."""
    if (not isinstance(payer_references, tuple) or not payer_references
            or any(not isinstance(value, str) or len(value) > 20 or value.endswith(" ")
                   or not aligned_identifier(value) for value in payer_references)
            or len(set(payer_references)) != len(payer_references)):
        raise _InvalidField("payer_references", "Informe referências originais identificáveis e únicas.")
    if type(last_file_sequence) is not int or not 1 <= last_file_sequence < 999999:
        raise _InvalidField("last_file_sequence", "Informe o último NSA enviado, de 1 a 999998.")
    if not isinstance(generated_at, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora da exclusão.")
    rows = _read_rows(original_content, b"748", "Sicredi legado")
    if not 5 <= len(rows) <= 100003 or any(not row.isascii() or not row.isprintable() for row in rows):
        raise ValueError("Informe uma remessa legada Sicredi completa com um lote.")
    header, head, *details, tail, trailer = rows
    kind, segments, repeatable = _kind(head)
    if (header[:17] != "74800000" + " " * 9 or header[142] != "1" or header[163:166] != "082"
            or not _positive_digits(header[157:163]) or head[:9] != "74800011C"
            or head[16] != " " or head[17:102] != header[17:102]
            or tail[:23] != "74800015" + " " * 9 + f"{len(details) + 2:06d}"
            or tail[41:] != "0" * 24 + " " * 175
            or trailer != "74899999" + " " * 9 + "000001" + f"{len(rows):06d}" + "000000" + " " * 205
            or any(row[3:8] != "00013" for row in details)):
        raise ValueError("Esperado arquivo 082 com um lote 042 e identidade e contagens coerentes.")
    try:
        created = datetime.strptime(header[143:157], "%d%m%Y%H%M%S")
    except ValueError:
        raise ValueError("Data ou hora inválida na remessa de inclusão.") from None
    if created.strftime("%d%m%Y%H%M%S") != header[143:157]:
        raise ValueError("Data ou hora inválida na remessa de inclusão.")
    new_time = generated_at.replace(tzinfo=None, microsecond=0)
    if new_time <= created:
        raise _InvalidField("generated_at", "A exclusão deve ser posterior à inclusão original.")
    if last_file_sequence < int(header[157:163]):
        raise _InvalidField("last_file_sequence", "O último NSA deve incluir a remessa original.")
    identify = _boleto_segment if kind == "boleto" else lambda row: row[13]
    groups = _physical_groups(1, details, segments, identify=identify, repeatable=repeatable)
    requested, found = set(payer_references), set()
    selected: list[str] = []
    original_total = selected_total = 0
    count = 0
    for group in groups:
        count += 1
        _check_pair(group, kind, head[11:13])
        reference, value = _values(group[0], kind, head[11:13])
        original_total += value
        if reference not in requested:
            continue
        if reference in found:
            raise _InvalidField("payer_references", "Uma referência selecionada ocorre mais de uma vez.")
        found.add(reference)
        selected_total += value
        for index, row in enumerate(group):
            sequence = len(selected) + 1
            movement = "999" if index == 0 else row[14:17]
            selected.append(row[:8] + f"{sequence:05d}" + row[13] + movement + row[17:])
    limit = 49999 if kind == "account" and head[11:13] != "45" else 10000
    if not count or count > limit or tail[23:41] != f"{original_total:018d}":
        raise ValueError("Quantidade ou valor total da inclusão original divergente.")
    if found != requested:
        raise _InvalidField("payer_references", "Há referência selecionada ausente da inclusão original.")
    new_header = header[:143] + new_time.strftime("%d%m%Y%H%M%S") + f"{last_file_sequence + 1:06d}" + header[163:]
    new_tail = tail[:17] + f"{len(selected) + 2:06d}{selected_total:018d}" + tail[41:]
    new_trailer = trailer[:23] + f"{len(selected) + 4:06d}" + trailer[29:]
    return "\r\n".join((new_header, head, *selected, new_tail, new_trailer, "")).encode("ascii")
