from datetime import date, datetime
from dataclasses import replace
from decimal import Decimal

import pytest

from edi_proceda import (
    Conemb31,
    Conemb31Carrier,
    Conemb31Complement,
    Conemb31Document,
    Conemb31Generator,
    Conemb31Header,
    Conemb31Invoice,
    Conemb31Knowledge,
    Conemb31Values,
    EdiParseError,
    parse_conemb31,
)


def _sample_document():
    return Conemb31(
        header=Conemb31Header(
            sender="EMBARCADORA ÁGIL LTDA",
            recipient="DESTINATÁRIO TESTE LTDA",
            generated_at=datetime(2026, 12, 24, 9, 5),
            sequence=7,
        ),
        documents=(
            Conemb31Document(
                document_id="DOC-001",
                carrier=Conemb31Carrier(
                    tax_id="12.345.678/0001-90",
                    legal_name="TRANSPORTES ÁGIL LTDA",
                ),
                knowledges=(
                    Conemb31Knowledge(
                        branch="FILIAL SP",
                        series="1",
                        number="12345",
                        issued_on=date(2026, 12, 23),
                        freight_condition="C",
                        values=Conemb31Values(
                            transported_weight=Decimal("123.45"),
                            total_freight=Decimal("987.65"),
                            icms_base=Decimal("900.00"),
                            icms_rate=Decimal("18.00"),
                            icms_amount=Decimal("162.00"),
                            freight_weight_volume=Decimal("100.00"),
                            freight_value=Decimal("800.00"),
                            sec_cat_value=Decimal("5.00"),
                            itr_value=Decimal("1.00"),
                            dispatch_value=Decimal("2.00"),
                            toll_value=Decimal("3.00"),
                            ademe_gris_value=Decimal("4.00"),
                        ),
                        tax_substitution="2",
                        issuer_tax_id="11.222.333/0001-44",
                        shipper_tax_id="55.666.777/0001-88",
                        invoices=(Conemb31Invoice(series="1", number="123"),),
                        action="I",
                        knowledge_type="N",
                        cfop="5353",
                    ),
                ),
                total_amount=Decimal("987.65"),
            ),
        ),
    )


def _acbr_extended_document():
    original = _sample_document()
    knowledge = replace(
        original.documents[0].knowledges[0],
        complement=Conemb31Complement(
            transport_mode="BR01",
            access_key="35261212345678000190570010000001234567890123",
            document_type="57",
        ),
    )
    return replace(
        original,
        profile="acbr_ve31_329",
        documents=(replace(original.documents[0], knowledges=(knowledge,)),),
    )


def test_generates_strict_conemb31_records_with_fixed_positions():
    document = _sample_document()

    result = Conemb31Generator().generate(document)

    assert result.errors == ()
    assert result.content is not None
    rows = result.content.split(b"\r\n")
    assert rows[-1] == b""
    assert [row[:3] for row in rows[:-1]] == [b"000", b"320", b"321", b"322", b"323"]
    assert all(len(row) == 680 for row in rows[:-1])

    header, identifier, carrier, knowledge, trailer = rows[:-1]
    assert header[3:38].decode("iso-8859-1").rstrip() == "EMBARCADORA ÁGIL LTDA"
    assert header[73:79] == b"241226"
    assert header[79:83] == b"0905"
    assert header[83:95] == b"CON312412007"
    assert identifier[3:17].decode("iso-8859-1") == "DOC-001       "
    assert carrier[3:17] == b"12345678000190"
    assert knowledge[3:13] == b"FILIAL SP "
    assert knowledge[30:38] == b"23122026"
    assert knowledge[39:46] == b"0012345"
    assert knowledge[46:61] == b"000000000098765"
    assert knowledge[204:218] == b"11222333000144"
    assert knowledge[218:232] == b"55666777000188"
    assert knowledge[232:243] == b"1  00000123"
    assert knowledge[672:680] == b"INU5353 "
    assert trailer[3:7] == b"0001"
    assert trailer[7:22] == b"000000000098765"


def test_generates_strict_329_with_base_proceda_fields_only():
    original = _sample_document()
    knowledge = replace(
        original.documents[0].knowledges[0],
        complement=Conemb31Complement(
            transport_mode="BR01",
            extra_expenses=Decimal("12.50"),
            iss_amount=Decimal("1.25"),
            contractor_branch="FILIAL RIO",
            contractor_series="9",
            contractor_number="999",
            collection_request="COL-1",
            trip_document="ROM-22",
            authorization_document="AUT-33",
        ),
    )
    document = replace(
        original,
        documents=(replace(original.documents[0], knowledges=(knowledge,)),),
    )

    result = Conemb31Generator().generate(document)

    assert result.errors == ()
    assert result.content is not None
    rows = result.content.split(b"\r\n")[:-1]
    assert [row[:3] for row in rows] == [b"000", b"320", b"321", b"322", b"329", b"323"]
    complement = rows[4]
    assert len(complement) == 680
    assert complement[3:8] == b"BR01 "
    assert complement[8:23] == b"000000000001250"
    assert complement[23:38] == b"000000000000125"
    assert complement[38:48] == b"FILIAL RIO"
    assert complement[53:65] == b"999         "
    assert complement[120:] == b" " * 560


def test_parses_and_regenerates_strict_329_without_changing_bytes():
    original = _sample_document()
    knowledge = replace(
        original.documents[0].knowledges[0],
        complement=Conemb31Complement(
            transport_mode="BR01",
            extra_expenses=Decimal("12.50"),
            iss_amount=Decimal("1.25"),
            contractor_branch="FILIAL RIO",
            contractor_series="9",
            contractor_number="999",
            collection_request="COL-1",
            trip_document="ROM-22",
            authorization_document="AUT-33",
        ),
    )
    document = replace(
        original,
        documents=(replace(original.documents[0], knowledges=(knowledge,)),),
    )

    generated = Conemb31Generator().generate(document)

    assert generated.content is not None
    parsed = parse_conemb31(generated.content)
    complement = parsed.documents[0].knowledges[0].complement
    assert complement is not None
    assert complement.trip_document == "ROM-22"
    assert Conemb31Generator().generate(parsed).content == generated.content


def test_parses_and_regenerates_strict_conemb31_without_changing_bytes():
    generated = Conemb31Generator().generate(_sample_document())

    assert generated.content is not None
    parsed = parse_conemb31(generated.content)
    regenerated = Conemb31Generator().generate(parsed)

    assert parsed.header.interchange_id == "CON312412007"
    assert parsed.documents[0].carrier.legal_name == "TRANSPORTES ÁGIL LTDA"
    assert parsed.documents[0].knowledges[0].invoices == (Conemb31Invoice(series="1", number="123"),)
    assert regenerated.content == generated.content


def test_parser_preserves_nonbreaking_space_in_iso_8859_1_text():
    document = replace(
        _sample_document(),
        header=replace(_sample_document().header, sender="EMBARCADORA\u00a0"),
    )

    generated = Conemb31Generator().generate(document)

    assert generated.content is not None
    parsed = parse_conemb31(generated.content)
    assert parsed.header.sender == "EMBARCADORA\u00a0"
    assert Conemb31Generator().generate(parsed).content == generated.content


def test_generates_acbr_extended_329_only_when_profile_is_explicit():
    document = _acbr_extended_document()

    result = Conemb31Generator().generate(document)

    assert result.errors == ()
    assert result.content is not None
    complement = result.content.split(b"\r\n")[4]
    assert complement[120:164] == b"35261212345678000190570010000001234567890123"
    assert complement[164:167] == b"57 "
    assert complement[167:] == b" " * 513


def test_parses_acbr_extended_329_when_its_profile_is_explicit():
    generated = Conemb31Generator().generate(_acbr_extended_document())

    assert generated.content is not None
    parsed = parse_conemb31(generated.content, profile="acbr_ve31_329")

    complement = parsed.documents[0].knowledges[0].complement
    assert complement is not None
    assert complement.access_key == "35261212345678000190570010000001234567890123"
    assert complement.document_type == "57"
    assert Conemb31Generator().generate(parsed).content == generated.content


def test_generation_is_atomic_when_a_knowledge_exceeds_40_invoices():
    original = _sample_document()
    knowledge = replace(
        original.documents[0].knowledges[0],
        invoices=tuple(Conemb31Invoice(series="1", number=str(number)) for number in range(41)),
    )
    document = replace(
        original,
        documents=(replace(original.documents[0], knowledges=(knowledge,)),),
    )

    result = Conemb31Generator().generate(document)

    assert result.content is None
    assert result.sha256 is None
    assert [error.code for error in result.errors] == ["TOO_MANY_INVOICES"]


def test_strict_profile_does_not_silently_drop_acbr_329_extension():
    original = _sample_document()
    knowledge = replace(
        original.documents[0].knowledges[0],
        complement=Conemb31Complement(
            transport_mode="BR01",
            access_key="35261212345678000190570010000001234567890123",
        ),
    )
    document = replace(
        original,
        documents=(replace(original.documents[0], knowledges=(knowledge,)),),
    )

    result = Conemb31Generator().generate(document)

    assert result.content is None
    assert [error.code for error in result.errors] == ["UNSUPPORTED_329_EXTENSION"]


def test_generation_rejects_letters_hidden_inside_numeric_tax_id():
    original = _sample_document()
    carrier = replace(original.documents[0].carrier, tax_id="12A345678000190")
    document = replace(original, documents=(replace(original.documents[0], carrier=carrier),))

    result = Conemb31Generator().generate(document)

    assert result.content is None
    assert [error.code for error in result.errors] == ["INVALID_NUMERIC"]


def test_generation_rejects_invoice_without_series_to_keep_output_parseable():
    original = _sample_document()
    knowledge = replace(
        original.documents[0].knowledges[0],
        invoices=(Conemb31Invoice(series="", number="123"),),
    )
    document = replace(original, documents=(replace(original.documents[0], knowledges=(knowledge,)),))

    result = Conemb31Generator().generate(document)

    assert result.content is None
    assert [error.code for error in result.errors] == ["INVALID_INVOICE"]


def test_generation_rejects_transport_code_outside_acbr_enum():
    original = _sample_document()
    knowledge = replace(
        original.documents[0].knowledges[0],
        complement=Conemb31Complement(transport_mode="ZZZZZ"),
    )
    document = replace(original, documents=(replace(original.documents[0], knowledges=(knowledge,)),))

    result = Conemb31Generator().generate(document)

    assert result.content is None
    assert [error.code for error in result.errors] == ["INVALID_CODE"]


def test_generation_rejects_document_type_outside_acbr_enum():
    original = _acbr_extended_document()
    complement = replace(original.documents[0].knowledges[0].complement, document_type="XX")
    knowledge = replace(original.documents[0].knowledges[0], complement=complement)
    document = replace(
        original,
        documents=(replace(original.documents[0], knowledges=(knowledge,)),),
    )

    result = Conemb31Generator().generate(document)

    assert result.content is None
    assert [error.code for error in result.errors] == ["INVALID_CODE"]


def test_parser_rejects_transport_code_outside_acbr_enum():
    original = _sample_document()
    knowledge = replace(
        original.documents[0].knowledges[0],
        complement=Conemb31Complement(transport_mode="BR01"),
    )
    generated = Conemb31Generator().generate(
        replace(original, documents=(replace(original.documents[0], knowledges=(knowledge,)),))
    )

    assert generated.content is not None
    rows = generated.content.split(b"\r\n")
    rows[4] = rows[4][:3] + b"ZZZZZ" + rows[4][8:]
    with pytest.raises(EdiParseError) as failure:
        parse_conemb31(b"\r\n".join(rows))

    assert failure.value.line == 5
    assert failure.value.diagnostic.code == "INVALID_CODE"
    assert failure.value.diagnostic.field == "transport_mode"


def test_acbr_parser_rejects_document_type_outside_enum():
    generated = Conemb31Generator().generate(_acbr_extended_document())

    assert generated.content is not None
    rows = generated.content.split(b"\r\n")
    rows[4] = rows[4][:164] + b"XX " + rows[4][167:]
    with pytest.raises(EdiParseError) as failure:
        parse_conemb31(b"\r\n".join(rows), profile="acbr_ve31_329")

    assert failure.value.line == 5
    assert failure.value.diagnostic.code == "INVALID_CODE"
    assert failure.value.diagnostic.field == "document_type"


def test_generation_rejects_interchange_id_with_only_padding():
    original = _sample_document()
    document = replace(original, header=replace(original.header, interchange_id="   "))

    result = Conemb31Generator().generate(document)

    assert result.content is None
    assert [error.code for error in result.errors] == ["MISSING_FIELD"]


def test_generation_rejects_document_id_with_only_padding():
    original = _sample_document()
    document = replace(
        original,
        documents=(replace(original.documents[0], document_id="   "),),
    )

    result = Conemb31Generator().generate(document)

    assert result.content is None
    assert [error.code for error in result.errors] == ["MISSING_FIELD"]


def test_generation_rejects_iso_8859_1_control_character_in_text():
    original = _sample_document()
    document = replace(original, header=replace(original.header, sender="EMBARCADORA\x85"))

    result = Conemb31Generator().generate(document)

    assert result.content is None
    assert [error.code for error in result.errors] == ["INVALID_TEXT"]


def test_strict_profile_rejects_tax_substitution_exempt_code_from_acbr_extension():
    original = _sample_document()
    knowledge = replace(original.documents[0].knowledges[0], tax_substitution="3")
    document = replace(original, documents=(replace(original.documents[0], knowledges=(knowledge,)),))

    result = Conemb31Generator().generate(document)

    assert result.content is None
    assert [error.code for error in result.errors] == ["INVALID_CODE"]


def test_acbr_profile_preserves_tax_substitution_exempt_code():
    original = _sample_document()
    knowledge = replace(original.documents[0].knowledges[0], tax_substitution="3")
    document = replace(
        original,
        profile="acbr_ve31_329",
        documents=(replace(original.documents[0], knowledges=(knowledge,)),),
    )

    generated = Conemb31Generator().generate(document)

    assert generated.errors == ()
    assert generated.content is not None
    assert generated.content.split(b"\r\n")[3][200:201] == b"3"
    assert parse_conemb31(generated.content, profile="acbr_ve31_329").documents[0].knowledges[0].tax_substitution == "3"


def test_strict_parser_rejects_tax_substitution_exempt_code_from_acbr_extension():
    original = _sample_document()
    knowledge = replace(original.documents[0].knowledges[0], tax_substitution="3")
    document = replace(
        original,
        profile="acbr_ve31_329",
        documents=(replace(original.documents[0], knowledges=(knowledge,)),),
    )
    generated = Conemb31Generator().generate(document)

    assert generated.content is not None
    with pytest.raises(EdiParseError) as failure:
        parse_conemb31(generated.content)

    assert failure.value.line == 4
    assert failure.value.diagnostic.code == "INVALID_CODE"


def test_parser_rejects_knowledge_without_invoice():
    generated = Conemb31Generator().generate(_sample_document())

    assert generated.content is not None
    rows = generated.content.split(b"\r\n")
    rows[3] = rows[3][:232] + (b" " * 440) + rows[3][672:]
    with pytest.raises(EdiParseError) as failure:
        parse_conemb31(b"\r\n".join(rows))

    assert failure.value.line == 4
    assert failure.value.diagnostic.code == "MISSING_FIELD"
    assert failure.value.diagnostic.field == "invoices"


def test_parser_rejects_knowledge_without_cfop():
    generated = Conemb31Generator().generate(_sample_document())

    assert generated.content is not None
    rows = generated.content.split(b"\r\n")
    rows[3] = rows[3][:675] + (b" " * 5)
    with pytest.raises(EdiParseError) as failure:
        parse_conemb31(b"\r\n".join(rows))

    assert failure.value.line == 4
    assert failure.value.diagnostic.code == "MISSING_FIELD"
    assert failure.value.diagnostic.field == "cfop"


def test_generation_rejects_knowledge_without_invoice():
    original = _sample_document()
    knowledge = replace(original.documents[0].knowledges[0], invoices=())
    document = replace(original, documents=(replace(original.documents[0], knowledges=(knowledge,)),))

    result = Conemb31Generator().generate(document)

    assert result.content is None
    assert [error.code for error in result.errors] == ["MISSING_FIELD"]


def test_generation_rejects_knowledge_without_cfop():
    original = _sample_document()
    knowledge = replace(original.documents[0].knowledges[0], cfop="")
    document = replace(original, documents=(replace(original.documents[0], knowledges=(knowledge,)),))

    result = Conemb31Generator().generate(document)

    assert result.content is None
    assert [error.code for error in result.errors] == ["MISSING_FIELD"]


def test_generation_allows_blank_conditional_transport_mode_in_329():
    original = _sample_document()
    knowledge = replace(
        original.documents[0].knowledges[0],
        complement=Conemb31Complement(transport_mode=""),
    )
    document = replace(original, documents=(replace(original.documents[0], knowledges=(knowledge,)),))

    result = Conemb31Generator().generate(document)

    assert result.errors == ()
    assert result.content is not None
    assert result.content.split(b"\r\n")[4][3:8] == b" " * 5


def test_complement_defaults_conditional_transport_mode_to_blank():
    original = _sample_document()
    knowledge = replace(original.documents[0].knowledges[0], complement=Conemb31Complement())
    document = replace(original, documents=(replace(original.documents[0], knowledges=(knowledge,)),))

    result = Conemb31Generator().generate(document)

    assert result.errors == ()
    assert result.content is not None
    assert result.content.split(b"\r\n")[4][3:8] == b" " * 5


def test_automatic_document_ids_are_distinct_for_multiple_documents():
    original = _sample_document()
    first = replace(original.documents[0], document_id=None)
    second = replace(original.documents[0], document_id=None)
    document = replace(original, documents=(first, second))

    result = Conemb31Generator().generate(document)

    assert result.errors == ()
    assert result.content is not None
    identifiers = [row[3:17] for row in result.content.split(b"\r\n")[:-1] if row[:3] == b"320"]
    assert identifiers == [b"CON312412007  ", b"CON312412008  "]


def test_generation_reports_invalid_top_level_input_without_partial_file():
    result = Conemb31Generator().generate(None)  # type: ignore[arg-type]

    assert result.content is None
    assert result.sha256 is None
    assert [error.code for error in result.errors] == ["INVALID_INPUT"]


def test_generation_reports_invalid_nested_model_without_partial_file():
    original = _sample_document()
    knowledge = replace(original.documents[0].knowledges[0], values=None)
    document = replace(original, documents=(replace(original.documents[0], knowledges=(knowledge,)),))

    result = Conemb31Generator().generate(document)

    assert result.content is None
    assert result.sha256 is None
    assert [error.code for error in result.errors] == ["INVALID_INPUT"]


def test_parser_rejects_trailer_count_that_disagrees_with_knowledge_records():
    generated = Conemb31Generator().generate(_sample_document())

    assert generated.content is not None
    rows = generated.content.split(b"\r\n")
    rows[-2] = b"3230002" + rows[-2][7:]
    malformed = b"\r\n".join(rows)

    with pytest.raises(EdiParseError) as failure:
        parse_conemb31(malformed)

    assert failure.value.line == 5
    assert failure.value.diagnostic.code == "INVALID_TOTAL_COUNT"
    assert failure.value.diagnostic.record == "323"


def test_strict_parser_rejects_acbr_extended_329_without_explicit_profile():
    generated = Conemb31Generator().generate(_acbr_extended_document())

    assert generated.content is not None
    with pytest.raises(EdiParseError) as failure:
        parse_conemb31(generated.content)

    assert failure.value.line == 5
    assert failure.value.diagnostic.code == "UNSUPPORTED_EXTENSION"


def test_parser_rejects_out_of_order_record_with_line_and_record_diagnostic():
    generated = Conemb31Generator().generate(_sample_document())

    assert generated.content is not None
    rows = generated.content.split(b"\r\n")
    rows[1] = b"321" + rows[1][3:]
    malformed = b"\r\n".join(rows)

    with pytest.raises(EdiParseError) as failure:
        parse_conemb31(malformed)

    assert failure.value.line == 2
    assert failure.value.diagnostic.code == "INVALID_RECORD_ORDER"
    assert failure.value.diagnostic.record == "321"


def test_parser_rejects_file_with_header_but_without_conemb_document():
    generated = Conemb31Generator().generate(_sample_document())

    assert generated.content is not None
    header_only = generated.content.split(b"\r\n")[0] + b"\r\n"
    with pytest.raises(EdiParseError) as failure:
        parse_conemb31(header_only)

    assert failure.value.line == 2
    assert failure.value.diagnostic.code == "MISSING_RECORD"
    assert failure.value.diagnostic.record == "320"


def test_parser_rejects_non_contiguous_invoice_slots_to_preserve_round_trip_safety():
    generated = Conemb31Generator().generate(_sample_document())

    assert generated.content is not None
    rows = generated.content.split(b"\r\n")
    knowledge = rows[3]
    rows[3] = knowledge[:232] + (b" " * 11) + knowledge[232:243] + knowledge[254:]
    malformed = b"\r\n".join(rows)

    with pytest.raises(EdiParseError) as failure:
        parse_conemb31(malformed)

    assert failure.value.line == 4
    assert failure.value.diagnostic.code == "NONCONTIGUOUS_INVOICES"
    assert failure.value.diagnostic.record == "322"


def test_parses_multiple_documents_and_preserves_their_order():
    original = _sample_document()
    second = replace(original.documents[0], document_id="DOC-002")
    document = replace(original, documents=(original.documents[0], second))

    generated = Conemb31Generator().generate(document)

    assert generated.content is not None
    assert [row[:3] for row in generated.content.split(b"\r\n")[:-1]] == [
        b"000", b"320", b"321", b"322", b"323", b"320", b"321", b"322", b"323"
    ]
    parsed = parse_conemb31(generated.content)
    assert [item.document_id for item in parsed.documents] == ["DOC-001", "DOC-002"]
    assert Conemb31Generator().generate(parsed).content == generated.content
