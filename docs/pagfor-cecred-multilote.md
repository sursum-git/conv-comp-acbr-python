# CECRED/Ailos: arquivo com múltiplos lotes

`CecredPagForGenerator.generate_batches` reúne lotes gerados e validados individualmente em um arquivo. As opções são as de `generate`, informadas por lote:

```python
resultado = CecredPagForGenerator().generate_batches(
    (remessa_conta, remessa_boleto, remessa_arrecadacao),
    batch_options=(
        {},
        {"dda": True},
        {"concession_profile": "acbr_compatibility",
         "concession_service": "22", "concession_form": "11"},
    ),
)
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo_cnab = resultado.content
```

Para incluir um lote de exclusão de boletos, use `{"operation": "cancel_boleto"}` nas opções do lote, sem outras opções; cada remessa segue as regras de `generate_boleto_cancellation`. Nosso Número de exclusão repetido em lotes diferentes é rejeitado. Outras referências repetidas entre lotes não são verificadas.

O método exige empresa, sequência, data/hora e ambiente comuns; os cabeçalhos e reservas do trailer também devem coincidir. Renumera os lotes, preserva seus registros e totais e recalcula os contadores do arquivo. Uma falha rejeita todo o arquivo. O limite é de 9.998 lotes e 999.999 registros físicos.

Cada lote Pix no perfil `ailos_103` pode ser informado com `{"pix_profile": "ailos_103"}`. Seus cabeçalhos `046` diferem dos cabeçalhos `088` dos perfis legados; portanto, o método não mistura esses perfis no mesmo arquivo. `generate_pix_batches` continua disponível para arquivos exclusivamente Pix.

As contas de origem aceitam `account_type=None` ou `"01"`, sem número específico de conta de pagamento. Outros dados de tipo são rejeitados para evitar descarte: os cabeçalhos usados não têm campo independente para eles. O Pix já seguia essa regra e mantém suas próprias modalidades de conta do destinatário. Uma cópia do manual Ailos v06 descreve o débito na conta corrente do cooperado; a aceitação do convênio precisa ser confirmada. [Cópia do manual, seção 7](https://pt.scribd.com/document/740052206/Manual-Tecnico-de-Pagamento-por-Arquivo-2021)

A composição segue a estrutura do [provedor ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas) e reutiliza os geradores existentes. A combinação das modalidades, inclusive exclusões e os perfis tributário e de arrecadação de compatibilidade ACBr, precisa de confirmação e homologação com a cooperativa. O [aviso Ailos sobre DDA](https://www.ailos.coop.br/releases/mudanca-no-pagamento-por-arquivo) descreve o vínculo J53, mas não confirma todas as combinações de lote.

Para identificadores de empresa e favorecido no perfil 088, consulte [CNPJ alfanumérico na Ailos](pagfor-cecred-cnpj-alfanumerico.md).
