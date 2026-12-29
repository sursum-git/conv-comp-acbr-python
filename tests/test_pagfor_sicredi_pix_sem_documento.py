"""Pix Sicredi atual com documento opcional para telefone, e-mail e aleatória."""

from dataclasses import replace
from datetime import datetime

import pagfor
import pytest

from test_pagfor_sicredi import pix_banking_transfer, pix_transfer, remittance  # noqa: F401
from test_pagfor_sicredi_account_return import batch, pix_a, pix_b, return_file, z


@pytest.mark.parametrize("key,code", [
    ("+5511991234567", "01"),
    ("contato@exemplo.com.br", "02"),
    ("6ABCBDE0-1234-5678-90AB-112233445566", "04"),
])
def test_remessa_e_cancelamento_sem_documento(remittance, key, code):
    generator = pagfor.SicrediPagForGenerator()
    item = pix_transfer(key, "")
    result = generator.generate(replace(remittance, payments=(item,)), account_layout="current_089_045")
    assert not result.errors
    lines = result.content.decode("ascii").splitlines()
    assert lines[3][13:32] == "B" + code + " " + "0" * 15
    cancelled = generator.generate_cancellation(result.content, payer_references=(item.reference,),
                                                 last_file_sequence=78, generated_at=datetime(2026, 12, 11, 9))
    assert not cancelled.errors
    assert cancelled.content.decode("ascii").splitlines()[3][13:] == lines[3][13:]
    assert generator.generate(replace(remittance, payments=(item,))).errors  # legado não foi ampliado


def test_documento_continua_obrigatorio_nos_tipos_cpf_e_dados_bancarios(remittance, pix_banking_transfer):
    generator = pagfor.SicrediPagForGenerator()
    cpf = pix_transfer("01234567890", "")
    banking = replace(pix_banking_transfer, beneficiary=replace(pix_banking_transfer.beneficiary, tax_id=""))
    for item in (cpf, banking):
        result = generator.generate(replace(remittance, payments=(item,)), account_layout="current_089_045")
        assert result.content is None and result.errors


def test_conta_informada_e_preservada_e_cancelavel_sem_documento(remittance):
    generator = pagfor.SicrediPagForGenerator()
    beneficiary = replace(remittance.payments[0].beneficiary, tax_id="")
    item = replace(pix_transfer(), beneficiary=beneficiary)
    result = generator.generate(replace(remittance, payments=(item,)), account_layout="current_089_045")
    assert not result.errors
    a = result.content.decode("ascii").splitlines()[2]
    assert a[20:43] == "7480432150000000001238X"
    cancelled = generator.generate_cancellation(result.content, payer_references=(item.reference,),
                                                 last_file_sequence=78, generated_at=datetime(2026, 12, 11, 9))
    assert not cancelled.errors
    assert cancelled.content.decode("ascii").splitlines()[2][20:43] == a[20:43]


def test_conta_incompleta_nao_e_descartada(remittance):
    beneficiary = replace(remittance.payments[0].beneficiary, tax_id="")
    beneficiary = replace(beneficiary, bank_account=replace(beneficiary.bank_account, account_number=""))
    item = replace(pix_transfer(), beneficiary=beneficiary)
    result = pagfor.SicrediPagForGenerator().generate(replace(remittance, payments=(item,)),
                                                       account_layout="current_089_045")
    assert result.content is None and result.errors[0].field == "account_number"


def test_tipo_de_conta_nao_representado_na_chave_e_rejeitado(remittance):
    beneficiary = remittance.payments[0].beneficiary
    beneficiary = replace(beneficiary, bank_account=replace(beneficiary.bank_account, account_type="01"))
    item = replace(pix_transfer(), beneficiary=beneficiary)
    result = pagfor.SicrediPagForGenerator().generate(replace(remittance, payments=(item,)),
                                                       account_layout="current_089_045")
    assert result.content is None and result.errors[0].field == "account_type"


@pytest.mark.parametrize("code", ["01", "02", "04"])
def test_retorno_sem_documento_expoe_chave_sem_baixa(code):
    complement = pix_b(code)
    complement = complement[:17] + b"0" * 15 + complement[32:]
    content = return_file(batch(pix_a(), complement, z(), form="45"))
    item, = pagfor.parse_sicredi_account_return(content, production=True).batches[0].payments
    assert item.pix is not None and item.pix.initiation == code
    assert item.beneficiary_document_type == "0" and item.beneficiary_document == "0" * 14
    assert item.is_settled is False
