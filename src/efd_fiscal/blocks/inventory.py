"""Registros do inventário de fim de período para o leiaute 021."""

from decimal import Decimal, ROUND_HALF_UP

from ..diagnostics import Diagnostic
from ..models import EfdInput, InventoryItem
from ..records import Record
from .base import _products, build_block


class InventoryError(ValueError):
    def __init__(self, diagnostic: Diagnostic) -> None:
        super().__init__(diagnostic.message)
        self.diagnostic = diagnostic


def _error(code: str, record: str, field: str, message: str) -> InventoryError:
    return InventoryError(Diagnostic(code, message, record=record, field=field))


def _amount(value: Decimal, scale: int, record: str, field: str) -> Decimal:
    if not isinstance(value, Decimal) or not value.is_finite() or value.is_signed():
        raise _error("INVALID_INVENTORY_VALUE", record, field, "Informe um Decimal finito sem sinal.")
    if value.as_tuple().exponent < -scale:
        raise _error("INVALID_INVENTORY_VALUE", record, field, f"Informe no máximo {scale} casas decimais.")
    return value


def _item_record(
    item: InventoryItem,
    *,
    product_units: dict[str, str],
    account_codes: set[str],
    requires_account: bool,
) -> Record:
    if not item.product_code or item.product_code not in product_units:
        raise _error("UNKNOWN_INVENTORY_PRODUCT", "H010", "COD_ITEM", "O item deve constar no cadastro 0200.")
    if not item.unit_code or item.unit_code != product_units[item.product_code]:
        raise _error("INVALID_INVENTORY_UNIT", "H010", "UNID", "Use a unidade de inventário do cadastro 0200.")
    if not item.account_code and requires_account:
        raise _error("MISSING_INVENTORY_ACCOUNT", "H010", "COD_CTA", "Informe a conta contábil do item.")
    if item.account_code and item.account_code not in account_codes:
        raise _error("UNKNOWN_INVENTORY_ACCOUNT", "H010", "COD_CTA", "A conta deve constar no cadastro 0500.")
    quantity = _amount(item.quantity, 3, "H010", "QTD")
    unit_value = _amount(item.unit_value, 6, "H010", "VL_UNIT")
    total = _amount(item.total, 2, "H010", "VL_ITEM")
    expected = (quantity * unit_value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if total != expected:
        raise _error("INVENTORY_ITEM_TOTAL_MISMATCH", "H010", "VL_ITEM",
                     f"O valor de {item.product_code} diverge da quantidade × valor unitário, arredondado aos centavos.")
    return Record("H010", (
        item.product_code, item.unit_code, quantity, unit_value, total,
        "0", None, None, item.account_code, None,
    ))


def build_block_h(data: EfdInput) -> list[Record]:
    """Monte o bloco H ou lance um erro com o diagnóstico do inventário."""
    snapshot = data.inventory
    if snapshot is None:
        if data.period_end.month == 2:
            raise _error("MISSING_INVENTORY", "H005", "DT_INV", "Informe o inventário para a escrituração de fevereiro.")
        return build_block("H", ())

    if snapshot.date != data.period_end:
        raise _error("INVALID_INVENTORY_DATE", "H005", "DT_INV", "Informe a data final do período para este inventário.")
    if snapshot.reason_code != "01":
        raise _error("UNSUPPORTED_INVENTORY_REASON", "H005", "MOT_INV", "O núcleo suporta o inventário de fim de período (01).")
    total = _amount(snapshot.total, 2, "H005", "VL_INV")
    if not total and snapshot.items:
        raise _error("INVALID_INVENTORY_TOTAL", "H005", "VL_INV", "O inventário de valor zero não pode conter itens.")

    product_units = {product.code: product.unit.code for product in _products(data)}
    account_codes = {account.code for account in data.accounts}
    seen: set[str] = set()
    items: list[Record] = []
    requires_account = data.establishment.profile in {"A", "B"}
    for item in snapshot.items:
        if item.product_code in seen:
            raise _error("DUPLICATE_INVENTORY_ITEM", "H010", "COD_ITEM", f"O item {item.product_code} já consta no inventário.")
        seen.add(item.product_code)
        items.append(_item_record(
            item, product_units=product_units, account_codes=account_codes, requires_account=requires_account,
        ))
    if total != sum((item.total for item in snapshot.items), Decimal(0)):
        raise _error("INVENTORY_TOTAL_MISMATCH", "H005", "VL_INV", "O valor do inventário deve ser igual à soma dos itens.")
    return build_block("H", [Record("H005", (snapshot.date, total, snapshot.reason_code)), *items])
