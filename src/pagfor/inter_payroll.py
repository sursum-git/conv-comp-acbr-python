"""Folha Inter C/30/01/046, conforme manual de folha v2.1."""

from dataclasses import replace

from ._cnab240 import _InvalidField, _check_digit, _date_field, _digits, _identifier
from .diagnostics import Diagnostic, GenerationResult
from .models import AccountPayment, BankAccount, Beneficiary, Company, InterPayrollPayment, PaymentRemittance


def generate_inter_payroll(generator, remittance: PaymentRemittance | None, *, company_address=None) -> GenerationResult:
    try:
        if not isinstance(remittance, PaymentRemittance) or not isinstance(remittance.payments, tuple) or not remittance.payments:
            raise _InvalidField("payments", "Informe uma tupla não vazia de pagamentos de folha.")
        if not isinstance(remittance.company, Company) or not isinstance(remittance.company.bank_account, BankAccount):
            raise _InvalidField("company", "Informe empresa com conta Inter.")
        agreement = remittance.company.agreement_code
        agreement_field = " " * 20 if agreement == "" else _identifier(agreement, 20, "agreement_code")
        if agreement and (not agreement[0].isalnum() or any(not (c.isalnum() or c == " ") for c in agreement)):
            raise _InvalidField("agreement_code", "Informe convênio alfanumérico alinhado à esquerda, sem caracteres especiais.")
        origin = remittance.company.bank_account
        origin_digit = _check_digit(origin.account_digit, "account_digit")
        payments, addresses, dates, digits = [], [], [], []
        for item in remittance.payments:
            if not isinstance(item, InterPayrollPayment) or not isinstance(item.payment, AccountPayment):
                raise _InvalidField("payments", "Informe exclusivamente InterPayrollPayment.")
            payment = item.payment
            try:
                if not isinstance(payment.beneficiary, Beneficiary) or not isinstance(payment.beneficiary.bank_account, BankAccount):
                    raise _InvalidField("beneficiary", "Informe empregado com conta Inter.")
                account = payment.beneficiary.bank_account
                if (account.bank_code != "077" or _digits(account.branch_number, 5, "branch_number") != "00001"
                        or account.branch_digit != "9"):
                    raise _InvalidField("bank_account", "Informe banco 077 e agência Inter 00001-9.")
                if account.account_type not in (None, "01") or payment.ispb is not None:
                    raise _InvalidField("account_type", "A folha usa conta corrente Inter sem ISPB informado.")
                if payment.transfer_code is not None:
                    raise _InvalidField("transfer_code", "A folha usa exclusivamente a finalidade 00004.")
                if not isinstance(payment.beneficiary.tax_id, str) or len(payment.beneficiary.tax_id) != 11:
                    raise _InvalidField("tax_id", "Informe CPF numérico do empregado.")
                _digits(payment.beneficiary.tax_id, 11, "tax_id", exact=True)
                digit = _check_digit(account.account_digit, "account_digit")
                credit = _date_field(item.credit_date, "credit_date")
                _date_field(payment.payment_date, "payment_date")
                if item.credit_date.weekday() >= 5 or payment.payment_date.weekday() >= 5:
                    raise _InvalidField("payment_date", "As datas da folha devem ser dias úteis; confira também os feriados.")
                # O escritor compartilhado exige DV numérico; preserve o alfanumérico da folha na montagem final.
                adjusted = replace(account, account_digit="0")
                payments.append(replace(payment, beneficiary=replace(payment.beneficiary, bank_account=adjusted)))
                addresses.append(item.address)
                dates.append(credit)
                digits.append(digit)
            except _InvalidField as error:
                error.reference = payment.reference
                raise
        adjusted_company = replace(remittance.company, agreement_code="", bank_account=replace(origin, account_digit="0"))
        result = generator.generate(replace(remittance, company=adjusted_company, payments=tuple(payments)), layout="current_107",
                                    beneficiary_addresses=tuple(addresses), company_address=company_address)
        if result.errors:
            return result
        rows = result.content.decode("ascii").splitlines()
        rows[0] = rows[0][:32] + agreement_field + rows[0][52:70] + origin_digit + rows[0][71:]
        rows[1] = rows[1][:9] + "30" + rows[1][11:]
        rows[1] = rows[1][:70] + origin_digit + rows[1][71:]
        for index, (credit, digit) in enumerate(zip(dates, digits)):
            row = 2 + index * 2
            a = rows[row]
            rows[row] = a[:41] + digit + a[42:154] + credit + " " * 57 + "00004" + " " * 6 + a[230:]
            rows[row + 1] = rows[row + 1][:232] + "00416968"
        return GenerationResult(content=("\r\n".join(rows) + "\r\n").encode("ascii"))
    except _InvalidField as error:
        return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
