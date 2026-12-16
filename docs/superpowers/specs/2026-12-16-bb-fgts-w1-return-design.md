# Retorno W1 de FGTS do Banco do Brasil — desenho

## Intenção

Expor de forma estruturada o complemento `W19/01` de FGTS que já é preservado em bruto pelo leitor de arrecadação do Banco do Brasil. Isso permite ao EDI consumir contribuinte, receita, identificador FGTS, lacre, dígito e ocorrências sem interpretar posições CNAB.

## Escopo

- Acrescentar `fgts_w1_complements` em cada `BBConcessionReturnPayment`.
- Reutilizar `FGTSW1ReturnComplement` e `_read_fgts_w1_return`, já empregados nos retornos Caixa, Bradesco, Santander e Sicoob.
- Preservar `raw_w_complements` integralmente e manter qualquer grupo com W fora da baixa automática.
- Cobrir W1 válido, W não-FGTS e a associação ao O correto.

## Fora do escopo

- Não alterar remessa, convênios ou validação/homologação bancária.
- Não criar baixa automática de FGTS/W.
- Não atribuir semântica a complementos W diferentes de `W19/01`.

## Abordagens

1. Manter apenas o W bruto: não atende consumidores que precisam dos campos fiscais.
2. Criar parser exclusivo do BB: duplica lógica e pode divergir dos quatro adaptadores existentes.
3. **Reutilizar o parser comum:** escolhido, pois mantém uma representação única e só amplia a projeção do retorno BB.

## Contrato

Para cada W associado fisicamente a um O, o leitor mantém o texto em `raw_w_complements`. Quando o complemento for `W19` com tributo `01`, também inclui um `FGTSW1ReturnComplement` correspondente em `fgts_w1_complements`, na mesma ordem. A presença de qualquer W continua impedindo `is_settled=True`.
