# Exclusão estrutural de tributo veicular Caixa

`CaixaPagForGenerator.generate_acbr_vehicle_tax_cancellation` solicita exclusão de IPVA, DPVAT ou licenciamento gerado pelo perfil `tax_profile="acbr_compatibility"`. Informe uma remessa homogênea com os dados originais, o convênio original e o último NSA enviado. A nova remessa deve usar o NSA seguinte.

```python
resultado = gerador.generate_acbr_vehicle_tax_cancellation(
    remessa,
    original_agreement_code="001234010098",
    last_file_sequence=6,
)
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo = resultado.content
```

O lote `104/080/C/22/<25|27|26>/041` preserva os dados da guia e grava `900` em N.15–17. Seu Número deve ser numérico e positivo; referências selecionadas não precisam ser consecutivas. Seu Número, data e valor da guia identificam a instrução para detecção de duplicatas. O trailer soma zero e conta cada detalhe físico. Para compor arquivos multilote, use `generate_cancellation_batches` com `operations=("vehicle_tax_acbr", ...)`.

Esta é uma conversão **estrutural**: o writer ACBr transmite o movimento no N genérico e a Caixa documenta exclusão `900` nesse segmento, mas o manual MO37270 não relaciona as formas N5–N7. A biblioteca não verifica a inclusão original nem confirma a identidade usada pelo banco. A aceitação, os campos de identificação e o total exigem homologação antes de produção. A API de exclusão tributária convencional continua restrita às guias N1–N4.

[Writer ACBr, N genérico](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L630-L650) · [Writer N5–N7](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L810-L870) · [Manual Caixa, exclusão e N](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=10) · [Testes](../tests/test_pagfor_caixa_vehicle_tax_cancellation.py)
