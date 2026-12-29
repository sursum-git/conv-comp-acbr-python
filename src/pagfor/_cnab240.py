"""Formatação de campos e validações comuns aos adaptadores CNAB 240."""

from datetime import date
from decimal import Decimal
from unicodedata import combining, normalize

from .models import AccountPayment, BankAccount, DarfPayment, DarfSimplesPayment, PaymentRemittance, PostalAddress


_MAX_DETAIL_RECORDS = 999_995


class _InvalidField(ValueError):
    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field
        self.reference: str | None = None


class _InvalidRecordWidth(ValueError):
    """O registro gerado não possui a largura exigida pelo CNAB 240."""


def _text(value: str, width: int, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _InvalidField(field, "Texto obrigatório ausente.")
    decomposed = normalize("NFD", value.upper())
    text = "".join(char for char in decomposed if not combining(char))
    if not text.strip() or not text.isascii() or not text.isprintable() or len(text) > width:
        raise _InvalidField(field, f"Informe texto ASCII imprimível de até {width} posições.")
    return text.ljust(width)


def _identifier(value: str, width: int, field: str) -> str:
    if (not isinstance(value, str) or not value.strip() or len(value) > width
            or not value.isascii() or not value.isprintable()):
        raise _InvalidField(field, f"Informe um identificador ASCII imprimível de até {width} posições.")
    return value.ljust(width)


def _zero_padded_reference(value: str, width: int, field: str) -> str:
    if not isinstance(value, str) or not value.isascii() or (value and not value.isprintable()):
        raise _InvalidField(field, "Informe um identificador ASCII imprimível.")
    value = value.strip(" ")
    if len(value) > width:
        raise _InvalidField(field, f"Informe um identificador de até {width} posições.")
    return value.rjust(width, "0")


def _unique_schedule_number(value: str, seen: set[str], bank: str) -> str:
    number = _identifier(value, 20, "our_number")
    if not number.strip(" 0"):
        raise _InvalidField("our_number", f"Informe o Nosso Número atribuído pelo {bank}.")
    if number in seen:
        raise _InvalidField("our_number", "O lote contém mais de uma instrução para o mesmo Nosso Número.")
    seen.add(number)
    return number


def _digits(value: str | None, width: int, field: str, *, exact: bool = False) -> str:
    if not isinstance(value, str) or not value.isascii() or not value.isdigit():
        raise _InvalidField(field, "Informe somente dígitos de 0 a 9.")
    if len(value) > width or (exact and len(value) != width):
        raise _InvalidField(field, f"Tamanho incompatível com campo numérico de {width} posições.")
    return value.zfill(width)


def _collection_barcode48(value: str) -> str:
    if not isinstance(value, str) or len(value) not in (44, 48) or not value.startswith("8"):
        raise _InvalidField("barcode", "Informe 44 ou 48 dígitos de arrecadação, iniciando por 8.")
    return _digits(value, len(value), "barcode", exact=True).ljust(48)


def _tax_id(value: str, field: str = "tax_id") -> str:
    padded = _digits(value, 14, field)
    if len(value) not in (11, 14):
        raise _InvalidField(field, "Informe os 11 dígitos do CPF ou os 14 dígitos do CNPJ.")
    return padded


def _registration(tax_id: str) -> str:
    number = _tax_id(tax_id)
    return ("1" if len(tax_id) == 11 else "2") + number


def _tax_id_alphanumeric(tax_id: str, field: str = "tax_id") -> str:
    """Formata CPF ou CNPJ alfanumérico em campo CNAB que aceite o formato.

    Valida o formato, sem conferir os dígitos verificadores; não deve ser usado
    em campos cujo leiaute ainda exija apenas números.
    """
    if (isinstance(tax_id, str) and len(tax_id) == 14 and tax_id.isascii()
            and tax_id[:12].isalnum() and tax_id[:12].upper() == tax_id[:12]
            and tax_id[12:].isdigit()):
        return tax_id
    return _tax_id(tax_id, field)


def _registration_alphanumeric(tax_id: str) -> str:
    number = _tax_id_alphanumeric(tax_id)
    return ("1" if len(tax_id) == 11 else "2") + number


def _required_postal_address(address: PostalAddress) -> tuple[str, str, str, str, str, str, str]:
    """Normaliza o endereço obrigatório compartilhado por segmentos B CNAB."""
    if not isinstance(address, PostalAddress):
        raise _InvalidField("address", "Informe o endereço do favorecido.")
    postal_code = _digits(address.postal_code, 8, "postal_code", exact=True)
    if not postal_code.strip("0"):
        raise _InvalidField("postal_code", "Informe o CEP do favorecido.")
    state = _text(address.state, 2, "state").rstrip()
    if len(state) != 2 or not state.isalpha():
        raise _InvalidField("state", "Informe a UF com duas letras.")
    return (
        _text(address.street, 30, "street"),
        _text(address.number, 5, "number"),
        " " * 15 if address.complement == "" else _text(address.complement, 15, "complement"),
        " " * 15 if address.neighborhood == "" else _text(address.neighborhood, 15, "neighborhood"),
        _text(address.city, 20, "city"),
        postal_code,
        state,
    )


def _check_digit(value: str, field: str, *, allow_blank: bool = False) -> str:
    if allow_blank and value == " ":
        return value
    if not isinstance(value, str) or len(value) != 1 or not value.isascii() or not value.isalnum():
        raise _InvalidField(field, "Informe um dígito verificador alfanumérico.")
    return value.upper()


def _cents(value: Decimal, field: str = "amount", *, allow_zero: bool = False, integer_digits: int = 13) -> int:
    if not isinstance(value, Decimal) or not value.is_finite() or not 0 <= value < 10**integer_digits:
        raise _InvalidField(field, f"Informe um Decimal não negativo de até {integer_digits} posições inteiras.")
    if value == 0 and not allow_zero:
        raise _InvalidField(field, "O valor deve ser positivo.")
    fixed = format(value, ".2f")
    if Decimal(fixed) != value:
        raise _InvalidField(field, "O valor deve ser expresso em centavos inteiros.")
    return int(fixed.replace(".", ""))


def _record(*fields: str) -> str:
    line = "".join(fields)
    if len(line) != 240:
        raise _InvalidRecordWidth(f"Registro CNAB com {len(line)} posições. Esperadas 240.")
    return line


def _darf_amounts(payment: DarfPayment | DarfSimplesPayment, width: int = 15) -> tuple[int, int, int, int]:
    principal = _cents(payment.principal_amount, "principal_amount", integer_digits=width - 2)
    penalty = _cents(payment.penalty_amount, "penalty_amount", allow_zero=True, integer_digits=width - 2)
    interest = _cents(payment.interest_amount, "interest_amount", allow_zero=True, integer_digits=width - 2)
    total = principal + penalty + interest
    if total >= 10**width:
        raise _InvalidField("total", f"Total do DARF excede {width} posições em centavos.")
    return principal, penalty, interest, total


def _finish_transfer_file(
    bank: str, header: str, batch: str, details: list[str], total: int, *,
    batch_reserved: str = "0" * 24 + " " * 175, file_reserved: str = "000000" + " " * 205,
) -> bytes:
    if total >= 10**18:
        raise _InvalidField("total", "Total do lote excede 18 posições em centavos.")
    return _assemble_batch(bank, header, batch, details, f"{total:018d}" + batch_reserved, file_reserved)


def _assemble_batch(bank: str, header: str, batch: str, details: list[str],
                    batch_totals: str, file_reserved: str) -> bytes:
    count = len(details)
    if count > _MAX_DETAIL_RECORDS:
        raise _InvalidField("payments", f"O lote excede {_MAX_DETAIL_RECORDS} registros de detalhe.")
    subtotal = _record(bank, "00015", " " * 9, f"{count + 2:06d}", batch_totals)
    trailer = _record(bank, "99999", " " * 9, "000001", f"{count + 4:06d}", file_reserved)
    return "\r\n".join((header, batch, *details, subtotal, trailer, "")).encode("ascii")


def _assemble_batches(bank: str, header: str, batches: list[list[str]], file_reserved: str) -> bytes:
    if not batches:
        raise _InvalidField("batches", "Informe pelo menos um lote.")
    if len(batches) > 9998:
        raise _InvalidField("batches", "O arquivo CNAB 240 comporta no máximo 9.998 lotes.")
    rows: list[str] = []
    for number, batch in enumerate(batches, start=1):
        if not batch:
            raise _InvalidField("batches", "Informe os registros físicos de cada lote.")
        batch_number = f"{number:04d}"
        rows.extend(row[:3] + batch_number + row[7:] for row in batch)
    trailer = _record(bank, "99999", " " * 9, f"{len(batches):06d}", f"{len(rows) + 2:06d}", file_reserved)
    return "\r\n".join((header, *rows, trailer, "")).encode("ascii")


def _require_batch_remittances(
    remittances: tuple[PaymentRemittance, ...], *, allow_different_companies: bool = False,
) -> tuple[PaymentRemittance, ...]:
    if not isinstance(remittances, tuple) or not remittances:
        raise _InvalidField("remittances", "Informe uma tupla com pelo menos uma remessa.")
    if len(remittances) > 9998:
        raise _InvalidField("remittances", "O arquivo CNAB 240 comporta no máximo 9.998 lotes.")
    if not all(isinstance(remittance, PaymentRemittance) for remittance in remittances):
        raise _InvalidField("remittances", "Informe somente remessas de pagamento.")
    first = remittances[0]
    fields = ("sequence", "generated_at", "test_mode") if allow_different_companies else (
        "company", "sequence", "generated_at", "test_mode",
    )
    for field in fields:
        if any(getattr(remittance, field) != getattr(first, field) for remittance in remittances[1:]):
            raise _InvalidField(field, "As remessas multilote devem compartilhar o contexto do arquivo.")
    return remittances


def _require_account_representation(account: BankAccount, *, allowed_types: tuple[str | None, ...],
                                    allow_payment_account_number: bool = False) -> None:
    """Evita aceitar dados de conta que o perfil não representa na remessa."""
    if account.account_type not in allowed_types:
        raise _InvalidField("account_type", "O tipo de conta informado não é representado neste perfil.")
    if not allow_payment_account_number and account.payment_account_number is not None:
        raise _InvalidField("payment_account_number", "O perfil não representa o número da conta de pagamento.")


def _account(
    account: BankAccount, combined_digit: str | None, *,
    allow_blank_branch_digit: bool = False, allow_blank_account_digit: bool = False,
) -> str:
    return "".join((
        _digits(account.branch_number, 5, "branch_number"),
        _check_digit(account.branch_digit, "branch_digit", allow_blank=allow_blank_branch_digit),
        _digits(account.account_number, 12, "account_number"),
        _check_digit(account.account_digit, "account_digit", allow_blank=allow_blank_account_digit),
        " " if combined_digit is None else _check_digit(combined_digit, "branch_account_digit"),
    ))


def _transfer(
    payment: AccountPayment, destination: str, origin: str, *, ted_chambers: tuple[str, ...] = ("018",),
) -> tuple[str, str, str]:
    if destination == origin:
        if payment.transfer_method is not None:
            raise _InvalidField("transfer_method", "Crédito interno não admite modalidade TED/DOC.")
        if payment.transfer_code is not None:
            raise _InvalidField("transfer_code", "Crédito interno não admite finalidade TED/DOC.")
        return "01", "  ", "     "
    if payment.transfer_method == "DOC":
        if payment.clearing_house_code != "700":
            raise _InvalidField("clearing_house_code", "Informe a câmara 700 para DOC.")
        return "03", _digits(payment.transfer_code, 2, "transfer_code", exact=True), "     "
    if payment.transfer_method == "TED":
        if payment.clearing_house_code not in ted_chambers:
            raise _InvalidField("clearing_house_code", f"Informe a câmara {' ou '.join(ted_chambers)} para TED.")
        return "03", "  ", _digits(payment.transfer_code, 5, "transfer_code", exact=True)
    raise _InvalidField("transfer_method", "Para outro banco, informe TED ou DOC.")


def _date_field(value: date, field: str) -> str:
    if not isinstance(value, date):
        raise _InvalidField(field, "Informe uma data válida.")
    return f"{value.day:02d}{value.month:02d}{value.year:04d}"
