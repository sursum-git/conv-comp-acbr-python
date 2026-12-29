# Nome do arquivo de remessa Inter

O [manual oficial Inter CNAB 240 v1.21, seção 3.1](https://static.bancointer.com.br/enterprise-solution/cnab240/manual/Manual_CNAB240_Pagamentos.pdf#page=6), de 10/02/2026, orienta usar nomes no formato `CI240_001_0000769.REM`. A seção descreve um número sequencial de sete dígitos no nome e afirma que ele deve corresponder ao sequencial no header da remessa.

Há uma divergência no próprio manual: a seção 3.1 aponta as posições 111–117 para o sequencial, enquanto a [tabela do header, seção 4.1](https://static.bancointer.com.br/enterprise-solution/cnab240/manual/Manual_CNAB240_Pagamentos.pdf#page=9), informa as posições 158–163, com seis dígitos. Confirme com o Inter como relacionar os dois formatos no seu convênio antes de enviar a remessa. A biblioteca devolve o conteúdo em bytes; a aplicação escolhe o nome do arquivo.

Por exemplo, com um nome fictício previamente definido conforme a orientação do banco:

```python
from pathlib import Path

# resultado é o GenerationResult produzido pelo gerador Inter.
if resultado.errors:
    raise ValueError(resultado.errors)
if resultado.content is None:
    raise ValueError("A remessa não contém dados")

Path("CI240_001_0000769.REM").write_bytes(resultado.content)
```

O nome acima é apenas um exemplo; não substitui a sequência acordada com o banco nem comprova a homologação da remessa.
