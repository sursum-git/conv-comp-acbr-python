# Cabeçalho de retorno para integração

Os leitores mistos de BB, Banrisul, Bradesco, Caixa, Inter, Itaú, Santander, Sicoob e Sicredi
expõem `resultado.raw_header`: o primeiro registro de 240 posições, preservado
como texto Latin-1. Para recuperar os bytes originais, use:

```python
cabecalho_bytes = resultado.raw_header.encode("latin-1")
```

Esse campo permite à integração consultar os dados de identificação do arquivo
conforme o leiaute do banco. O integrador deve conferir empresa, conta e
sequência com seus próprios dados. Preservar o cabeçalho não comprova
titularidade, origem, homologação nem pagamento; as regras de baixa dos leitores
permanecem as mesmas.

O campo foi acrescentado como argumento opcional nomeado; chamadas posicionais
existentes continuam aceitas. O cabeçalho não aparece na representação textual
do resultado e não participa da comparação entre objetos. Os retornos mistos de
CECRED, Cresol, Safra e Unicred já expõem `raw_header`.

Para consultar a inscrição e a sequência sem extrair as posições manualmente:

```python
from pagfor import extract_return_file_header

dados = extract_return_file_header(resultado.raw_header)
tipo_inscricao = dados.registration_type
numero_inscricao = dados.registration_number
sequencia_arquivo = dados.file_sequence
```

A função aceita o cabeçalho como texto Latin-1 ou bytes e retorna também
`bank_code`. Os campos são textos brutos: o número conserva todas as 14
posições, inclusive zeros e letras, e a sequência conserva suas seis posições.
A função exige 240 posições, código de banco suportado e identificação de
cabeçalho de arquivo. A extração não valida o documento, a titularidade ou a origem do arquivo e não
determina a baixa. No retorno financeiro SISPAG Itaú 080/081 a sequência é
`None`: as posições comuns são reservadas. O leiaute DDA Itaú usa outro formato
e é rejeitado pela função.

São aceitos cabeçalhos de retornos financeiros mistos dos bancos BB, Santander,
Banrisul, Inter, CECRED, Caixa, Cresol, Unicred, Bradesco, HSBC legado, Itaú,
Safra, Sicredi e Sicoob. Nos perfis estruturais, a extração não substitui a homologação.
