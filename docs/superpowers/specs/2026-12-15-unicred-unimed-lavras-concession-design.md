# Arrecadação Unicred Unimed Lavras — desenho técnico

## Objetivo

Gerar remessas CNAB 240 de arrecadação por código de barras para o perfil contratual Unimed Lavras da Unicred Cooperativa, sem declarar suporte genérico à cooperativa.

## Contexto e limites

O adaptador Unicred atual gera A/B e J/J52 no envelope `136/103/042`. A especificação EDI contratual da Unimed Lavras descreve contas de arrecadação no segmento O, em arquivo `103`, lote `C/<20 ou 22>/11/046` e indicador de débito `01` nas posições 223–224 do cabeçalho de lote. Ela é exclusiva daquele convênio e não confirma que o perfil seja aceito por outras cooperativas ou contratos Unicred.

O recurso será explicitamente opt-in por `concession_profile="unimed_lavras_2023"`. O chamador deve informar `concession_service="20"` ou `"22"`; não haverá padrão implícito porque o documento admite os dois serviços. Sem o perfil, `ConcessionPayment` continua não suportado pela Unicred.

O lote aceita somente `ConcessionPayment`, um segmento O de inclusão por conta, até 99.999 itens. O código de barras terá 44 dígitos e começará por `8`; o Seu Número terá até 20 caracteres ASCII; o Nosso Número deve ficar vazio; o total e as contagens usam os trailers CNAB compartilhados. A implementação não cobre retorno, exclusão, W/FGTS, Pix, A/B ou J/J52 nesse perfil. Homologação do convênio permanece obrigatória.

## Abordagens consideradas

1. Habilitar O no gerador Unicred padrão: incorreto, pois generalizaria um contrato exclusivo.
2. Duplicar serialização de header, O e trailers: aumenta risco de divergência e repete helpers consolidados.
3. Criar subperfil Unicred O-only, reutilizando o envelope de transferência e o serializador compartilhado do segmento O: mantém o padrão intocado e centraliza regras comuns. Esta é a abordagem adotada.

## Contrato público

`UnicredCooperativaPagForGenerator.generate()` ganhará os argumentos opcionais `concession_profile` e `concession_service`.

```python
generator.generate(
    remittance,
    concession_profile="unimed_lavras_2023",
    concession_service="22",
)
```

O perfil inválido gera diagnóstico no campo `concession_profile`. Serviço ausente ou fora de `20`/`22` gera diagnóstico em `concession_service`. Conta, boleto, Pix, FGTS ou mistura de modalidades gera diagnóstico em `payments`; Nosso Número preenchido gera diagnóstico em `our_number`. Nenhum desses casos expõe conteúdo parcial.

## Reuso

Uma subclasse privada de `_TransferBatch042` mantém os campos de empresa, arquivo `103`, validações de conta de origem e montagem dos trailers já usados pela Unicred. Ela altera apenas o limite do lote, o cabeçalho de lote (`046`, `01`) e a seleção O-only. `_concession_segment` continua como fonte única dos campos posicionais de O.

## Verificação

Testes posicionais cobrirão ambos os serviços, cabeçalhos, P014, dois O, total e contagens. Também cobrirão opt-in obrigatório, perfil/serviço inválidos, O-only, Nosso Número preenchido, barcode/valor/texto inválidos, atomicidade, limite de 99.999 itens, regressão A/B/J/J52/J53 e o exemplo de linha de comando.

## Fonte

Especificação EDI Unicred/Unimed Lavras, seções 5.1 e 5.3 (contrato exclusivo da Unimed Lavras); FEBRABAN CNAB 240 v10.11, cabeçalho de lote e segmento O; escritor Unicred e segmento O genérico do ACBr `2784a56`.
