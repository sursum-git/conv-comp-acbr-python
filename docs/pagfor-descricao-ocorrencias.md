# Descrição de ocorrências de retorno

Use `describe_occurrences(codigos, profile=...)` para consultar as descrições
dos códigos já expostos pelos leitores, mantendo a ordem e os códigos originais.
`description=None` indica que não há descrição disponível nesse perfil.

```python
from pagfor import describe_occurrences

avisos = describe_occurrences(("BD", "00"), profile="itau_acbr")
for aviso in avisos:
    print(aviso.code, aviso.description)
```

Perfis explícitos: `acbr_base` para a tabela da base Delphi; `itau_acbr`
para a tabela específica Itaú; `sicoob_acbr` para a base com as três
substituições Sicoob; e `caixa_acbr` para a base herdada pela Caixa. Na
Caixa, `00` retorna descrição indisponível: o texto correspondente no fonte
é um placeholder. No Itaú, códigos ausentes da tabela própria não recebem
automaticamente a descrição genérica.

As descrições reproduzem a referência ACBr e podem diferir do manual vigente ou
do convênio. São informativas e não alteram `is_settled` nem comprovam
pagamento. Não aplique ao conteúdo bruto de segmentos cujas últimas posições
não são ocorrências, como certos J52 Pix. Alguns complementos expõem
`occurrences=None` quando não há interpretação: nesse caso não chame a
função, pois não há códigos para descrever. `raw_occurrences` preserva o
conteúdo físico e não deve ser tratado automaticamente como ocorrência.

O módulo `pagfor.occurrences` deriva dos leitores ACBr identificados abaixo,
mantém os créditos dos autores e é distribuído sob LGPL-2.1 ou posterior.
O texto da licença acompanha o projeto em [LICENSE-LGPL-2.1.txt](../LICENSE-LGPL-2.1.txt).

Fontes: [leitor-base ACBr, SVN r50030](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.LerTxtRetorno.pas),
[Itaú](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Itau.LerTxtRetorno.pas),
[Sicoob](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Sicoob.LerTxtRetorno.pas)
e [Caixa](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Caixa.LerTxtRetorno.pas).
