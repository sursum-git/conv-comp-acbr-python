"""Nome de remessa de folha conforme o manual CNAB 240 Sicredi."""

from datetime import date, datetime


def sicredi_payroll_filename(agreement_code: str, generated_on: date, daily_sequence: int) -> str:
    """Retorna CCCDDMSS.REM; a sequência diária é independente do NSA do arquivo.

    O código deve ser informado exatamente como fornecido pela cooperativa. A
    primeira remessa diária usa sequência 0; os próximos arquivos usam 1, 2,
    e assim sucessivamente. O controle da sequência cabe à aplicação.
    """
    if (not isinstance(agreement_code, str) or not agreement_code.isascii()
            or not agreement_code.isalnum() or not 3 <= len(agreement_code) <= 7):
        raise ValueError("Informe o código alfanumérico ASCII do convênio Sicredi com 3 a 7 caracteres.")
    if not isinstance(generated_on, date) or isinstance(generated_on, datetime):
        raise TypeError("Informe a data de geração como datetime.date.")
    if isinstance(daily_sequence, bool) or not isinstance(daily_sequence, int) or not 0 <= daily_sequence <= 99:
        raise ValueError("Informe a sequência diária de 0 a 99.")
    month = "123456789OND"[generated_on.month - 1]
    return f"{agreement_code}{generated_on.day:02d}{month}{daily_sequence:02d}.REM"
