# Folha de pagamento Santander CNAB 240 — desenho

## Objetivo

Adicionar a geração de inclusão de folha Santander por
`SantanderPagForGenerator.generate_payroll(remittance)`, sem alterar o
significado de `generate()` para fornecedores.

## Contrato público

A nova operação recebe uma `PaymentRemittance` exclusiva de
`AccountPayment`. Cada empregado deve ser um `Beneficiary` com CPF numérico
válido, conta Santander (`033`) e câmara `"000"`. São aceitas conta-corrente
(`None` ou `"01"`) e poupança (`"03"`), que escolhem respectivamente as
formas `01` e `05`. A rota rejeita TED, DOC, Pix, ISPB, conta de pagamento,
`payment_account_number`, complemento B convencional Santander, CNPJ de
empregado e misturas de formas ou modalidades.

O método próprio é o limite de intenção: não será criado outro modelo público
nem será reinterpretado um `AccountPayment` enviado a `generate()` como
folha. `generate_batches()` não reúne folhas nesta entrega.

## Serialização

O arquivo é `033/060`, com densidade `00000` no header de arquivo. Na rota de
folha, o DV da agência da empresa fica em branco e o nome do banco é `BANCO
SANTANDER`; os campos opcionais de endereço do header de lote usam os mesmos
vazios/zeros da estrutura CNAB existente. O lote é exclusivamente
`C/30/01/031` ou `C/30/05/031`, com um A e um B físico por empregado. O A usa
movimento `000`, câmara `000`, banco favorecido `033`, `00` em A.218--219,
reserva em branco e aviso `0`.

O B usa tipo de inscrição `1`, CPF completado a 14 posições, endereço
opcional vazio, data de pagamento em B.128--135, valor de documento igual ao
valor de A, demais valores financeiros zerados, `0000` em B.211--214 e
ocorrências em branco. A API atual não tem endereço nem código de histórico de
folha; por isso B.226--230 será `00000`, deixando o histórico padrão contratado
no Santander prevalecer. Esta decisão precisa de homologação se o convênio
exigir código diferente.

Os trailers reutilizam a estrutura CNAB existente: com N empregados há 2N
detalhes, o trailer de lote conta `2N + 2`, e o trailer de arquivo `2N + 4`.

O header de empresa da folha aceita CPF numérico ou CNPJ alfanumérico de 14
posições previsto pelo manual atual. A folha continua exigindo CPF numérico
para o empregado.

## Fora do escopo

- retorno, baixa, conciliação, manutenção, cancelamento e multilote de folha;
- cartão-salário, TED, DOC, Pix, segmento C, holerite ou histórico contratual
  configurável;
- transmissão e homologação bancária real.

## Evidências

- O manual Santander Folha de Pagamento CNAB 240 YLEC_2402 v12.1 define
  arquivo `033/060`, serviço `30`, formas `01` e `05`, versão `031`, A+B e
  os campos posicionais usados neste desenho.
- O conversor ACBr mapeia `tsPagamentoSalarios` para `30` e as formas
  correntes/poupança para `01`/`05`; o writer Santander é genérico, sem rota
  própria de folha nem validação contratual.
- O gerador Python atual só produz serviços `20`, `22` e `23` no Santander;
  portanto a rota C/30 precisa ser explícita e isolada.

Manual oficial: <https://cms.santander.com.br/sites/WPS/documentos/arq-folha-pagamento-portugues/26-05-25_132942_layout-folha-pagamento-cnab-240.pdf>

Fontes ACBr: <https://svn.code.sf.net/p/acbr/code/trunk2/Fontes/ACBrPagFor/Base/ACBrPagForConversao.pas> · <https://svn.code.sf.net/p/acbr/code/trunk2/Fontes/ACBrPagFor/Bancos/PagFor.Santander.GravarTxtRemessa.pas>
