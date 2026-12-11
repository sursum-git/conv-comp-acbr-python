"""Identificação da conta de destino nos registros A/B Santander."""

from re import fullmatch


def _positive_digits(value: str) -> bool:
    return value.isascii() and value.isdigit() and bool(value.strip("0"))


def _document(kind: str, number: str) -> bool:
    if kind == "1":
        return number.startswith("000") and _positive_digits(number[3:])
    return kind == "2" and bool(number.strip("0")) and fullmatch(r"[A-Z0-9]{12}[0-9]{2}", number) is not None


def _destination(row: str, form: str, b: str | None) -> bool:
    bank, chamber = row[20:23], row[17:20]
    digit = row[41]
    if not (_positive_digits(row[23:28]) and _positive_digits(row[29:41]) and digit.isascii() and digit.isalnum()
            and row[43:73].strip()):
        return False
    identified = b is not None and _document(b[17], b[18:32])
    if form in ("01", "05"):
        optional_document = b is None or (b[17] == "0" and b[18:32] in (" " * 14, "0" * 14))
        return bank == "033" and chamber == "000" and (identified or optional_document)
    # G029 assume N para indicador em branco. TED judicial ou para IF e a rota 888 ficam para conferência.
    return (form == "03" and digit.isdigit() and b is not None and identified and b[231] in (" ", "N") and bank != "033"
            and _positive_digits(bank) and chamber in ("018", "810"))
