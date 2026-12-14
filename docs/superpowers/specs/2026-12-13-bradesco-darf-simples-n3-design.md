# DARF Simples N3 Bradesco — desenho

## Objetivo

Adicionar a inclusão de `DarfSimplesPayment` ao PagFor Bradesco (237), com
um N3 por guia, sem mudar o modelo público, os helpers federais compartilhados
ou o parser de retorno.

## Fonte e decisão de período

O [manual Multipag Bradesco V08, jul./2025](https://assets.bradesco/content/dam/portal-bradesco/assets/pessoajuridica/pdf/jun-19-layout-multipag.pdf)
fixa o perfil em arquivo `089`, lote `C/22/18/012`, débito `01` e inclusão
`N000`. O N3 reserva fisicamente as posições 135–142 para o período de
apuração.

A tabela aponta incorretamente para a nota N006 (`MMAAAA`, seis posições),
mas a largura física, N008 (`DDMMAAAA`, oito posições), o
[leiaute FEBRABAN](https://cmsarquivos.febraban.org.br/Arquivos/documentos/PDF/Layout%20padrao%20CNAB240%20V%2010%2011%20-%2021_08_2023.pdf)
e o [writer genérico do ACBr](https://github.com/frones/ACBr/blob/2784a56ad10f60b9fa412c8d172e495e9d93a0e7/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L725-L760)
convergem em `DDMMAAAA`. Usar seis posições não preenche o registro de forma
documentada. Portanto, `DarfSimplesPayment.period` será serializado em oito
posições com `_date_field`.

O writer Bradesco do ACBr não é o envelope de referência: para lote somente
N cairia em versão `040` e deixaria P014 vazio. O manual corrente exige
`012` e `01`; o projeto deve manter o envelope Bradesco já adotado para N1,
N2 e N4.

## Serialização N3

Cada guia gera 240 bytes:

| Posições | Conteúdo |
| --- | --- |
| 1–17 | `237`, lote `0001`, detalhe 3, sequencial, `N000` |
| 18–37 / 38–57 | `payer_reference` / 20 espaços |
| 58–87 | `taxpayer_name` |
| 88–95 / 96–110 | data de pagamento / total em centavos |
| 111–116 | receita fixa `6106` e dois espaços |
| 117–118 / 119–132 | `01` CNPJ ou `02` CPF / documento em 14 posições |
| 133–134 | forma `18` |
| 135–142 | `period` em `DDMMAAAA` |
| 143–157 / 158–164 | receita bruta (15) / percentual (7) |
| 165–179 / 180–194 / 195–209 | principal, multa e juros (15 cada) |
| 210–240 | 31 espaços |

O total é principal + multa + juros. `gross_revenue` aceita zero,
`percentage` aceita de 0 a 99.999,99, principal é positivo e multa/juros
aceitam zero; todos devem ter no máximo duas casas decimais. O helper
`_federal_tax_segment` já representa exatamente este payload N3.

## Reuso e restrições

Criar um pequeno adaptador local em `bradesco.py` que valide CPF/CNPJ com
dígito verificador, exija `our_number=""`, rejeite `due_date` não nulo,
normalize `payer_reference` e chame `_federal_tax_segment` com banco `237`,
receita `6106  `, Nosso Número com 20 espaços e ocorrências com 10 espaços.

O lote é exclusivo e homogêneo de `DarfSimplesPayment`, admite no máximo
99.999 guias, usa serviço `22`, forma `18`, versão `012` e débito `01`.
Não misturar com GPS, DARF comum, GARE, O, A, J ou Pix. Manutenção,
cancelamento, reagendamento, W e baixa automática de retorno N3 ficam fora
do escopo; o retorno conserva a guia para conferência até haver arquivo
homologado.

## Verificação e documentação

Substituir a rejeição explícita por testes posicionais de CNPJ/CPF, períodos,
valores/totais/trailers, limites, atomicidade, lote misto nas duas ordens,
limite 99.999/100.000 e manutenção ainda rejeitada. Acrescentar
`--darf-simples` ao exemplo Bradesco e atualizar README/matriz para documentar
o período de oito posições, a diferença do ACBr e a homologação obrigatória.
