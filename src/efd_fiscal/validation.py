"""Verificações da entrada normalizada antes de entregar o TXT."""

import re
from collections.abc import Iterator
from dataclasses import fields, is_dataclass
from datetime import date
from decimal import Decimal
from functools import cache
from types import UnionType
from typing import get_args, get_origin, get_type_hints

from .blocks.assessment import IPI_WITHOUT_TAX
from .blocks.documents import invoice_value
from .diagnostics import Diagnostic
from .models import DocumentDirection, DocumentStatus, EfdInput
from .nfe import matches_nfe_key


_HINTS = cache(get_type_hints)
_ICMS = {"00", "02", "10", "15", "20", "30", "40", "41", "50", "51", "53", "60", "61", "70", "90"}
_MONOPHASE = {"02", "15", "53", "61"}
_NO_OWN_ICMS = {"30", "40", "41", "50", "60"}
_IPI_ENTRY = {"00", "01", "02", "03", "04", "05", "49"}
_IPI_EXIT = {"50", "51", "52", "53", "54", "55", "99"}
_ITEM_MONEY = {
    "total": ("C170", "VL_ITEM"), "icms_base": ("C190", "VL_BC_ICMS"), "icms_value": ("C190", "VL_ICMS"),
    "icms_st_base": ("C190", "VL_BC_ICMS_ST"), "icms_st_value": ("C190", "VL_ICMS_ST"),
    "icms_base_reduction": ("C190", "VL_RED_BC"), "ipi_base": ("C170", "VL_BC_IPI"), "ipi_value": ("C190", "VL_IPI"),
    "pis_base": ("C170", "VL_BC_PIS"), "pis_value": ("C100", "VL_PIS"), "cofins_base": ("C170", "VL_BC_COFINS"),
    "cofins_value": ("C100", "VL_COFINS"), "pis_st_value": ("C100", "VL_PIS_ST"), "cofins_st_value": ("C100", "VL_COFINS_ST"),
    "fcp_value": ("C191", "VL_FCP_OP"), "fcp_own_value": ("C191", "VL_FCP_OP"), "fcp_st_value": ("C191", "VL_FCP_ST"),
    "fcp_retained_value": ("C191", "VL_FCP_RET"), "fcp_destination_value": ("C101", "VL_FCP_UF_DEST"),
    "difal_value": ("C101", "VL_ICMS_UF_DEST"), "difal_destination_value": ("C101", "VL_ICMS_UF_DEST"),
    "difal_origin_value": ("C101", "VL_ICMS_UF_REM"),
}
_STATES = set("AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split())


def type_errors(value, expected=EfdInput, path="data") -> Iterator[Diagnostic]:
    """Valide tipos na fronteira pública antes de usar datas e somar Decimals."""
    origin = get_origin(expected)
    if origin is UnionType:
        if value is None:
            return
        expected = next(t for t in get_args(expected) if t is not type(None))
        origin = get_origin(expected)
    if origin is tuple and isinstance(value, tuple):
        item_type = get_args(expected)[0]
        for i, item in enumerate(value):
            yield from type_errors(item, item_type, f"{path}[{i}]")
    elif not isinstance(value, origin or expected) or (expected in (date, int) and type(value) is not expected):
        yield Diagnostic("INVALID_INPUT_TYPE", f"Tipo inválido para {path}.", field=path)
    elif isinstance(value, Decimal) and (not value.is_finite() or value.is_signed()):
        yield Diagnostic("INVALID_NUMBER", "Informe um decimal finito sem sinal.", field=path)
    elif is_dataclass(value):
        hints = _HINTS(type(value))
        for field in fields(value):
            yield from type_errors(getattr(value, field.name), hints[field.name], f"{path}.{field.name}")


def _valid_cpf(cpf: str) -> bool:
    if not re.fullmatch(r"[0-9]{11}", cpf) or len(set(cpf)) == 1:
        return False
    for end in (9, 10):
        weighted = sum(int(cpf[i]) * (end + 1 - i) for i in range(end))
        check = (weighted * 10 % 11) % 10
        if check != int(cpf[end]):
            return False
    return True


def input_errors(data: EfdInput) -> Iterator[Diagnostic]:
    if data.period_start > data.period_end or (data.period_start.year, data.period_start.month) != (
        data.period_end.year, data.period_end.month
    ):
        yield Diagnostic("INVALID_PERIOD", "Informe um período dentro da mesma competência.", "DT_INI", "0000")
    firm = data.establishment
    if not (firm.name and re.fullmatch(r"[A-Z0-9]{12}[0-9]{2}", firm.cnpj)
            and firm.state in _STATES and firm.state_registration
            and re.fullmatch(r"[0-9]{7}", firm.municipality_code) and firm.profile in {"A", "B", "C"}):
        yield Diagnostic("INVALID_ESTABLISHMENT", "Confira os dados do estabelecimento.", record="0000")
    if not (firm.address and firm.district and re.fullmatch(r"[0-9]{8}", firm.postal_code or "")):
        yield Diagnostic("INCOMPLETE_ADDRESS", "Informe CEP, endereço e bairro.", record="0005")
    if firm.is_industrial and not re.fullmatch(r"[0-9]{2}", firm.industrial_class or ""):
        yield Diagnostic("MISSING_INDUSTRIAL_CLASS", "Informe a classificação industrial.", "CLAS_ESTAB_IND", "0002")
    accountant = data.accountant
    if accountant is None or not (accountant.name and accountant.crc
                                  and accountant.email and re.fullmatch(r"[0-9]{7}", accountant.municipality_code or "")):
        yield Diagnostic("MISSING_ACCOUNTANT", "Informe nome, CPF, CRC, município e e-mail do contabilista.", record="0100")
    if accountant is not None and not _valid_cpf(accountant.cpf):
        yield Diagnostic("INVALID_ACCOUNTANT_CPF", "Confira o CPF do contabilista.", "CPF", "0100")
    if data.additional_required_records:
        yield Diagnostic("UNSUPPORTED_OBLIGATION", "O período exige registros complementares fora do recorte.",
                         reference=", ".join(data.additional_required_records))

    parties, products, units, observations = {}, {}, {}, {}
    def remember(seen, key, value, record):
        if not key or seen.setdefault(key, value) != value:
            yield Diagnostic("CONFLICTING_REGISTRATION", "Código vazio ou cadastro divergente para o código.",
                             record=record, reference=key)
    for product in data.products:
        yield from remember(products, product.code, product, "0200")
        yield from remember(units, product.unit.code, product.unit, "0190")

    keys = set()
    for doc in data.documents:
        key = doc.access_key
        def issue(code, message, field, record="C100"):
            return Diagnostic(code, message, field, record, key)
        if doc.model != "55":
            yield issue("UNSUPPORTED_DOCUMENT_MODEL", "Informe uma NF-e modelo 55.", "COD_MOD")
        if not (re.fullmatch(r"[0-9]{1,3}", doc.series) and re.fullmatch(r"[0-9]{1,9}", doc.number)
                and int(doc.number) > 0 and matches_nfe_key(key, doc.issue_date, doc.model, doc.number, doc.series)):
            yield issue("INVALID_ACCESS_KEY", "A chave é inválida ou diverge da NF-e.", "CHV_NFE")
        if key in keys:
            yield issue("DUPLICATE_DOCUMENT", "Chave repetida no período.", "CHV_NFE")
        keys.add(key)
        movement_date = doc.entry_exit_date or doc.issue_date
        if not data.period_start <= movement_date <= data.period_end or doc.issue_date > movement_date:
            yield issue("DOCUMENT_OUTSIDE_PERIOD", "Confira emissão e data de escrituração.", "DT_E_S")
        if doc.status == DocumentStatus.CANCELLED:
            continue
        if doc.participant is None:
            yield issue("MISSING_PARTICIPANT", "Informe o participante da NF-e.", "COD_PART")
        else:
            party = doc.participant
            yield from remember(parties, party.code, party, "0150")
            if not party.name or not re.fullmatch(r"[0-9]{4,5}", party.country_code):
                yield issue("INVALID_PARTICIPANT", "Confira nome e país do participante.", "COD_PART", "0150")
            if party.country_code.lstrip("0") == "1058" and not (
                bool(party.cnpj) != bool(party.cpf) and party.municipality_code and party.address
            ):
                yield issue("INVALID_PARTICIPANT", "Informe CNPJ ou CPF, município e endereço.", "COD_PART", "0150")
            if key[6:20] not in {firm.cnpj, party.cnpj, (party.cpf or "").zfill(14)}:
                yield issue("UNKNOWN_ISSUER", "O emitente da chave diverge dos cadastros.", "IND_EMIT")
        if doc.payment_indicator not in {"0", "1", "2"}:
            yield issue("INVALID_PAYMENT", "Informe o indicador de pagamento.", "IND_PGTO")
        if not doc.items:
            yield issue("MISSING_ITEMS", "Informe os itens da operação.", "VL_MERC")
        if any(value.as_tuple().exponent < -2 for value in (
            doc.ibs_in_total, doc.cbs_in_total, doc.selective_tax_in_total,
        )):
            yield issue("INVALID_TAX_TOTAL", "Informe os totais de IBS, CBS e IS com até duas casas decimais.", "VL_DOC")
        if doc.total is not None and doc.total != invoice_value(doc):
            yield issue("DOCUMENT_TOTAL_MISMATCH", "Total diverge das operações no recorte suportado.", "VL_DOC")
        if doc.total is not None and doc.total.as_tuple().exponent < -2:
            yield issue("INVALID_MONETARY_PRECISION", "Informe o total da nota com até duas casas decimais.", "VL_DOC")
        for item in doc.items:
            for attr, (record, field) in _ITEM_MONEY.items():
                amount = getattr(item, attr)
                if amount is not None and amount.as_tuple().exponent < -2:
                    yield issue("INVALID_MONETARY_PRECISION", "Informe o valor monetário com até duas casas decimais.",
                                field, record)
            suffix = item.icms_cst[1:]
            prefix = "123" if doc.direction == DocumentDirection.ENTRY else "567"
            if not (re.fullmatch(r"[0-8][0-9]{2}", item.icms_cst) and suffix in _ICMS - _MONOPHASE
                    and re.fullmatch(f"[{prefix}][0-9]{{3}}", item.cfop)):
                yield issue("UNSUPPORTED_TAX_COMBINATION", "Confira CST de ICMS, CFOP e sentido da operação.",
                            "CST_ICMS/CFOP", "C190")
            if item.icms_value and (item.icms_base is None or item.icms_rate is None):
                yield issue("MISSING_TAX_DETAIL", "Informe base e alíquota do ICMS destacado.", "VL_BC_ICMS", "C190")
            if suffix in _NO_OWN_ICMS and any((item.icms_base, item.icms_rate, item.icms_value)):
                yield issue("UNSUPPORTED_TAX_COMBINATION", "O CST informado não admite destaque de ICMS próprio.",
                            "CST_ICMS", "C190")
            ipi_codes = _IPI_ENTRY if doc.direction == DocumentDirection.ENTRY else _IPI_EXIT
            if (item.ipi_cst is not None or item.ipi_value or item.ipi_base) and item.ipi_cst not in ipi_codes:
                yield issue("UNSUPPORTED_TAX_COMBINATION", "Confira o CST do IPI e o sentido da operação.",
                            "CST_IPI", "C170")
            elif item.ipi_cst in IPI_WITHOUT_TAX and item.ipi_value:
                yield issue("UNSUPPORTED_TAX_COMBINATION", "O CST informado não admite valor de IPI destacado.",
                            "CST_IPI", "C170")
            if item.quantity == 0 or not item.product.description or not item.product.unit.description:
                yield issue("INVALID_ITEM", "Informe quantidade e dados cadastrais do item.", "COD_ITEM", "C170")
            if key[6:20] != firm.cnpj:
                if item.quantity.as_tuple().exponent < -5:
                    yield issue("INVALID_ITEM_QUANTITY", "Informe a quantidade com até cinco casas decimais.", "QTD", "C170")
                if item.product.item_type != "07" and item.unit is not None and item.unit.code != item.product.unit.code:
                    yield issue("UNSUPPORTED_UNIT_CONVERSION", "A unidade comercial requer fator de conversão.", "FAT_CONV", "0220")
            yield from remember(products, item.product.code, item.product, "0200")
            for unit in (item.product.unit, item.unit or item.product.unit):
                yield from remember(units, unit.code, unit, "0190")
        for adjustment in doc.adjustments:
            if not adjustment.observation_text:
                yield issue("MISSING_OBSERVATION", "Informe a observação associada ao C197.", "TXT", "0460")
            yield from remember(observations, adjustment.observation_code, adjustment.observation_text, "0460")
