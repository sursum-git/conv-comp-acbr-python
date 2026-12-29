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
