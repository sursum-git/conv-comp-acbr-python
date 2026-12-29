"""Reenvio de inclusões convencionais segundo a seção 6 do guia PagFor Sicredi."""

from datetime import datetime

from ._account_return import aligned_identifier
from ._boleto_return import _boleto_segment
from ._cnab240 import _InvalidField, _assemble_batches
from ._cnab240_return import _document, _physical_groups, _positive_digits, _read_date, _read_lots, _read_rows
from ._pix import _pix_address_kind
from .sicredi_account_return import _destination, _origin, _parse_pix_b, _pix_destination, _ted_ispb


_CURRENT_TAX_FORMS = ("16", "17", "18")
_CURRENT_TAX_HEADERS = tuple(f"22{form}012" for form in _CURRENT_TAX_FORMS)
_GPS_REGISTRATION_TYPES = ("01", "02", "03", "04", "06", "07", "08", "09")


def _j52_party(field: str) -> bool:
    return field[1] == "0" and _document(field[0], field[2:16]) and aligned_identifier(field[16:])


def _valid_account_b_tail(row: str, complement: str, form: str) -> bool:
    if form == "41" and row[17:20] == "888":
        return _ted_ispb(complement)
    return complement[230:] == " " * 10


def _payment_fields(row: str, complement: str, form: str) -> tuple[str, int]:
    if (row[14:17] != "000" or row[230:] != " " * 10
            or (row[13] == "A" and not _valid_account_b_tail(row, complement, form))):
        raise ValueError("Esperada inclusão original sem ocorrências em ambos os detalhes.")
    if row[13] == "A":
        pix = _parse_pix_b(complement) if form == "45" else None
        valid = (_pix_destination(row, pix, b05_identifiable=True) if form == "45" else _destination(row, form, complement))
        valid_b = pix is not None if form == "45" else (
            complement[14:17] == "   " and _document(complement[17], complement[18:32])
        )
        if (not valid or not valid_b or row[101:119] != "BRL" + "0" * 15 or row[154:177] != "0" * 23):
            raise ValueError("Esperado crédito em conta, TED ou Pix Sicredi com o complemento B original.")
        reference, bank_ref, amount, day = row[73:93], row[134:154], row[119:134], row[93:101]
    elif form == "47":
        location, txid = complement[131:210].rstrip(" "), complement[210:240].rstrip(" ")
        try:
            dynamic = _pix_address_kind(location, allow_https=True) == "dynamic"
        except _InvalidField:
            dynamic = False
        amounts = (row[99:114], row[114:129], row[129:144])
        if (row[17:61] not in (" " * 44, "0" * 44) or not aligned_identifier(row[61:91])
                or _read_date(row[91:99]) is None or not _positive_digits(amounts[0])
                or any(not field.isascii() or not field.isdigit() for field in amounts[1:])
                or row[167:182] != "0" * 15 or row[222:230] != "09" + " " * 6
                or complement[14:19] != " 0052" or not _j52_party(complement[19:75])
                or not _j52_party(complement[75:131]) or not dynamic
                or (txid and (not txid.isascii() or not txid.isalnum() or not 26 <= len(txid) <= 30))):
            raise ValueError("Esperado Pix QR dinâmico com J52 original do perfil vigente.")
        reference, bank_ref, amount, day = row[182:202], row[202:222], row[152:167], row[144:152]
    else:
        barcode = row[17:61]
        if (not _positive_digits(barcode) or not _positive_digits(barcode[:3]) or barcode[3] != "9"
                or (barcode[:3] == "748") != (form == "30") or row[222:224] != "09"
                or complement[14:19] != " 0052" or not _j52_party(complement[19:75])
                or not _j52_party(complement[75:131]) or complement[187:] != " " * 53
                or not (complement[131:187] == "0" * 16 + " " * 40 or _j52_party(complement[131:187]))):
            raise ValueError("Esperado boleto convencional em reais com J52 original do perfil vigente.")
        reference, bank_ref, amount, day = row[182:202], row[202:222], row[152:167], row[144:152]
    if bank_ref != " " * 20 or not _positive_digits(amount) or _read_date(day) is None:
        raise ValueError("Confira Nosso Número em branco, data e valor da inclusão original.")
    cents = int(amount)
    if form == "10" and cents > 1_000_000:
        raise ValueError("A Ordem de Pagamento Sicredi original não pode exceder R$ 10.000,00.")
    if reference.strip(" ") and not aligned_identifier(reference):
        raise ValueError("O Seu Número de origem deve ser identificável e alinhado à esquerda.")
    return reference.rstrip(" "), cents


def _concession_fields(row: str) -> tuple[str, int]:
    barcode = row[17:61]
    reference = row[122:142]
    amount = row[107:122]
    if (row[14:17] != "000" or row[230:] != " " * 10 or not _positive_digits(barcode)
            or barcode[0] != "8" or not aligned_identifier(row[61:91])
            or _read_date(row[91:99]) is None or _read_date(row[99:107]) is None
            or not _positive_digits(amount) or row[142:162] != " " * 20
            or row[162:230] != " " * 68):
        raise ValueError("Esperada arrecadação Sicredi original O sem complemento, com código, data e valor válidos.")
    if reference.strip(" ") and not aligned_identifier(reference):
        raise ValueError("O Seu Número de origem deve ser identificável e alinhado à esquerda.")
    return reference.rstrip(" "), int(amount)


def _tax_fields(row: str, form: str) -> tuple[str, int]:
    reference, bank_ref, taxpayer, payment_date, amount = (
        row[17:37], row[37:57], row[57:87], row[87:95], row[95:110],
    )
    revenue, registration_type, registration, tax_code = row[110:114], row[116:118], row[118:132], row[132:134]
    registration_format = (registration.isascii() and registration.isdigit()) or (
        registration_type == "01" and _document("2", registration)
    )
    if (row[14:17] != "000" or row[230:] != " " * 10 or bank_ref != " " * 20
            or not aligned_identifier(taxpayer) or _read_date(payment_date) is None or not _positive_digits(amount)
            or not _positive_digits(revenue) or row[114:116] != "  " or tax_code != form):
        raise ValueError("Esperada guia federal Sicredi N original com referência, data, valor e complemento válidos.")
    if reference.strip(" ") and not aligned_identifier(reference):
        raise ValueError("O Seu Número de origem deve ser identificável e alinhado à esquerda.")
    if form == "17":
        components = (row[140:155], row[155:170], row[170:185])
        competence = row[134:140]
        valid = (
            registration_type in _GPS_REGISTRATION_TYPES and registration_format
            and competence.isascii() and competence.isdigit() and "01" <= competence[:2] <= "13"
            and _positive_digits(components[0]) and all(value.isascii() and value.isdigit() for value in components[1:])
            and row[185:230] == " " * 45
        )
    elif form == "16":
        components = (row[159:174], row[174:189], row[189:204])
        valid = (
            revenue != "6106" and registration_type in _GPS_REGISTRATION_TYPES and registration_format
            and (registration_type in ("01", "02") or _positive_digits(registration))
            and _read_date(row[134:142]) is not None and row[142:159].isascii() and row[142:159].isdigit()
            and _positive_digits(components[0]) and all(value.isascii() and value.isdigit() for value in components[1:])
            and _read_date(row[204:212]) is not None and row[212:230] == " " * 18
        )
    else:
        components = (row[164:179], row[179:194], row[194:209])
        valid = (
            revenue == "6106" and registration_type in _GPS_REGISTRATION_TYPES and registration_format
            and (registration_type in ("01", "02") or _positive_digits(registration))
            and _read_date(row[134:142]) is not None and row[142:157].isascii() and row[142:157].isdigit()
            and row[157:164].isascii() and row[157:164].isdigit() and _positive_digits(components[0])
            and all(value.isascii() and value.isdigit() for value in components[1:]) and row[209:230] == " " * 21
        )
    if not valid or int(amount) != sum(int(value) for value in components):
        raise ValueError("Esperada guia federal Sicredi N1, N2 ou N3 compatível com a forma do lote.")
    return reference.rstrip(" "), int(amount)


def cancellation(original_content: bytes, payer_references: tuple[str, ...], last_file_sequence: int,
                 generated_at: datetime, *, _validate_only: bool = False) -> bytes:
    if (not isinstance(payer_references, tuple) or (not payer_references and not _validate_only)
            or any(not isinstance(ref, str) or not aligned_identifier(ref) or ref.endswith(" ") or len(ref) > 20
                   for ref in payer_references) or len(set(payer_references)) != len(payer_references)):
        raise _InvalidField("payer_references", "Informe uma tupla de referências originais identificáveis e únicas.")
    if type(last_file_sequence) is not int or not 1 <= last_file_sequence < 999999:
        raise _InvalidField("last_file_sequence", "Informe o último NSA enviado ao convênio, de 1 a 999998.")
    if not isinstance(generated_at, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração do cancelamento.")
    rows = _read_rows(original_content, b"748", "Sicredi")
    if not 5 <= len(rows) <= 20004 or any(not row.isascii() or not row.isprintable() for row in rows):
        raise ValueError("Informe a remessa de inclusão Sicredi aceita, com um lote completo.")
    header, head, *details, tail, trailer = rows
    form = head[11:13]
    account = head[9:16] in ("2001045", "2010045", "2041045", "2045045")
    concession = head[9:16] == "2211012"
    tax = head[9:16] in _CURRENT_TAX_HEADERS
    boleto = head[9:16] in ("0330040", "0331040", "0347040")
    # A seção 5.2 reserva brancos em 223–230. A crítica AB também prevê 01 em 223–224.
    if (header[:17] != "74800000" + " " * 9 or header[102:143] != "SICREDI".ljust(40) + "1"
            or header[163:166] != "089" or not header[166:171].isdigit()
            or header[171:191] != " " * 20 or header[211:] != " " * 29
            or not _positive_digits(header[157:163]) or not _origin(header)
            or head[:9] != "74800011C" or not (account or boleto or concession or tax)
            or head[16] != " " or head[17:102] != header[17:102]
            or head[222:224] not in ("  ", "01") or head[224:] != " " * 16
            or any(row[3:8] != "00013" for row in details)
            or tail[:23] != "74800015" + " " * 9 + f"{len(details) + 2:06d}"
            or tail[41:] != "0" * 18 + " " * 181
            or trailer != "74899999" + " " * 9 + "000001" + f"{len(rows):06d}" + "000000" + " " * 205):
        raise ValueError("Esperado lote único A/B 089/045, J/J52 089/040, O ou N 089/012 com convênio e contagens correspondentes.")
    if (not (concession or tax) and len(rows) < 6) or ((concession or tax) and len(details) > 10000):
        raise ValueError("A remessa de inclusão Sicredi excede ou não atende a quantidade de registros esperada.")
    try:
        created = datetime.strptime(header[143:157], "%d%m%Y%H%M%S")
    except ValueError:
        raise ValueError("Data ou hora de geração inválida no arquivo de origem.") from None
    cancellation_time = generated_at.replace(tzinfo=None, microsecond=0)
    if created.strftime("%d%m%Y%H%M%S") != header[143:157] or cancellation_time <= created:
        raise _InvalidField("generated_at", "O horário da exclusão em segundos deve ser posterior ao da inclusão original.")
    if last_file_sequence < int(header[157:163]):
        raise _InvalidField("last_file_sequence", "O último NSA deve incluir a remessa original.")
    requested, found = set(payer_references), set()
    selected = []
    original_total = selected_total = 0
    pair = ("A", "B") if account else ("J", "J52")
    if concession:
        groups = _physical_groups(1, details, ("O",))
    elif tax:
        groups = _physical_groups(1, details, ("N",))
    else:
        groups = _physical_groups(1, details, pair, identify=_boleto_segment)
    for group in groups:
        if concession:
            if len(group) != 1:
                raise ValueError("Cada arrecadação deve conter somente o segmento O original.")
            row, = group
            reference, cents = _concession_fields(row)
            supplement = None
        elif tax:
            if len(group) != 1:
                raise ValueError("Cada guia tributária deve conter somente o segmento N original.")
            row, = group
            reference, cents = _tax_fields(row, form)
            supplement = None
        else:
            if len(group) != 2:
                raise ValueError("Cada pagamento deve conter seu complemento original.")
            row, supplement = group
            reference, cents = _payment_fields(row, supplement, form)
        original_total += cents
        if reference not in requested:
            continue
        if reference in found:
            raise _InvalidField("payer_references", "Uma referência selecionada consta mais de uma vez na remessa.")
        found.add(reference)
        selected_total += cents
        sequence = len(selected) + 1
        selected.append(row[:8] + f"{sequence:05d}" + row[13] + "999" + row[17:])
        if supplement is not None:
            selected.append(supplement[:8] + f"{sequence + 1:05d}" + supplement[13:])
    if tail[23:41] != f"{original_total:018d}":
        raise ValueError("O total do lote de origem diverge dos pagamentos.")
    if _validate_only:
        return b""
    if found != requested:
        raise _InvalidField("payer_references", "Há referência selecionada ausente da remessa original.")
    new_header = header[:143] + cancellation_time.strftime("%d%m%Y%H%M%S") + f"{last_file_sequence + 1:06d}" + header[163:]
    new_tail = tail[:17] + f"{len(selected) + 2:06d}{selected_total:018d}" + tail[41:]
    new_trailer = trailer[:23] + f"{len(selected) + 4:06d}" + trailer[29:]
    return "\r\n".join((new_header, head, *selected, new_tail, new_trailer, "")).encode("ascii")


def cancellation_batches(original_content: bytes, selections: tuple[tuple[int, str], ...],
                         last_file_sequence: int, generated_at: datetime) -> bytes:
    """Seleciona pagamentos por lote original e referência, com validação integral do arquivo."""
    if (not isinstance(selections, tuple) or not selections
            or any(not isinstance(item, tuple) or len(item) != 2 or type(item[0]) is not int
                   or not 1 <= item[0] <= 70 or not isinstance(item[1], str)
                   or not aligned_identifier(item[1]) or item[1].endswith(" ") or len(item[1]) > 20
                   for item in selections) or len(set(selections)) != len(selections)):
        raise _InvalidField("selections", "Informe pares únicos (número do lote original, referência identificável).")
    rows = _read_rows(original_content, b"748", "Sicredi")
    if len(rows) < 5 or len(rows) > 999999 or any(not row.isascii() or not row.isprintable() for row in rows):
        raise ValueError("Informe uma remessa Sicredi completa e válida.")
    if rows[-1][:17] != "74899999" + " " * 9 or rows[-1][29:] != "000000" + " " * 205:
        raise ValueError("Trailer de arquivo Sicredi inválido.")
    lots = _read_lots(rows, lambda _number, records, _processing: records, False,
                      "Informe ao menos um lote Sicredi.")
    if len(lots) > 70 or any(number > len(lots) for number, _reference in selections):
        raise _InvalidField("selections", "Informe lotes existentes, respeitando o limite Sicredi de 70 lotes.")
    selected_by_lot: dict[int, list[str]] = {}
    for number, reference in selections:
        selected_by_lot.setdefault(number, []).append(reference)
    completed = []
    new_header = None
    for number, lot in enumerate(lots, 1):
        normalized = [row[:3] + "0001" + row[7:] for row in lot]
        trailer = "74899999" + " " * 9 + "000001" + f"{len(normalized) + 2:06d}" + "000000" + " " * 205
        single = "\r\n".join((rows[0], *normalized, trailer, "")).encode("ascii")
        refs = tuple(selected_by_lot.get(number, ()))
        result = cancellation(single, refs, last_file_sequence, generated_at, _validate_only=not refs)
        if refs:
            result_rows = result.decode("ascii").splitlines()
            new_header = result_rows[0]
            completed.append(result_rows[1:-1])
    return _assemble_batches("748", new_header, completed, "000000" + " " * 205)
