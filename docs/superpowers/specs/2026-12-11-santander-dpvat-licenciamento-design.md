# Santander PagFor — inclusão de DPVAT N4 e licenciamento N5

## Intenção

Gerar inclusões de DPVAT e licenciamento no segmento N do Santander, conforme o leiaute CNAB 240 v11.7, sem reutilizar o N567 genérico do ACBr.

## Objetivos

- Emitir DPVAT em lote `C/22/27/010`, segmento N4 de 240 posições, somente para SP e MG, com opção `5`.
- Emitir licenciamento em lote `C/22/26/010`, segmento N5 de 240 posições, para SP, MG e PR, com CRLV em SP somente por retirada no DETRAN/Ciretran (`2`).
- Reaproveitar validações puras do veículo pelos três segmentos; cada guia terá serializador e offsets próprios.
- Rejeitar erro antes de devolver qualquer arquivo parcial.

## Fora de escopo

- DPVAT PR: o modelo não expressa a distinção obrigatória entre opções `3` e `4`.
- Licenciamento SP com CRLV pelos Correios (`withdrawal_option="1"`): o modelo não informa taxa de expedição nem se é antecipado, ambos necessários para validar o valor e a opção.
- Consulta DETRAN (serviço 14), manutenção de agendamento e retorno.
- DPVAT/licenciamento para qualquer UF fora de SP, PR e MG; DPVAT PR também fica excluído nesta entrega.
- Alterar a serialização ou o contrato público do N3/IPVA.

## Abordagens consideradas

1. Reutilizar N567 do ACBr: descartada; ele produz 239 posições e seu perfil Santander usa versão de lote `030`.
2. Derivar uma linha pronta do N3: descartada; N5 insere retirada de CRLV na posição 163 e desloca o novo RENAVAM.
3. **Criar serializadores Santander próprios, com helpers puros do N3:** escolhida; preserva N3 e torna os offsets de N4/N5 explícitos e testáveis.

## Arquitetura

`_santander_vehicle.py` concentra os helpers puros de documento, RENAVAM, referência, UF e placa, compartilhados pelo N3/IPVA, N4/DPVAT e N5/licenciamento. `_santander_vehicle_taxes.py` expõe `_dpvat_segment(payment, sequence)` e `_licensing_segment(payment, sequence)` e monta separadamente os 240 caracteres de cada guia.

`SantanderPagForGenerator` aceita lote homogêneo, trata as formas `25`, `26` e `27` como `tax_batch` de serviço `22` e versão `010`, e mantém cabeçalhos, trailers, sequenciamento e totalização comuns. A nomenclatura local segue o manual Santander v11.7 (`N3=IPVA`, `N4=DPVAT`, `N5=licenciamento`); ela não coincide com o rótulo histórico N567 do ACBr.

## Contrato e validações

- Receita aceita vazio ou `000000` e vai como seis zeros; `our_number` precisa estar vazio na inclusão.
- CPF/CNPJ, exercício, RENAVAM, município, placa e valor seguem as validações já aplicadas ao N3. RENAVAM antigo tem nove dígitos; o novo é lógico de onze, gravado em doze posições com zero à esquerda. A entrada física de doze posições só é aceita se iniciar em `0` e é normalizada aos onze dígitos lógicos; é compatibilidade deliberada com o N3/IPVA.
- DPVAT aceita somente SP/MG e grava opção `5`; PR retorna diagnóstico explícito.
- Licenciamento: SP/MG aceitam `payment_option` vazio ou `5` e gravam `5`; PR exige `payment_option` `1` ou `2`. SP aceita somente `withdrawal_option="2"`; MG/PR exigem `0`.
- `due_date` em licenciamento é rejeitado, pois N5 não possui esse campo. Não há cálculo de taxa de expedição ou determinação automática de licenciamento antecipado; por isso CRLV pelos Correios (`1`) é rejeitado em vez de assumir o valor informado.
- Antes da serialização, o lote rejeita duplicidade de DPVAT por forma `27` + RENAVAM normalizado + exercício, e de licenciamento por forma `26` + RENAVAM normalizado. Quando há novo RENAVAM, ele prevalece para a chave.

## Critérios de aceite

- Todos os registros, incluindo N4/N5, têm 240 posições e CRLF; lote usa `C/22/27/010` ou `C/22/26/010`.
- Testes posicionais verificam cada complemento, totais, RENAVAM novo e o deslocamento do CRLV em N5.
- Testes de erro cobrem DPVAT PR, CRLV-SP pelos Correios, opções/UF inválidos, `due_date`, duplicidade normalizada, misturas e uma segunda guia inválida sem conteúdo parcial.
- A entrega é documentada como dependente de homologação do convênio Santander.
