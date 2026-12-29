import pytest

from pagfor import describe_occurrences


def test_base_occurrences_preserve_order_repeats_and_unknown_codes():
    descriptions = describe_occurrences(("00", "BD", "BD", "Q9"), profile="acbr_base")
    assert [item.code for item in descriptions] == ["00", "BD", "BD", "Q9"]
    assert descriptions[0].description == "Credito ou Debito Efetivado"
    assert descriptions[1].description == "Inclusao Efetuada com Sucesso"
    assert descriptions[3].description is None


def test_bank_specific_profiles_do_not_confuse_codes():
    assert describe_occurrences(("BD",), profile="itau_acbr")[0].description == "PAGAMENTO AGENDADO"
    assert describe_occurrences(("01",), profile="itau_acbr")[0].description is None
    sicoob = describe_occurrences(("BF", "PB", "00"), profile="sicoob_acbr")
    assert [item.description for item in sicoob] == [
        "Transação Rejeitada",
        "Transação Pendente de Assinatura",
        "Credito ou Debito Efetivado",
    ]
    caixa = describe_occurrences(("00", "BD"), profile="caixa_acbr")
    assert caixa[0].description is None
    assert caixa[1].description == "Inclusao Efetuada com Sucesso"


def test_input_requires_explicit_profile_and_valid_individual_codes():
    with pytest.raises(ValueError):
        describe_occurrences(("00",), profile="desconhecido")
    with pytest.raises(TypeError):
        describe_occurrences("00", profile="acbr_base")
    with pytest.raises(ValueError):
        describe_occurrences(("0 ",), profile="acbr_base")
