"""Remessa Itaú SISPAG, arquivo 080 ou perfil legado 081 e lotes 040 e 030."""

from datetime import datetime

from ._cnab240 import (
    _InvalidField, _InvalidRecordWidth, _MAX_DETAIL_RECORDS, _assemble_batch, _assemble_batches, _cents, _check_digit, _collection_barcode48,
    _date_field, _digits, _finish_transfer_file, _identifier, _record, _registration, _registration_alphanumeric,
    _tax_id_alphanumeric,
    _require_account_representation, _require_batch_remittances, _text,
)
from .diagnostics import Diagnostic, GenerationResult
from ._cnab240_batch_address import _batch_address_fields
from ._cnab240_boleto import _conventional_complement, _j_amounts, _j52_segments, _our_number as _optional_identifier, _reject_unsupported_dda
from ._cnab240_federal_tax import _resolve_acbr_federal_tax_compatibility
from ._itau_collection import _confirmed_barcode
from ._pix import (
    _SISPAG_STATIC_KEY, _pix_address_kind, _pix_registration, _transfer_b_fields, _transfer_txid_message_fields,
)
from ._itau_tributos import _informative_w_records, _tax_details, _tax_form, _tax_segment_b
from ._itau_manutencao import _schedule_details
from ._itau_payroll_statement import payroll_statement_records
from .models import (
    AccountPayment, BankAccount, Beneficiary, BoletoPayment, Company, ConcessionPayment,
    GnrePayment, IdentifiedParty, ItauAccountSegmentBPayment, ItauBoletoSegmentBPayment, ItauElectronicInvoicePayment, ItauInformativeWPayment, ItauInvoice, ItauInvoicePayment, ItauScheduleInstruction,
    ItauTaxSegmentB, MunicipalTaxPayment,
    ItauOrderPayment, ItauCheckPayment, ItauPayrollPayment, ItauPayrollStatementInstruction, ItauSalaryCardPayment, PaymentRemittance, PixTransferPayment, PostalAddress,
)


def _account_fields(account: BankAccount, *, pix_dict: bool = False) -> str:
    if not isinstance(account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária.")
    bank = _digits(account.bank_code, 3, "bank_code", exact=True)
    branch = _digits(account.branch_number, 5, "branch_number")
    number = _digits(account.account_number, 12, "account_number")
    branch_digit = _check_digit(account.branch_digit, "branch_digit", allow_blank=True)
    digit = _check_digit(account.account_digit, "account_digit", allow_blank=True)
    if account.branch_account_digit not in (None, " "):
        combined = _check_digit(account.branch_account_digit, "branch_account_digit")
        if digit not in (" ", combined):
            raise _InvalidField("branch_account_digit", "O DAC combinado deve coincidir com o DAC da conta.")
        digit = combined
    if bank == "341":
        if branch[0] != "0":
            raise _InvalidField("branch_number", "A agência Itaú tem até quatro dígitos.")
        if number[:6] != "000000":
            raise _InvalidField("account_number", "A conta Itaú tem até seis dígitos.")
        if branch_digit not in (" ", "0"):
            raise _InvalidField("branch_digit", "Use espaço ou zero para a agência Itaú.")
        _digits(digit, 1, "account_digit", exact=True)
    # Na conferência de conta externa no DICT, zero também pode fazer parte do DAC.
    ignored_digits = (" ",) if pix_dict and bank != "341" else (" ", "0")
    first_digit = branch_digit if branch_digit not in ignored_digits and digit not in ignored_digits else " "
    return branch + " " + number + first_digit + digit


def _company_fields(company: Company, *, allow_alphanumeric: bool = False) -> str:
    if not isinstance(company, Company):
        raise _InvalidField("company", "Informe a empresa.")
    account = _account_fields(company.bank_account)
    _require_account_representation(company.bank_account, allowed_types=(None, "01"))
    if company.bank_account.bank_code != "341":
        raise _InvalidField("bank_code", "A conta da empresa deve pertencer ao Itaú (341).")
    registration = (_registration_alphanumeric if allow_alphanumeric else _registration)(company.tax_id)
    return registration + " " * 20 + account + _text(company.name, 30, "name")


def _transfer_fields(
    payment: AccountPayment, destination: str, account: BankAccount, *, same_holder: bool,
) -> tuple[str, str, str, str]:
    if payment.ispb is not None:
        # A câmara 888 é a rota TED para corretora. O escritor ACBr registra o
        # ISPB no A; o B convencional permanece inalterado.
        broker_route = payment.transfer_method == "TED" or payment.clearing_house_code == "888"
        if not broker_route:
            raise _InvalidField("ispb", "A transferência convencional Itaú não aceita ISPB.")
        if payment.transfer_method != "TED":
            raise _InvalidField("transfer_method", "A rota ISPB Itaú exige TED.")
        if payment.clearing_house_code != "888":
            raise _InvalidField("clearing_house_code", "A TED Itaú por ISPB exige a câmara 888.")
        if account.account_type not in (None, "01"):
            raise _InvalidField("account_type", "A TED Itaú por ISPB aceita somente conta corrente.")
        if account.payment_account_number is not None:
            raise _InvalidField("payment_account_number", "A TED Itaú por ISPB não aceita conta de pagamento.")
        ispb = _digits(payment.ispb, 8, "ispb", exact=True)
        purpose = _digits(payment.transfer_code, 5, "transfer_code", exact=True)
        return ("43" if same_holder else "41"), "  ", purpose, ispb + "0" * 7
    if payment.clearing_house_code == "888":
        raise _InvalidField("ispb", "Informe o ISPB para a TED Itaú pela câmara 888.")
    if account.account_type not in (None, "01", "03"):
        raise _InvalidField(
            "account_type", "Informe conta corrente (None ou 01) ou poupança Itaú (03).",
        )
    if account.payment_account_number is not None:
        raise _InvalidField(
            "payment_account_number", "A transferência convencional Itaú não aceita conta de pagamento.",
        )
    if account.account_type == "03":
        if destination != "341":
            raise _InvalidField("account_type", "Conta poupança Itaú aceita somente crédito interno na forma 05.")
        if payment.clearing_house_code != "000":
            raise _InvalidField("clearing_house_code", "Informe a câmara 000 para crédito em poupança Itaú.")
        if payment.transfer_method is not None:
            raise _InvalidField("transfer_method", "Para crédito em poupança, omita a modalidade.")
        if payment.transfer_code is not None:
            raise _InvalidField("transfer_code", "Para crédito em poupança, omita a finalidade.")
        return "05", "  ", "     ", "0" * 15
    if payment.clearing_house_code != "000":
        raise _InvalidField("clearing_house_code", "Informe a câmara 000 para pagamento em conta corrente.")
    if destination == "341":
        if payment.transfer_method is not None:
            raise _InvalidField("transfer_method", "Para crédito interno, omita a modalidade.")
        if payment.transfer_code is not None:
            raise _InvalidField("transfer_code", "Para crédito interno, omita a finalidade.")
        return ("06" if same_holder else "01"), "  ", "     ", "0" * 15
    if payment.transfer_method == "DOC":
        purpose = _digits(payment.transfer_code, 2, "transfer_code", exact=True)
        if not ("01" <= purpose <= "13" or purpose == "99"):
            raise _InvalidField("transfer_code", "Informe uma finalidade DOC de 01 a 13 ou 99.")
        return ("07" if same_holder else "03"), purpose, "     ", "0" * 15
    if payment.transfer_method == "TED":
        if same_holder and destination == "000":
            raise _InvalidField("bank_code", "A TED de mesma titularidade exige banco COMPE externo.")
        return ("43" if same_holder else "41"), "  ", _digits(payment.transfer_code, 5, "transfer_code", exact=True), "0" * 15
    raise _InvalidField("transfer_method", "Para outro banco, informe TED ou DOC.")


def _pix_banking_data_fields(payment: PixTransferPayment) -> tuple[str, str, str, str, str, str]:
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", "Informe o favorecido com conta bancária.")
    bank_account = beneficiary.bank_account
    if not isinstance(bank_account, BankAccount):
        raise _InvalidField("bank_account", "Informe a conta bancária.")
    destination = _digits(bank_account.bank_code, 3, "bank_code", exact=True)
    if destination == "000":
        raise _InvalidField("bank_code", "Informe o banco do favorecido.")
    if payment.ispb is not None:
        raise _InvalidField("ispb", "O Pix por dados bancários Itaú não aceita ISPB.")
    if bank_account.account_type == "02":
        account = _digits(
            bank_account.payment_account_number, 20, "payment_account_number", exact=True,
        )
        payment_branch = _digits(bank_account.branch_number, 5, "branch_number")
        if (not isinstance(bank_account.account_number, str)
                or bank_account.account_number.strip(" 0")):
            raise _InvalidField("account_number", "A conta convencional não é representada no Pix para conta de pagamento.")
        for field in ("branch_digit", "account_digit", "branch_account_digit"):
            if getattr(bank_account, field) not in (None, "", " "):
                raise _InvalidField(field, "O dígito convencional não é representado no Pix para conta de pagamento.")
        transfer_identifier = "PG"
    elif bank_account.account_type in ("01", "03"):
        if bank_account.payment_account_number is not None:
            raise _InvalidField(
                "payment_account_number",
                "Informe conta de pagamento somente com account_type 02.",
            )
        account = _account_fields(bank_account, pix_dict=True)
        payment_branch = " " * 5
        transfer_identifier = bank_account.account_type
    else:
        raise _InvalidField(
            "account_type",
            "Informe conta corrente (01), de pagamento (02) ou poupança (03) no Pix por dados bancários Itaú.",
        )
    registration = _pix_registration(beneficiary.tax_id)
    fields = (
        "B05 " + registration
        + _transfer_txid_message_fields(payment, txid_width=30, message_width=65, allow_txid=True)
        + " " * 100
    )
    return destination, account, registration, transfer_identifier, fields, payment_branch


def _segments(
    payment: AccountPayment | PixTransferPayment, index: int, company_tax_id: str, *, same_holder: bool | None = None,
    allow_alphanumeric: bool = False,
) -> tuple[str, str, str, int]:
    beneficiary = payment.beneficiary
    pix = isinstance(payment, PixTransferPayment)
    pix_banking_data = pix and payment.pix_key is None
    payment_branch = " " * 5
    if pix_banking_data:
        destination, account, registration, transfer_identifier, fields, payment_branch = _pix_banking_data_fields(payment)
    else:
        if not isinstance(beneficiary, Beneficiary) and not (pix and isinstance(beneficiary, IdentifiedParty)):
            raise _InvalidField("beneficiary", "Informe o favorecido.")
        formatter = _registration_alphanumeric if allow_alphanumeric and not pix else _registration
        registration = formatter(beneficiary.tax_id)
        if isinstance(beneficiary, Beneficiary):
            account = _account_fields(beneficiary.bank_account, pix_dict=pix)
            destination = beneficiary.bank_account.bank_code
        else:
            destination, account = "000", "00000 " + "0" * 12 + "  "
    prefix = f"34100013{index:05d}"
    if pix:
        form, doc, ted = "45", "  ", "     "
        chamber = "009"
        if pix_banking_data:
            transfer_identification = "0" * 8 + transfer_identifier + "0" * 5
        else:
            transfer_identification = "0" * 8 + "04" + "0" * 5
            fields = _transfer_b_fields(payment, registration, static_keys=_SISPAG_STATIC_KEY,
                                        reserved_width=30, message_width=65, key_width=100)
        identification = _record(prefix, fields, " " * 13)
    else:
        form, doc, ted, transfer_identification = _transfer_fields(
            payment, destination, beneficiary.bank_account,
            same_holder=registration == (_registration_alphanumeric if allow_alphanumeric else _registration)(company_tax_id)
            if same_holder is None else same_holder,
        )
        chamber = payment.clearing_house_code
        identification = _record(prefix, "B   ", registration, " " * 30, "00000", " " * 50,
                                 "0" * 8, " " * 115)
    cents = _cents(payment.amount)
    detail = _record(
        prefix, "A000", chamber, destination, account, _text(beneficiary.name, 30, "name"),
        _identifier(payment.reference, 20, "reference"), _date_field(payment.payment_date, "payment_date"),
        "REA", transfer_identification, f"{cents:015d}", " " * 20, "0" * 23, " " * 20, "000000", registration[1:],
        doc, ted, payment_branch, "0", " " * 10,
    )
    return detail, identification, form, cents


def _branch_payment_segment(payment: ItauOrderPayment | ItauCheckPayment, index: int) -> tuple[str, int]:
    """Serializa OP ou cheque sem criar uma conta de crédito fictícia."""
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, IdentifiedParty):
        raise _InvalidField("beneficiary", "Informe o favorecido do pagamento Itaú.")
    registration = _registration(beneficiary.tax_id)
    branch_field = "withdrawal_branch" if isinstance(payment, ItauOrderPayment) else "pickup_branch"
    branch = _digits(getattr(payment, branch_field), 4, branch_field, exact=True)
    if not branch.strip("0"):
        raise _InvalidField(branch_field, "Informe a agência Itaú de retirada.")
    cents = _cents(payment.amount)
    return _record(
        "34100013", f"{index:05d}", "A000", "000", "341",
        "0" + branch + " " + "0" * 12 + " 0",
        _text(beneficiary.name, 30, "beneficiary.name"), _identifier(payment.reference, 20, "reference"),
        _date_field(payment.payment_date, "payment_date"), "REA", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 23, " " * 20, "000000", registration[1:], " " * 12, "0", " " * 10,
    ), cents


def _electronic_invoice_segment(payment: ItauElectronicInvoicePayment, index: int, company_tax_id: str, *,
                                has_segment_b: bool = False) -> tuple[str, int]:
    """Serializa A da forma 32 conforme notas 15, 31 e 32 do SISPAG."""
    beneficiary = payment.beneficiary
    if not isinstance(beneficiary, (Beneficiary, IdentifiedParty)):
        raise _InvalidField("beneficiary", "Informe o favorecido da liquidação eletrônica.")
    kind = payment.identification_type
    if kind not in ("1", "2", "3"):
        raise _InvalidField("identification_type", "Informe 1, 2 ou 3 para identificar a liquidação.")
    if isinstance(beneficiary, Beneficiary):
        account = beneficiary.bank_account
        if not isinstance(account, BankAccount):
            raise _InvalidField("bank_account", "Informe a conta do favorecido.")
        if account.account_type not in (None, "01") or account.payment_account_number is not None:
            raise _InvalidField("account_type", "Informe a conta convencional do favorecido.")
        bank = _digits(account.bank_code, 3, "bank_code", exact=True)
        if not bank.strip("0") or not str(account.branch_number).strip("0") or not str(account.account_number).strip("0"):
            raise _InvalidField("bank_account", "Informe banco, agência e conta identificáveis.")
        account_fields = _account_fields(account)
    else:
        if kind == "2":
            raise _InvalidField("bank_account", "A identificação por nota fiscal exige agência e conta do favorecido.")
        # Para tipo 1, a aceitação sem conta precisa ser confirmada com o banco.
        bank, account_fields = "000", " " * 20
    registration = "0" * 14 if beneficiary.tax_id == "" else _registration(beneficiary.tax_id)[1:]
    if len(beneficiary.tax_id) == 14 and registration.startswith("00000") and not has_segment_b:
        raise _InvalidField("beneficiary.tax_id", "CNPJ iniciado por cinco zeros exige segmento B para identificar o favorecido.")
    if kind == "1":
        if len(beneficiary.tax_id) != 14 or not registration.strip("0"):
            raise _InvalidField("beneficiary.tax_id", "Informe o CNPJ do cedente para a identificação tipo 1.")
        if payment.identification != "":
            raise _InvalidField("identification", "Na identificação tipo 1, omita o número da nota ou CNPJ terceiro.")
        identification = "0" * 14
    elif kind == "2":
        number = _digits(payment.identification, 8, "identification")
        if not number.strip("0"):
            raise _InvalidField("identification", "Informe um número de nota fiscal positivo.")
        identification = number + " " * 6
    else:
        identification = _digits(payment.identification, 14, "identification", exact=True)
        if not identification.strip("0") or identification == company_tax_id:
            raise _InvalidField("identification", "Informe o CNPJ de terceiro ou filial diferente do pagador.")
    cents = _cents(payment.amount)
    return _record(
        "34100013", f"{index:05d}", "A000", "000", bank, account_fields,
        _text(beneficiary.name, 30, "beneficiary.name"), _identifier(payment.reference, 20, "reference"),
        _date_field(payment.payment_date, "payment_date"), "REA", "0" * 15, f"{cents:015d}",
        " " * 20, "0" * 23, identification, " " * 6, "000000", registration,
        kind, " " * 11, "0", " " * 10,
    ), cents


def _invoice_payment(payment: AccountPayment | ItauOrderPayment | ItauCheckPayment | ItauInvoicePayment | ItauAccountSegmentBPayment) -> tuple[AccountPayment | ItauOrderPayment | ItauCheckPayment, tuple[ItauInvoice, ...]]:
    if isinstance(payment, ItauAccountSegmentBPayment):
        payment = payment.payment
    if isinstance(payment, (AccountPayment, ItauOrderPayment, ItauCheckPayment)):
        return payment, ()
    if not isinstance(payment, ItauInvoicePayment) or not isinstance(payment.payment, (AccountPayment, ItauOrderPayment, ItauCheckPayment)):
        raise _InvalidField("payment", "Informe um pagamento em conta, OP ou cheque para as faturas Itaú.")
    invoices = payment.invoices
    if not isinstance(invoices, tuple) or not invoices or not all(isinstance(invoice, ItauInvoice) for invoice in invoices):
        error = _InvalidField("invoices", "Informe uma tupla não vazia de faturas Itaú.")
        error.reference = payment.payment.reference
        raise error
    return payment.payment, invoices


def _salary_account_payment(
    account_payment: object, *, label: str, allowed_account_types: tuple[str | None, ...],
) -> AccountPayment:
    if not isinstance(account_payment, AccountPayment):
        raise _InvalidField("payment", f"Informe um pagamento em conta para {label}.")
    beneficiary = account_payment.beneficiary
    if not isinstance(beneficiary, Beneficiary):
        raise _InvalidField("beneficiary", f"Informe o favorecido com conta Itaú para {label}.")
    if not isinstance(beneficiary.bank_account, BankAccount) or beneficiary.bank_account.bank_code != "341":
        raise _InvalidField("bank_code", f"{label} exige conta do favorecido no banco 341.")
    if beneficiary.bank_account.account_type not in allowed_account_types:
        raise _InvalidField("account_type", f"{label} exige conta corrente Itaú estruturada.")
    if beneficiary.bank_account.payment_account_number is not None:
        raise _InvalidField(
            "payment_account_number", f"{label} não aceita número bruto de cartão ou conta de pagamento.",
        )
    if account_payment.ispb is not None:
        raise _InvalidField("ispb", f"{label} não aceita ISPB.")
    if account_payment.bb_conventional_b:
        raise _InvalidField("bb_conventional_b", f"{label} não aceita complemento B do Banco do Brasil.")
    return account_payment


def _salary_card_payment(payment: ItauSalaryCardPayment) -> AccountPayment:
    """Restringe a forma 60 ao A estruturado que o escritor Itaú do ACBr produz."""
    if not isinstance(payment, ItauSalaryCardPayment):
        raise _InvalidField("payments", "Informe um Cartão Salário Itaú.")
    return _salary_account_payment(payment.payment, label="o Cartão Salário Itaú", allowed_account_types=(None,))


def _payroll_payment(payment: ItauPayrollPayment) -> AccountPayment:
    if not isinstance(payment, ItauPayrollPayment):
        raise _InvalidField("payments", "Informe uma folha convencional Itaú.")
    return _salary_account_payment(
        payment.payment, label="a folha convencional Itaú", allowed_account_types=(None, "01"),
    )


def _salary_segment(
    account_payment: AccountPayment, index: int, company_tax_id: str, *, force_form_01: bool,
) -> tuple[str, int]:
    detail, _ignored_b, form, cents = _segments(
        account_payment, index, company_tax_id, same_holder=False if force_form_01 else None,
    )
    if form != "01":
        raise _InvalidField("bank_code", "A folha Itaú exige crédito interno em conta corrente.")
    return detail, cents


def _salary_card_segment(payment: ItauSalaryCardPayment, index: int, company_tax_id: str) -> tuple[str, int]:
    account_payment = _salary_card_payment(payment)
    return _salary_segment(account_payment, index, company_tax_id, force_form_01=False)


def _payroll_segment(payment: ItauPayrollPayment, index: int, company_tax_id: str) -> tuple[str, int]:
    return _salary_segment(_payroll_payment(payment), index, company_tax_id, force_form_01=True)


def _address_segment_b(tax_id: str, address: object, email: str, index: int, *,
                       allow_alphanumeric: bool = False) -> str:
    b = _tax_segment_b(ItauTaxSegmentB(tax_id, address), index, allow_alphanumeric=allow_alphanumeric)
    email_field = " " * 100 if email == "" else _identifier(email, 100, "email")
    return b[:127] + email_field + b[227:]


def _salary_records(
    payment: ItauPayrollPayment | ItauSalaryCardPayment, detail: str, index: int, *,
    require_statement_address: bool = True,
) -> tuple[str, ...]:
    if payment.history_code is not None:
        if payment.history_code not in tuple(f"HP{i:02d}" for i in range(1, 15)):
            raise _InvalidField("history_code", "Informe um histórico de HP01 a HP14.")
        detail = detail[:177] + payment.history_code + detail[181:]
    records = (detail,)
    if isinstance(payment, ItauPayrollPayment):
        if payment.address is None:
            if payment.email != "":
                raise _InvalidField("address", "Informe o endereço para gerar o segmento B com e-mail.")
            if payment.statement is not None and require_statement_address:
                raise _InvalidField("address", "O holerite exige segmento B com identificação do empregado.")
        else:
            records += (_address_segment_b(payment.payment.beneficiary.tax_id, payment.address, payment.email, index),)
        if payment.statement is not None:
            records += payroll_statement_records(payment.statement, index)
    return records


def _payroll_statement_maintenance(payments: tuple, company: str, header: str, company_tax_id: str) -> bytes:
    """Instrui mudanças no demonstrativo sem alterar o pagamento original."""
    details = []
    seen = set()
    purposes = set()
    history = False
    movements = {"include": "004", "change": "512", "delete": "998"}
    for index, instruction in enumerate(payments, 1):
        try:
            if not isinstance(instruction, ItauPayrollStatementInstruction):
                raise _InvalidField("payments", "Separe as instruções de holerite das demais operações.")
            if not isinstance(instruction.action, str) or instruction.action not in movements:
                raise _InvalidField("action", "Informe include, change ou delete para o holerite.")
            payment = instruction.payment
            if not isinstance(payment, ItauPayrollPayment) or payment.statement is None:
                raise _InvalidField("payment", "Informe o pagamento de folha com os dados completos do holerite.")
            number = _identifier(instruction.our_number, 15, "our_number")
            if not number.strip(" 0") or number in seen:
                raise _InvalidField("our_number", "Informe Nosso Número válido e único no lote.")
            seen.add(number)
            a, _cents_value = _payroll_segment(payment, index, company_tax_id)
            records = _salary_records(payment, a, index, require_statement_address=False)
            a = records[0]
            details.extend((a[:14] + movements[instruction.action] + a[17:134] + number + a[149:], *records[1:]))
            purposes.add(payment.statement.purpose)
            history = history or payment.history_code is not None
        except _InvalidField as error:
            error.reference = getattr(instruction, "our_number", None)
            raise
    if len(purposes) != 1:
        raise _InvalidField("purpose", "Informe a mesma finalidade de holerite para todo o lote.")
    batch = _batch_header(company, "30", "01", "040")
    if history:
        batch = batch[:32] + "1707" + batch[36:]
    batch = batch[:102] + purposes.pop() + batch[104:]
    return _finish_salary_file(header, batch, details, 0)


def _invoice_segment(invoice: ItauInvoice, index: int) -> str:
    if not isinstance(invoice, ItauInvoice):
        raise _InvalidField("invoices", "Informe uma fatura Itaú válida.")
    csll = _cents(invoice.csll, "invoice.csll", allow_zero=True, integer_digits=13)
    nominal = _cents(invoice.nominal_amount, "invoice.nominal_amount", integer_digits=13)
    values = (
        _cents(invoice.pis, "invoice.pis", allow_zero=True, integer_digits=13),
        _cents(invoice.income_tax, "invoice.income_tax", allow_zero=True, integer_digits=13),
        _cents(invoice.iss, "invoice.iss", allow_zero=True, integer_digits=13),
        _cents(invoice.cofins, "invoice.cofins", allow_zero=True, integer_digits=13),
        _cents(invoice.discount, "invoice.discount", allow_zero=True, integer_digits=13),
        _cents(invoice.abatement, "invoice.abatement", allow_zero=True, integer_digits=13),
        _cents(invoice.other_deductions, "invoice.other_deductions", allow_zero=True, integer_digits=13),
        _cents(invoice.interest, "invoice.interest", allow_zero=True, integer_digits=13),
        _cents(invoice.fine, "invoice.fine", allow_zero=True, integer_digits=13),
        _cents(invoice.other_additions, "invoice.other_additions", allow_zero=True, integer_digits=13),
    )
    return _record(
        "34100013", f"{index:05d}", "C", f"{csll:015d}", " " * 8,
        _date_field(invoice.due_date, "invoice.due_date"), f"{nominal:015d}",
        *(f"{value:015d}" for value in values), _identifier(invoice.reference, 20, "invoice.reference"), " " * 10,
    )


def _payment_reference(payment: object) -> str | None:
    if isinstance(payment, ItauInformativeWPayment):
        return _payment_reference(payment.payment)
    if isinstance(payment, ItauBoletoSegmentBPayment):
        return _payment_reference(payment.payment)
    if isinstance(payment, ItauAccountSegmentBPayment):
        return _payment_reference(payment.payment)
    if isinstance(payment, ItauInvoicePayment):
        return _payment_reference(payment.payment)
    if isinstance(payment, ItauSalaryCardPayment):
        return payment.payment.reference if isinstance(payment.payment, AccountPayment) else None
    if isinstance(payment, ItauPayrollPayment):
        return payment.payment.reference if isinstance(payment.payment, AccountPayment) else None
    if isinstance(payment, (ItauOrderPayment, ItauCheckPayment, ItauElectronicInvoicePayment)):
        return payment.reference
    if isinstance(payment, (AccountPayment, PixTransferPayment)):
        return payment.reference
    return getattr(payment, "payer_reference", None)


def _payment_group(payment: object) -> str | type[object]:
    if isinstance(payment, ItauInformativeWPayment):
        return _payment_group(payment.payment)
    if isinstance(payment, ItauBoletoSegmentBPayment):
        return _payment_group(payment.payment)
    if isinstance(payment, (ItauInvoicePayment, ItauAccountSegmentBPayment)):
        return _payment_group(payment.payment)
    if isinstance(payment, AccountPayment):
        return "account"
    if isinstance(payment, ItauSalaryCardPayment):
        return "salary_card"
    if isinstance(payment, ItauPayrollPayment):
        return "payroll"
    if isinstance(payment, ItauOrderPayment):
        return "order_payment"
    if isinstance(payment, ItauCheckPayment):
        return "check_payment"
    if isinstance(payment, ItauElectronicInvoicePayment):
        return "electronic_invoice"
    if isinstance(payment, PixTransferPayment):
        return "pix"
    return type(payment)


def _allows_alphanumeric_company(payment: object) -> bool:
    boleto = payment.payment if isinstance(payment, ItauBoletoSegmentBPayment) else payment
    conventional_boleto = isinstance(boleto, BoletoPayment) and boleto.pix_key is None and boleto.pix_txid is None
    return _payment_group(payment) == "account" or conventional_boleto


def _preflight_invoice_detail_limit(payments: tuple[object, ...]) -> None:
    detail_count = 0
    for payment in payments:
        if isinstance(payment, ItauBoletoSegmentBPayment):
            if not isinstance(payment.payment, BoletoPayment):
                raise _InvalidField("payment", "Informe um boleto para o segmento B Itaú.")
            if not isinstance(payment.invoices, tuple) or not all(isinstance(invoice, ItauInvoice) for invoice in payment.invoices):
                error = _InvalidField("invoices", "Informe uma tupla de faturas Itaú válidas.")
                error.reference = payment.payment.payer_reference
                raise error
            detail_count += 3 + len(payment.invoices)
            reference = payment.payment.payer_reference
        elif isinstance(payment, BoletoPayment):
            detail_count += 2
            reference = payment.payer_reference
        elif isinstance(payment, ItauAccountSegmentBPayment) and isinstance(payment.payment, ItauElectronicInvoicePayment):
            detail_count += 2
            reference = payment.payment.reference
        elif isinstance(payment, ItauElectronicInvoicePayment):
            detail_count += 1
            reference = payment.reference
        elif isinstance(payment, (AccountPayment, ItauOrderPayment, ItauCheckPayment, ItauInvoicePayment, ItauAccountSegmentBPayment)):
            account_payment, invoices = _invoice_payment(payment)
            detail_count += (2 if isinstance(account_payment, AccountPayment) or isinstance(payment, ItauAccountSegmentBPayment) else 1) + len(invoices)
            reference = account_payment.reference
        else:
            continue
        if detail_count > _MAX_DETAIL_RECORDS:
            error = _InvalidField("payments", f"O lote excede {_MAX_DETAIL_RECORDS} registros de detalhe.")
            error.reference = reference
            raise error


def _boleto_b_records(entry: ItauBoletoSegmentBPayment, index: int) -> tuple[list[str], str, int]:
    payment = entry.payment
    if not isinstance(payment, BoletoPayment):
        raise _InvalidField("payment", "Informe um boleto para o segmento B Itaú.")
    if payment.pix_key is not None or payment.pix_txid is not None:
        raise _InvalidField("payment", "O complemento B de boleto não está confirmado para QR Pix.")
    if not isinstance(entry.invoices, tuple) or not all(isinstance(invoice, ItauInvoice) for invoice in entry.invoices):
        raise _InvalidField("invoices", "Informe uma tupla de faturas Itaú válidas.")
    records, form, paid = _boleto(payment, index)
    if not isinstance(payment.beneficiary, IdentifiedParty):
        raise _InvalidField("beneficiary", "Informe o favorecido identificado do boleto.")
    records.append(_address_segment_b(payment.beneficiary.tax_id, entry.address, entry.email, index,
                                      allow_alphanumeric=True))
    invoices = tuple(_invoice_segment(invoice, index) for invoice in entry.invoices)
    records.extend(invoices)
    return records, form, paid


def _boleto(payment: BoletoPayment, sequence: int) -> tuple[list[str], str, int]:
    _reject_unsupported_dda(payment, "Itaú")
    qr = payment.pix_key is not None or payment.pix_txid is not None
    if qr:
        _pix_address_kind(payment.pix_key, allow_https=False, static_keys=_SISPAG_STATIC_KEY)
        if payment.barcode not in ("", "0" * 44):
            raise _InvalidField("barcode", "Para QR Pix informe o código de barras vazio ou zerado.")
        if payment.sacador_avalista is not None:
            raise _InvalidField("sacador_avalista", "O J52 Pix reserva esta posição à chave ou URL.")
        key = _identifier(payment.pix_key, 77, "pix_key")
        txid = " " * 32 if payment.pix_txid in (None, "") else _identifier(payment.pix_txid, 32, "pix_txid")
        form, barcode, complement = "47", "0" * 44, key + txid
    else:
        barcode = _digits(payment.barcode, 44, "barcode", exact=True)
        if barcode[3] != "9":
            raise _InvalidField("barcode", "Informe um código de barras de boleto em reais.")
        form = "30" if barcode.startswith("341") else "31"
        complement = _conventional_complement(payment.sacador_avalista, tax_id_formatter=_tax_id_alphanumeric)
    if payment.our_number != "":
        raise _InvalidField("our_number", "Deixe o nosso número vazio na remessa Itaú.")
    if isinstance(payment.beneficiary, IdentifiedParty) and payment.beneficiary.tax_id in ("0" * 11, "0" * 14):
        raise _InvalidField("beneficiary.tax_id", "Informe o CPF ou CNPJ do beneficiário.")
    amounts, paid = _j_amounts(payment, qr=qr, require_zero_nominal=False)
    detail = _record(
        "34100013", f"{sequence:05d}", "J000", barcode, _text(payment.beneficiary_name, 30, "beneficiary_name"),
        amounts, _optional_identifier(payment.payer_reference, 20, "payer_reference"), " " * 38,
    )
    if qr:
        complement_records = _j52_segments(payment, sequence, "341", (complement,), movement_type="0")
    else:
        complement_records = _j52_segments(payment, sequence, "341", (complement,), movement_type="0",
                                            tax_id_formatter=_tax_id_alphanumeric)
    return [detail, *complement_records], form, paid


def _concession(payment: ConcessionPayment, sequence: int) -> tuple[list[str], str, int]:
    barcode = _collection_barcode48(payment.barcode)
    if payment.our_number != "":
        raise _InvalidField("our_number", "Deixe o nosso número vazio na remessa Itaú.")
    cents = _cents(payment.payment_amount, "payment_amount")
    name = _identifier(payment.concessionaire_name, 30, "concessionaire_name")
    detail = _collection_detail(payment, sequence, barcode, name, cents)
    return [detail], "13", cents


def _municipal_tax(payment: MunicipalTaxPayment, sequence: int) -> tuple[list[str], str, int]:
    barcode = _collection_barcode48(payment.barcode)
    if not payment.barcode.startswith("81"):
        raise _InvalidField("barcode", "Informe um código de arrecadação municipal iniciado por 81.")
    cents = _cents(payment.payment_amount, "payment_amount")
    if _confirmed_barcode(payment.barcode, payment.payment_amount, exceptional_mod11_digit=1) is None:
        raise _InvalidField("barcode", "Informe um código em reais com dígitos verificadores e valor compatíveis.")
    name = _identifier(payment.taxpayer_name, 30, "taxpayer_name")
    detail = _collection_detail(payment, sequence, barcode, name, cents)
    return [detail], "19", cents


def _gnre_state(value: str) -> str:
    if not isinstance(value, str) or len(value) != 2 or not value.isascii() or not value.isalpha():
        raise _InvalidField("state", "Informe a sigla da UF.")
    return value.upper()


def _gnre_revenue_code(value: str) -> str:
    if isinstance(value, str) and len(value) == 7 and value[5] == ".":
        value = value[:5] + value[6:]
    return _digits(value, 6, "revenue_code", exact=True)


def _gnre_invoice_number(value: str, *, required: bool) -> str:
    if value == "" and not required:
        return "0" * 9
    invoice = _digits(value, 9, "invoice_number")
    if not required and invoice != "0" * 9:
        raise _InvalidField("invoice_number", "A nota fiscal só é informada para GNRE-SP de receita 10009.9.")
    return invoice


def _gnre(payment: GnrePayment, sequence: int) -> tuple[list[str], str, int]:
    barcode = _collection_barcode48(payment.barcode)
    cents = _cents(payment.payment_amount, "payment_amount")
    if _confirmed_barcode(payment.barcode, payment.payment_amount, exceptional_mod11_digit=1) is None:
        raise _InvalidField("barcode", "Informe um código em reais com dígitos verificadores e valor compatíveis.")
    state = _gnre_state(payment.state)
    revenue = _gnre_revenue_code(payment.revenue_code)
    invoice = _gnre_invoice_number(payment.invoice_number, required=state == "SP" and revenue == "100099")
    name = _identifier(payment.taxpayer_name, 30, "taxpayer_name")
    detail = _collection_detail(payment, sequence, barcode, name, cents, invoice_number=invoice)
    return [detail], "91", cents


def _collection_detail(
    payment: ConcessionPayment | MunicipalTaxPayment | GnrePayment, sequence: int, barcode: str, name: str, cents: int,
    *, invoice_number: str = "0" * 9,
) -> str:
    due_date = _date_field(payment.due_date, "due_date")
    payment_date = _date_field(payment.payment_date, "payment_date")
    if isinstance(payment, (MunicipalTaxPayment, GnrePayment)):
        reference = _identifier(payment.payer_reference, 20, "payer_reference")
        reserved = " " * 25
    else:
        reference = _optional_identifier(payment.payer_reference, 20, "payer_reference")
        reserved = "0" * 25
    return _record(
        "34100013", f"{sequence:05d}", "O000", barcode, name,
        due_date, "REA", "0" * 15, f"{cents:015d}", payment_date,
        "0" * 15, " " * 3, invoice_number, " " * 3, reference, " " * 21, reserved,
    )


def _batch_header(company: str, service: str, form: str, version: str) -> str:
    return _record(
        "34100011C", service, form, version, " ", company, " " * 70, "00000", " " * 35, "0" * 8, " " * 20,
    )


def _finish_salary_file(header: str, batch: str, details: list[str], total: int) -> bytes:
    """Fecha o trailer especial de salários Itaú: quatro valores de 14 posições."""
    if total >= 10**14:
        raise _InvalidField("total", "Total da folha excede 14 posições em centavos.")
    return _assemble_batch(
        "341", header, batch, details, f"{total:014d}" + "0" * 42 + " " * 161, " " * 211,
    )


def _build(remittance: PaymentRemittance | None, *, file_layout: str = "081",
           allow_alphanumeric_tax_cnpj: bool = False) -> bytes:
    if file_layout not in ("080", "081"):
        raise _InvalidField("file_layout", "Informe 080 ou 081 para a versão do arquivo Itaú.")
    if not isinstance(remittance, PaymentRemittance):
        raise _InvalidField("remittance", "Informe a remessa de pagamentos.")
    if remittance.test_mode is not False:
        raise _InvalidField("test_mode", "O ambiente de teste Itaú é selecionado no canal de transmissão.")
    if type(remittance.sequence) is not int or not 1 <= remittance.sequence <= 999999:
        raise _InvalidField("sequence", "Informe uma sequência de 1 a 999999.")
    generated = remittance.generated_at
    if not isinstance(generated, datetime):
        raise _InvalidField("generated_at", "Informe a data e a hora de geração.")
    payments = remittance.payments
    if not isinstance(payments, tuple) or not 1 <= len(payments) <= 99999:
        raise _InvalidField("payments", "Informe um lote com 1 a 99999 pagamentos.")
    if any(isinstance(payment, (ItauInvoicePayment, ItauAccountSegmentBPayment, ItauBoletoSegmentBPayment)) for payment in payments):
        _preflight_invoice_detail_limit(payments)
    first = payments[0]
    company = _company_fields(remittance.company, allow_alphanumeric=_allows_alphanumeric_company(first))
    header = _record(
        "34100000", " " * 6, file_layout, company, "BANCO ITAU S.A.".ljust(30), " " * 10, "1",
        _date_field(generated, "generated_at"), generated.strftime("%H%M%S"), "0" * 14, " " * 69,
    )
    if isinstance(payments[0], ItauPayrollStatementInstruction):
        return _payroll_statement_maintenance(payments, company, header, remittance.company.tax_id)
    if isinstance(payments[0], ItauScheduleInstruction):
        details, service, form, version, totals = _schedule_details(payments)
        return _assemble_batch("341", header, _batch_header(company, service, form, version), details, totals, " " * 211)
    tax_form = _tax_form(payments[0])
    if tax_form is not None:
        details, totals = _tax_details(payments, allow_alphanumeric_cnpj=allow_alphanumeric_tax_cnpj)
        batch = _batch_header(company, "22", tax_form, "030")
        return _assemble_batch("341", header, batch, details, totals, " " * 211)
    details = []
    total = 0
    batch_form = None
    for index, payment in enumerate(payments, start=1):
        if not isinstance(payment, (
            AccountPayment, ItauInvoicePayment, ItauAccountSegmentBPayment, ItauBoletoSegmentBPayment, ItauInformativeWPayment, PixTransferPayment, BoletoPayment, ConcessionPayment, GnrePayment,
            ItauOrderPayment, ItauCheckPayment, ItauElectronicInvoicePayment, ItauPayrollPayment, ItauSalaryCardPayment, MunicipalTaxPayment,
        )):
            error = _InvalidField("payments", "Informe um lote com um único tipo de pagamento suportado pelo Itaú.")
            error.reference = _payment_reference(payment)
            raise error
        reference = _payment_reference(payment)
        try:
            if _payment_group(payment) != _payment_group(payments[0]):
                raise _InvalidField("payments", "Separe os tipos de pagamento em lotes distintos.")
            if _payment_group(payment) == "electronic_invoice":
                has_segment_b = isinstance(payment, ItauAccountSegmentBPayment)
                invoice_payment = payment.payment if has_segment_b else payment
                detail, cents = _electronic_invoice_segment(
                    invoice_payment, index, remittance.company.tax_id, has_segment_b=has_segment_b,
                )
                if has_segment_b:
                    if payment.notice != "0":
                        raise _InvalidField("notice", "A liquidação eletrônica aceita somente aviso 0.")
                    b = _address_segment_b(invoice_payment.beneficiary.tax_id, payment.address, payment.email, index)
                    records = (detail, b)
                else:
                    records = (detail,)
                form = "32"
            elif isinstance(payment, ItauSalaryCardPayment):
                detail, cents = _salary_card_segment(payment, index, remittance.company.tax_id)
                records = _salary_records(payment, detail, index)
                form = "60"
            elif isinstance(payment, ItauPayrollPayment):
                detail, cents = _payroll_segment(payment, index, remittance.company.tax_id)
                records = _salary_records(payment, detail, index)
                form = "01"
            elif _payment_group(payment) in ("order_payment", "check_payment"):
                branch_payment, invoices = _invoice_payment(payment)
                detail, cents = _branch_payment_segment(branch_payment, index)
                form = "10" if isinstance(branch_payment, ItauOrderPayment) else "02"
                if invoices and not isinstance(payment, ItauAccountSegmentBPayment):
                    raise _InvalidField("payment", "O demonstrativo de OP ou cheque exige segmento B com identificação do favorecido.")
                registration = _registration(branch_payment.beneficiary.tax_id)
                if registration.startswith("200000") and not isinstance(payment, ItauAccountSegmentBPayment):
                    raise _InvalidField("payment", "CNPJ iniciado por cinco zeros exige segmento B para identificar o favorecido.")
                if isinstance(payment, ItauAccountSegmentBPayment):
                    if payment.notice not in ("0", "3", "5", "9") or (form == "10" and payment.notice in ("5", "9")):
                        raise _InvalidField("notice", "Informe aviso compatível com a forma de pagamento.")
                    detail = detail[:229] + payment.notice + detail[230:]
                    b = _address_segment_b(branch_payment.beneficiary.tax_id, payment.address, payment.email, index)
                    records = (detail, b, *(_invoice_segment(invoice, index) for invoice in invoices))
                else:
                    records = (detail,)
            elif isinstance(payment, (AccountPayment, ItauInvoicePayment, ItauAccountSegmentBPayment)):
                account_payment, invoices = _invoice_payment(payment)
                a, b, form, cents = _segments(account_payment, index, remittance.company.tax_id,
                                              allow_alphanumeric=True)
                if invoices and form == "05":
                    raise _InvalidField("invoices", "O segmento C não é suportado para crédito em conta-poupança Itaú.")
                if isinstance(payment, ItauAccountSegmentBPayment):
                    if payment.notice not in ("0", "3", "5", "9"):
                        raise _InvalidField("notice", "Informe aviso 0, 3, 5 ou 9.")
                    if payment.notice in ("5", "9") and form not in ("01", "03", "41", "43"):
                        raise _InvalidField("notice", "A forma não aceita aviso após o pagamento.")
                    a = a[:229] + payment.notice + a[230:]
                    b = _address_segment_b(account_payment.beneficiary.tax_id, payment.address, payment.email, index,
                                           allow_alphanumeric=True)
                records = (a, b, *(_invoice_segment(invoice, index) for invoice in invoices))
            elif isinstance(payment, PixTransferPayment):
                a, b, form, cents = _segments(payment, index, remittance.company.tax_id)
                records = (a, b)
            elif isinstance(payment, ItauBoletoSegmentBPayment):
                records, form, cents = _boleto_b_records(payment, index)
            elif isinstance(payment, BoletoPayment):
                records, form, cents = _boleto(payment, index)
            elif isinstance(payment, ItauInformativeWPayment):
                base = payment.payment
                if isinstance(base, ConcessionPayment):
                    records, form, cents = _concession(base, index)
                elif isinstance(base, MunicipalTaxPayment):
                    records, form, cents = _municipal_tax(base, index)
                elif isinstance(base, GnrePayment):
                    records, form, cents = _gnre(base, index)
                else:
                    raise _InvalidField("payment", "O W Itaú exige arrecadação ou guia tributária compatível.")
                records.extend(_informative_w_records(payment.information, index))
            elif isinstance(payment, MunicipalTaxPayment):
                records, form, cents = _municipal_tax(payment, index)
            elif isinstance(payment, GnrePayment):
                records, form, cents = _gnre(payment, index)
            else:
                records, form, cents = _concession(payment, index)
            if batch_form is not None and form != batch_form:
                field = "barcode" if isinstance(payment, (BoletoPayment, ItauBoletoSegmentBPayment)) else "transfer_method"
                raise _InvalidField(field, "Separe as formas de lançamento em lotes distintos.")
        except _InvalidField as error:
            error.reference = reference
            raise
        if len(details) + len(records) > _MAX_DETAIL_RECORDS:
            error = _InvalidField("payments", f"O lote excede {_MAX_DETAIL_RECORDS} registros de detalhe.")
            error.reference = reference
            raise error
        details.extend(records)
        total += cents
        batch_form = form
    group = _payment_group(payments[0])
    version = "040" if group in ("account", "order_payment", "check_payment", "electronic_invoice", "pix", "salary_card", "payroll") else "030"
    service = "30" if group in ("salary_card", "payroll") else "22" if batch_form in ("19", "91") else "20"
    batch = _batch_header(company, service, batch_form, version)
    if group in ("salary_card", "payroll"):
        if any(payment.history_code is not None for payment in payments):
            batch = batch[:32] + "1707" + batch[36:]
        if group == "payroll":
            statements = tuple(payment.statement for payment in payments)
            if any(statement is not None for statement in statements):
                if any(statement is None for statement in statements):
                    raise _InvalidField("statement", "Separe a folha com holerite em lote próprio.")
                purposes = {statement.purpose for statement in statements}
                if len(purposes) != 1:
                    raise _InvalidField("purpose", "Informe a mesma finalidade de holerite para todo o lote.")
                batch = batch[:102] + purposes.pop() + batch[104:]
        return _finish_salary_file(header, batch, details, total)
    reserved = "0" * 15 + " " * 184 if batch_form in ("13", "19", "91") else "0" * 18 + " " * 181
    return _finish_transfer_file(
        "341", header, batch, details, total, batch_reserved=reserved, file_reserved=" " * 211,
    )


def _with_batch_address(content: bytes, address: PostalAddress | None) -> bytes:
    """Preenche o endereço da empresa no header de lote sem alterar os detalhes."""
    if address is None:
        return content
    fields = _batch_address_fields(address)
    rows = content.decode("ascii").splitlines()
    rows[1] = rows[1][:142] + fields + rows[1][222:]
    return ("\r\n".join(rows) + "\r\n").encode("ascii")


def _build_batches(remittances: tuple[PaymentRemittance, ...], *, file_layout: str = "081",
                   allow_alphanumeric_tax_cnpj: bool = False,
                   batch_addresses: tuple[PostalAddress | None, ...] | None = None,
                   file_company: Company | None = None) -> bytes:
    remittances = _require_batch_remittances(remittances, allow_different_companies=file_company is not None)
    if batch_addresses is None:
        batch_addresses = (None,) * len(remittances)
    if not isinstance(batch_addresses, tuple) or len(batch_addresses) != len(remittances):
        raise _InvalidField("batch_addresses", "Informe um endereço ou None para cada lote.")
    files = [_with_batch_address(
        _build(remittance, file_layout=file_layout, allow_alphanumeric_tax_cnpj=allow_alphanumeric_tax_cnpj), address,
    ).decode("ascii").splitlines() for remittance, address in zip(remittances, batch_addresses)]
    first_header = files[0][0]
    if file_company is None:
        compatible_headers = all(rows[0] == first_header for rows in files[1:])
        header = first_header
    else:
        compatible_headers = all(
            rows[0][:17] == first_header[:17] and rows[0][102:] == first_header[102:]
            for rows in files[1:]
        )
        company = _company_fields(
            file_company,
            allow_alphanumeric=all(_allows_alphanumeric_company(remittance.payments[0]) for remittance in remittances),
        )
        header = first_header[:17] + company + first_header[102:]
    if not compatible_headers:
        raise _InvalidField("remittances", "As remessas multilote devem usar o mesmo header de arquivo.")
    forms = [rows[1][11:13] for rows in files]
    pix_forms = {"45", "47"}
    if any(form in pix_forms for form in forms) and not all(form in pix_forms for form in forms):
        raise _InvalidField("remittances", "Separe os lotes Pix das demais formas de pagamento.")
    return _assemble_batches("341", header, [rows[1:-1] for rows in files], " " * 211)


class ItauPagForGenerator:
    """Gera um lote SISPAG de fornecedores ou tributos."""

    def generate(self, remittance: PaymentRemittance | None, *, file_layout: str = "081",
                 tax_profile: str | None = None, batch_address: PostalAddress | None = None) -> GenerationResult:
        tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
        if isinstance(tax, Diagnostic):
            return GenerationResult(errors=(tax,))
        try:
            content = _build(remittance, file_layout=file_layout, allow_alphanumeric_tax_cnpj=tax)
            return GenerationResult(content=_with_batch_address(content, batch_address))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_batches(self, remittances: tuple[PaymentRemittance, ...], *, file_layout: str = "081",
                         tax_profile: str | None = None,
                         batch_addresses: tuple[PostalAddress | None, ...] | None = None,
                         file_company: Company | None = None) -> GenerationResult:
        """Gera um arquivo SISPAG com lotes independentes de contexto comum."""
        tax = _resolve_acbr_federal_tax_compatibility(tax_profile)
        if isinstance(tax, Diagnostic):
            return GenerationResult(errors=(tax,))
        try:
            return GenerationResult(content=_build_batches(
                remittances, file_layout=file_layout, allow_alphanumeric_tax_cnpj=tax, batch_addresses=batch_addresses,
                file_company=file_company,
            ))
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
