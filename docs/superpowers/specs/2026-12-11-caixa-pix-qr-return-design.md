# Retorno Pix QR dinâmico Caixa — desenho

## Objetivo

Ler no mesmo contrato público de retorno de boletos Caixa a forma `47` (Pix QR
dinâmico CobV com vencimento) do arquivo CNAB 240 `080`, lote `C/20/47/041`.
O leitor é de conferência: nenhum item Pix da forma 47 poderá autorizar baixa
automática até haver retorno homologado do convênio.

## Contrato público

- `parse_caixa_boleto_return()` continua sendo a entrada única; não será criada
  uma API paralela para a mesma família J/J52/Z.
- `CaixaBoletoReturnPayment` ganha, no fim, `pix_j52: CaixaBoletoReturnPixJ52 | None`.
  A adição com valor padrão preserva a construção existente dos modelos.
- `CaixaBoletoReturnPixJ52` expõe sequência, pagador, beneficiário,
  `pix_location` e `pix_txid`, retirando somente o padding final. URL e TXID
  são conteúdo devolvido para auditoria, não validação de confirmação.
- Nas formas 30/31, `j52` continua convencional e `pix_j52` é `None`; na 47,
  ocorre o inverso. A autenticação Z continua opcional.

## Leitura e validação estrutural

- Aceitar exclusivamente arquivo Caixa `080`, retorno, lote `C/20`, forma 47,
  versão 041 e marcador `PIX` nas posições 172–174 do cabeçalho de arquivo.
- O J é o principal; na forma 47, o J52 Pix é obrigatório e complementar ao
  J, enquanto Z permanece opcional, na ordem física já controlada por
  `_physical_groups`. J isolado, duplicados, sequência quebrada e segmentos
  estranhos continuam sendo erro de estrutura.
- J52 Pix: pagador 20–75, beneficiário 76–131, URL 132–210 e TXID 211–240
  (posições inclusivas no manual). Preservar caixa e conteúdo retornado.
- Manter o parse dos campos comuns de J (datas, valores, referência,
  ocorrências e número bancário), inclusive valores inválidos como dados de
  conferência onde o leitor existente já os preserva.

## Segurança de baixa

`is_settled` será sempre `False` para forma 47, até com `production=True`,
ocorrência `00` (efetivado), J52 Pix/Z coerentes e totais corretos. A ocorrência
`BD` indica apenas acatamento. A referência possui apenas seis dígitos, o TXID é
opcional e o leiaute não traz EndToEndId; portanto não há vínculo suficiente
para conciliação idempotente automática.

O marcador `PIX` não deve flexibilizar o candidato de liquidação do helper
compartilhado: as formas 30/31 seguem exigindo o perfil atual e mantêm suas
regras de baixa inalteradas.

## Evidência e homologação pendente

O leiaute Caixa MO37270 v036 define a forma, o header `PIX`, J, J52 Pix e Z:
[manual oficial](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=12),
[J](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=21),
[J52 Pix](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=25) e
[Z](https://www.caixa.gov.br/Downloads/pagamentos-de-salarios-fornecedores-e-auto-pagamento/Leiaute_CNAB240_Pagamentos_e_Debito_Automatico.pdf#page=40).

Antes de habilitar baixa, homologar retorno de agendamento, efetivação,
rejeição e reprocessamento, com e sem Z, e definir vínculo persistente entre
remessa original e retorno.
