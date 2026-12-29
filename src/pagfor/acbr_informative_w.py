"""Adaptador opt-in de informações W do escritor genérico ACBr CNAB 240."""

from dataclasses import dataclass
from itertools import groupby
from typing import Literal

from ._cnab240 import _InvalidField, _InvalidRecordWidth, _identifier, _record, _text
from .diagnostics import Diagnostic, GenerationResult
from .models import (
    BradescoSegment5Payment, ConcessionPayment, DarfContributorPayment, DarfPayment, DarfSimplesPayment, DarjPayment, DpvatPayment,
    GareSpPayment, GpsPayment, IpvaPayment, LicensingPayment, PaymentRemittance,
)


@dataclass(frozen=True, slots=True)
class AcbrInformativeW:
    """W estrutural do ACBr; aceite e homologação devem ser confirmados com o banco."""

    complement_number: int
    usage: Literal["1", "2"]
    information_1: str = ""
    information_2: str = ""
    identifier: str = ""
    information_3: str = ""


_TAXES = (GpsPayment, DarfContributorPayment, DarfPayment, DarfSimplesPayment, GareSpPayment, DarjPayment,
          IpvaPayment, DpvatPayment, LicensingPayment)
_PROFILES = {
    "033": "060", "041": "107", "077": "103", "085": "088", "104": "080",
    "133": "087", "136": "103", "237": "089", "269": "020", "422": "103", "748": "082", "756": "087",
}


def _field(value: str, width: int, field: str) -> str:
    return " " * width if value == "" else _text(value, width, field)


def _record_w(bank: str, lot: str, sequence: int, info: AcbrInformativeW) -> str:
    if not isinstance(info, AcbrInformativeW):
        raise _InvalidField("information", "Informe AcbrInformativeW em cada complemento.")
    if type(info.complement_number) is not int or not 0 <= info.complement_number <= 9:
        raise _InvalidField("complement_number", "Informe um número de complemento entre 0 e 9.")
    if info.usage not in ("1", "2"):
        raise _InvalidField("usage", "Informe 1 ou 2 para o uso da informação.")
    return _record(
        bank, lot, "3", f"{sequence:05d}", "W", str(info.complement_number), info.usage,
        _field(info.information_1, 80, "information_1"), _field(info.information_2, 80, "information_2"),
        _field(info.identifier, 2, "identifier"),
        " " * 50 if info.information_3 == "" else _identifier(info.information_3, 50, "information_3"),
        " " * 12,
    )


def _add_information(result: GenerationResult, remittances: tuple[PaymentRemittance, ...],
                     information: tuple[tuple[tuple[AcbrInformativeW, ...] | None, ...] | None, ...],
                     expected_bank: str) -> GenerationResult:
    if result.errors:
        return result
    if not isinstance(result.content, bytes) or not result.content.endswith(b"\r\n"):
        raise _InvalidField("content", "O adaptador exige um arquivo CNAB com linhas CRLF.")
    try:
        rows = result.content.decode("ascii").split("\r\n")[:-1]
    except UnicodeDecodeError as error:
        raise _InvalidField("content", "O arquivo CNAB deve conter apenas caracteres ASCII.") from error
    if len(rows) < 5 or any(len(row) != 240 or "\r" in row or "\n" in row for row in rows):
        raise _InvalidField("content", "O arquivo CNAB deve conter registros de 240 posições.")
    bank, header, trailer = rows[0][:3], rows[0], rows[-1]
    if (bank != expected_bank or _PROFILES.get(bank) != header[163:166] or header[3:8] != "00000"
            or trailer[:8] != bank + "99999" or any(row[:3] != bank for row in rows)):
        raise _InvalidField("content", "O arquivo não corresponde a um perfil ACBr W suportado.")
    if len(information) != len(remittances):
        raise _InvalidField("information", "Informe uma entrada W por lote.")
    lots = [list(group) for _, group in groupby(rows[1:-1], key=lambda row: row[3:7])]
    if (len(lots) != len(remittances) or trailer[17:29] != f"{len(lots):06d}{len(rows):06d}"):
        raise _InvalidField("content", "Quantidades de lotes ou registros incompatíveis.")
    out = [header]
    for number, (lot, remittance, infos) in enumerate(zip(lots, remittances, information), 1):
        number_text = f"{number:04d}"
        if (len(lot) < 2 or any(row[3:7] != number_text for row in lot)
                or lot[0][7] != "1" or lot[-1][7] != "5"
                or any(row[7] != "3" for row in lot[1:-1])
                or lot[-1][17:23] != f"{len(lot):06d}"):
            raise _InvalidField("content", "Estrutura ou contagem do lote incompatível.")
        if infos is None:
            out.extend(lot)
            continue
        if bank == "136" and lot[0][13:16] != "042":
            raise _InvalidField("content", "W Unicred exige o lote 042 de compatibilidade ACBr.")
        if not isinstance(remittance.payments, tuple) or not isinstance(infos, tuple) or len(infos) != len(remittance.payments):
            raise _InvalidField("information", "Informe uma tupla W ou None para cada pagamento do lote.")
        if any(entry is not None and (not isinstance(entry, tuple) or not entry) for entry in infos):
            raise _InvalidField("information", "Cada pagamento deve receber tupla não vazia de W ou None.")
        details = lot[1:-1]
        amended = []
        old_index = 0
        for payment, entries in zip(remittance.payments, infos):
            has_five = bank == "237" and isinstance(payment, BradescoSegment5Payment)
            base = payment.payment if has_five else payment
            expected = "O" if isinstance(base, ConcessionPayment) else "N" if isinstance(base, _TAXES) else None
            if old_index >= len(details):
                raise _InvalidField("information", "A associação exige O ou N para cada pagamento.")
            row = details[old_index]
            old_index += 1
            if row[8:13] != f"{old_index:05d}" or row[13] != expected or row[14:17] != "000":
                raise _InvalidField("information", "W exige pagamentos O/N de inclusão compatíveis.")
            if len(amended) >= 99999:
                raise _InvalidField("information", "O lote excede 99.999 registros de detalhe.")
            amended.append(row[:8] + f"{len(amended) + 1:05d}" + row[13:])
            for info in entries or ():
                if len(amended) >= 99999:
                    raise _InvalidField("information", "O lote excede 99.999 registros de detalhe.")
                amended.append(_record_w(bank, number_text, len(amended) + 1, info))
            if has_five:
                if old_index >= len(details):
                    raise _InvalidField("information", "Segmento 5 ausente no pagamento Bradesco.")
                five = details[old_index]
                old_index += 1
                if five[8:13] != f"{old_index:05d}" or five[13] != "5":
                    raise _InvalidField("information", "Segmento 5 incompatível no pagamento Bradesco.")
                if len(amended) >= 99999:
                    raise _InvalidField("information", "O lote excede 99.999 registros de detalhe.")
                amended.append(five[:8] + f"{len(amended) + 1:05d}" + five[13:])
        if old_index != len(details):
            raise _InvalidField("information", "A associação exige O/N sem outros complementos.")
        out.extend((lot[0], *amended, lot[-1][:17] + f"{len(amended) + 2:06d}" + lot[-1][23:]))
    if len(out) + 1 > 999999:
        raise _InvalidField("information", "O arquivo excede 999.999 registros físicos.")
    out.append(trailer[:17] + f"{len(lots):06d}{len(out) + 1:06d}" + trailer[29:])
    return GenerationResult(content=("\r\n".join(out) + "\r\n").encode("ascii"), warnings=result.warnings)


class AcbrInformativeWGenerator:
    """Compatibilidade estrutural opt-in ACBr, sem garantir aceite ou retorno do banco.

    Inter O e Sicredi O/N não possuem leitura de W nos leitores atuais. Os demais
    retornos devem ser conferidos de acordo com o leitor e perfil utilizados.
    """

    def __init__(self, generator):
        from .banrisul import BanrisulPagForGenerator
        from .bradesco import BradescoPagForGenerator
        from .caixa import CaixaPagForGenerator
        from .cecred import CecredPagForGenerator
        from .cresol import CresolPagForGenerator
        from .hsbc import HsbcPagForGenerator
        from .inter import InterPagForGenerator
        from .safra import SafraPagForGenerator
        from .santander import SantanderPagForGenerator
        from .sicoob import SicoobPagForGenerator
        from .sicredi import SicrediPagForGenerator
        from .unicred_cooperativa import UnicredCooperativaPagForGenerator

        banks = {
            BanrisulPagForGenerator: "041", BradescoPagForGenerator: "237", CaixaPagForGenerator: "104", CecredPagForGenerator: "085",
            CresolPagForGenerator: "133", HsbcPagForGenerator: "269", InterPagForGenerator: "077",
            SafraPagForGenerator: "422", SantanderPagForGenerator: "033", SicoobPagForGenerator: "756",
            SicrediPagForGenerator: "748", UnicredCooperativaPagForGenerator: "136",
        }
        if type(generator) not in banks:
            raise TypeError("Informe um gerador bancário compatível com W ACBr.")
        self.generator = generator
        self.bank = banks[type(generator)]

    def generate(self, remittance: PaymentRemittance, *,
                 information: tuple[tuple[AcbrInformativeW, ...] | None, ...], **options) -> GenerationResult:
        """Adiciona informações por pagamento ao lote gerado pelo adaptador existente."""
        try:
            result = self.generator.generate(remittance, **options)
            return _add_information(result, (remittance,), (information,), self.bank)
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))

    def generate_batches(self, remittances: tuple[PaymentRemittance, ...], *,
                         information: tuple[tuple[tuple[AcbrInformativeW, ...] | None, ...] | None, ...],
                         **options) -> GenerationResult:
        """Adiciona informações alinhadas por lote e pagamento, após validação de todos os lotes."""
        try:
            if not isinstance(remittances, tuple) or not isinstance(information, tuple):
                raise _InvalidField("information", "Informe tuplas de remessas e informações por lote.")
            if not callable(getattr(self.generator, "generate_batches", None)):
                raise _InvalidField("remittances", "O gerador bancário não suporta múltiplos lotes.")
            result = self.generator.generate_batches(remittances, **options)
            return _add_information(result, remittances, information, self.bank)
        except _InvalidField as error:
            return GenerationResult(errors=(Diagnostic("invalid_field", str(error), error.field, error.reference),))
        except _InvalidRecordWidth as error:
            return GenerationResult(errors=(Diagnostic("invalid_record_width", str(error)),))
