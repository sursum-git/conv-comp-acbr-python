# PagFor Banco do Brasil — GARE-SP (N/N4)

## Intenção

Gerar guias GARE-SP ICMS, DR e ITCMD em CNAB 240 BB.

## Objetivos

- Criar `GareSpPayment` com `tax_type` em `ICMS`, `DR` ou `ITCMD`.
- Gerar N físico com complemento N4, lote `98` e forma `22`, `23` ou `24`.
- Aceitar receita, contribuinte, vencimento, IE, etiqueta, referência, parcela, receita, multa e juros.
- Validar e não devolver conteúdo parcial.

## Não objetivos

- Não calcular tributos estaduais nem validar dados na SEFAZ.
- Não implementar outros estados, IPVA, DPVAT ou licenciamento.

## Abordagens

1. Modelo único com `tax_type`: escolhida; os três layouts são idênticos e só variam o código.
2. Três classes: descartada por repetição.
3. Apenas ICMS: descartada por limitar um layout já comum.

## Arquitetura

`GareSpPayment` terá `tax_type`, receita, CPF/CNPJ, nome, vencimento, inscrição estadual, etiqueta, referência `MMAAAA`, parcela, valor da receita, multa, juros, data de pagamento, referência do pagador e nosso número. O N4 usará código 22/23/24 conforme `tax_type`; o total é receita + multa + juros.

## Critérios de aceite

- Um pagamento emite 0,1,N,5,9 de 240 ASCII/CRLF.
- Os três tipos geram código correto, com lote exclusivo.
- Dados inválidos e lotes mistos falham sem conteúdo.
- Fluxos publicados permanecem inalterados e a homologação BB é obrigatória.
