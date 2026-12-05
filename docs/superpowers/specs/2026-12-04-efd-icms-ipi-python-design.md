# Núcleo EFD ICMS/IPI em Python — desenho técnico

## Intenção

Reimplementar em Python a geração da EFD ICMS/IPI hoje coberta pelo `ACBrSPEDFiscal`, para integrá-la ao módulo EDI customizado do Odoo. A implementação não terá dependência de ACBrLib, DLL, Object Pascal ou Odoo no núcleo.

Este documento substitui o foco da especificação anterior de NF-e. A reescrita de NF-e deixa de fazer parte da primeira entrega.

## Referência normativa

O alvo inicial é o leiaute **021**, aplicável aos períodos a partir de janeiro de 2027, conforme a Nota Técnica 2026.001. O Guia Prático 3.2.4 e o PVA 6.2.0 são referências de validação disponíveis em 04/12/2026. O leiaute aplicável será selecionado pela data final do período de apuração, nunca pela versão instalada do sistema.

## Objetivo

Gerar um arquivo TXT EFD ICMS/IPI determinístico e estruturalmente válido a partir de dados normalizados, e integrá-lo como um leiaute/exportação no EDI customizado do Odoo.

O núcleo será agnóstico ao repositório, à versão e ao ORM do Odoo. O add-on e o ponto de extensão EDI serão definidos posteriormente, como uma integração externa ao pacote. A primeira entrega termina no núcleo e em seu teste de contrato; criação de anexos e histórico no EDI será uma entrega posterior, quando o repositório-alvo estiver definido.

## Fora de escopo da primeira entrega

- EFD-Contribuições, ECD e ECF;
- transmissão, assinatura ou execução do PVA;
- cálculo tributário e contabilização;
- registros de transporte, comunicação, energia, CIAP, produção e inventário que não tenham dados de origem disponíveis;
- importação de arquivos EFD legados.

## Abordagens consideradas

1. Usar ACBrLib: não há ACBrLib para o `ACBrSPEDFiscal`.
2. Traduzir classes Delphi literalmente: manteria acoplamentos e padrões de Object Pascal. Descartada.
3. **Núcleo Python por comportamento + adaptador Odoo**: referências ACBr e guia oficial definem o comportamento; o núcleo expõe API Python tipada e o adaptador apenas coleta/persiste dados. Escolhida.

## Arquitetura

```text
Odoo EDI customizado
       |
       v
OdooEfdFiscalAdapter -- dados normalizados --> efd_fiscal (núcleo Python)
                                                    |
                                                    v
                                    EfdFiscalWriter / EfdFiscalValidator
                                                    |
                                                    v
                                     bytes TXT + diagnóstico estruturado
       |
       v
anexo/histórico EDI do Odoo
```

### Núcleo `efd_fiscal`

- `models`: dataclasses imutáveis para estabelecimento, participante, produto, unidade, documento fiscal, item, resumo analítico, apuração e inventário.
- `records`: classes de registro com código, ordem, formatação e regra de presença.
- `blocks`: blocos `0`, `C`, `E`, `H` e `9`; blocos ausentes são encerrados conforme o leiaute.
- `writer`: serialização `|REG|...|` em ISO-8859-1, datas `DDMMAAAA`, decimais sem separador de milhar e quebra `CRLF`.
- `validation`: obrigatoriedade, unicidade de códigos, referências, somatórios, datas do período e contadores dos registros `9900`, `9990` e `9999`.
- `layout`: perfil e versão datados, permitindo evoluir sem alterar arquivos de períodos anteriores.

### Adaptador Odoo

- Não contém regras de serialização EFD.
- Converte empresas, parceiros, produtos, notas, itens, impostos, inventário e apuração para o contrato do núcleo.
- Entrega o TXT ao mecanismo EDI existente, que guarda o anexo, estado, hash e mensagens.
- É isolado em pacote/add-on próprio para não tornar o núcleo dependente do ORM Odoo.

## Primeiro recorte funcional

O primeiro arquivo suportará uma empresa e um estabelecimento por período, com documentos NF-e de entrada e saída já calculados no Odoo.

Os cenários incluídos são NF-e normal, cancelada e devolução; ICMS próprio, substituição tributária, DIFAL e FCP; IPI; inventário; e ajustes de apuração. Documento, operação ou registro que não pertença a esse contrato deve produzir diagnóstico explícito, sem geração parcial.

- Bloco `0`: `0000`, `0005`, `0100`, `0150`, `0190`, `0200` e encerramento.
- Bloco `C`: `C001`, `C100`, `C170`, `C190` e encerramento.
- Bloco `E`: `E001`, `E100`, `E110` e encerramento, sempre presentes. Ausência de valores de apuração produz zeros somente quando o contrato de dados informar que o estabelecimento não teve movimento; caso contrário, impede a geração.
- Bloco `E` para estabelecimento industrial/equiparado: `E500` e os registros de IPI necessários ao cenário informado, além de `E100` e `E110`.
- Bloco `H`: `H001`, `H005`, `H010` e encerramento, quando houver inventário informado.
- Bloco `9`: `9001`, `9900`, `9990` e `9999`, sempre calculados pelo núcleo.

O produto não inventará apuração nem impostos: ausência ou insuficiência de dados gera diagnóstico e impede a geração final.

## Contrato público

```python
result = EfdFiscalGenerator().generate(input_data)
```

O gerador seleciona o leiaute pela data final do período. Período sem leiaute implementado resulta em erro explícito. `result` contém `content` (bytes TXT), `sha256`, `record_counts`, `warnings` e `errors`. Quando houver `errors`, `content` será ausente: nunca produzirá arquivo parcialmente válido.

## Compatibilidade e licença

O ACBr será usado como referência de comportamento e para criação de fixtures; fontes não serão copiados nem distribuídos. O formato normativo é o Guia Prático/Nota Técnica oficial da EFD ICMS/IPI.

## Estratégia de teste

1. Testes unitários para campos, formatação, ordem, contadores e totais.
2. Fixtures para documentos de entrada e saída, apuração ICMS, apuração de IPI e inventário, incluindo período sem movimento.
3. Comparação semântica com arquivos de referência ACBr quando aplicável.
4. Contrato de integração do adaptador com dados fiscais fixos, sem dependência de ORM.
5. Validação manual inicial de todos os cenários no PVA 6.2.0 antes de liberar o leiaute no EDI.

## Critérios de aceite

- Gera TXT para um período mensal do leiaute 021 com NF-e de entrada e saída, apuração ICMS, apuração de IPI e inventário.
- Registros são ordenados, formatados e contabilizados corretamente.
- Erros de referência, período, total ou obrigatoriedade são explicados antes de gerar o arquivo.
- O núcleo aceita dados normalizados por contrato, sem acoplamento ao ORM ou ao EDI Odoo.
- Arquivos representativos com movimento, sem movimento e com IPI são validados no PVA 6.2.0 sem erro estrutural.

## Decisões deixadas para a integração

- Mapeamento dos campos do módulo fiscal existente para cada registro EFD.
- Perfil do estabelecimento e blocos adicionais exigidos pela UF/atividade.
- Fonte dos saldos de apuração `E110` e do inventário `H010`.
