# Banrisul: tributos federais sem código de barras

## Objetivo

Adicionar à remessa BanriPag (`041`, arquivo/lote `107`) os pagamentos de GPS,
DARF normal e DARF Simples sem código de barras, reutilizando o serializador
CNAB 240 comum de segmentos N1, N2 e N3.

## Escopo

- `GpsPayment` em lote `C/22/17/012`, com registro N e complemento N1;
- `DarfPayment` em lote `C/22/16/012`, com registro N e complemento N2;
- `DarfSimplesPayment` em lote `C/22/18/012`, com registro N e complemento N3;
- um tipo de guia por arquivo/lote;
- exemplo executável e documentação de uso e homologação.

## Regras confirmadas

O manual BanriPag separa os lotes pelas formas `16`, `17` e `18`, usa N para
tributos sem código de barras e especifica, respectivamente, N2, N1 e N3 como
complementos. A receita fica em N.111--116 e o identificador fiscal em
N.117--134. O N3 usa receita fixa `6106` e não possui campo de vencimento.

O arquivo permanece na versão `107`, mas o lote tributário usa versão `012`.
Isso acompanha a regra confirmada para PagFor Banrisul no ACBr e evita aplicar
indevidamente a versão de fornecedores ao produto tributário.

O perfil usa serviço `22` (contas, tributos e impostos), como o ACBr. O manual
também lista o serviço `90` para benefícios INSS, sem relacioná-lo de forma
inequívoca ao N1; essa escolha precisa ser homologada no convênio BanriPag.

As referências da empresa e do banco ocupam as partes comuns N.018--037 e
N.038--057. Como o leiaute não torna esses campos obrigatórios, a API aceita
string vazia e grava espaços.

Fonte: [manual BanriPag CNAB 240](https://www.banrisul.com.br/bob/site/link/midias/46936_Contas-a-Pagar-BRR-Layout-FEBRABAN-CNAB-240.pdf), seções 3.1, 4.1.1.7 e N1--N3.

## Decisões

- Extrair o laço de lote tributário para `_cnab240_federal_tax.py`, parametrizado
  pelo perfil específico do banco, e migrar o Sicoob sem alterar seus bytes.
- No Banrisul, validar a estrutura documentada sem impor regras bancárias não
  publicadas, como dígitos verificadores de CPF/CNPJ ou limitação de GPS a
  CPF/CNPJ. O complemento comum já valida os tipos GPS admitidos pelo CNAB.
- Validar receita com quatro dígitos e impedir `0000`; reservar `6106` para N3.
- Rejeitar `due_date` no DARF Simples para não descartar dado fornecido pelo
  integrador.
- Não incluir manutenção ou leitor de retorno tributário neste incremento. O
  retorno BanriPag será uma entrega própria e não poderá dar baixa automática
  sem amostras reais/homologação.

## Riscos aceitos

O manual público descreve o formato, mas não substitui o convênio BanriPag.
Cada modalidade deve ser homologada no canal do cliente antes de produção.
