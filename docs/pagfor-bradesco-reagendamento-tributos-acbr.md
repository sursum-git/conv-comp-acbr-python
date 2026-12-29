# Reagendamento estrutural de tributos no Bradesco

O perfil opcional `tax_reschedule_profile="acbr_compatibility"` gera comandos de reagendamento para GPS/N1, DARF/N2, DARF Simples/N3 e GARE-SP/N4. Passe a guia original da inclusão, com seu `our_number` vazio, e o Nosso Número devolvido pelo banco na instrução:

```python
from datetime import date
from dataclasses import replace
from pagfor import BradescoPagForGenerator, BradescoScheduleInstruction

instrucao = BradescoScheduleInstruction(guia_original, nosso_numero_retorno, "reschedule", date(2027, 1, 4))
resultado = BradescoPagForGenerator().generate(
    replace(remessa, payments=(instrucao,)), tax_reschedule_profile="acbr_compatibility"
)
if resultado.errors:
    raise ValueError(resultado.errors)
arquivo = resultado.content
```

O mesmo perfil pode ser passado a `generate_batches`. O N recebe movimento `519`, Nosso Número nas posições 38–57 e a nova data nas posições 88–95. A referência da empresa, os valores, o conteúdo fiscal da guia e o total do lote são preservados. O Nosso Número é obrigatório. Com o perfil ativo, o arquivo rejeita duas instruções `519` ou `999` com o mesmo Nosso Número na mesma modalidade tributária, inclusive em lotes diferentes; identificadores de modalidades distintas não são cruzados. A integração deve evitar repetições entre arquivos. A exclusão `999` já existente não precisa desse perfil. Sem a opção explícita, o reagendamento N permanece rejeitado.

Esta opção reproduz a estrutura do [escritor genérico ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.GravarTxtRemessa.pas#L629-L649). O [manual Multipag](https://wspf.bradesco.com.br/wsValidadorUniversal/Content/Pdf/Multipag_Bradesco_PIX_240_posicoes.pdf#page=34) define o segmento N e os códigos gerais de movimento, mas **não confirma expressamente o reagendamento para esses tributos**. A chave, os totais, a nova data e a aceitação da operação dependem de confirmação e homologação com o convênio Bradesco; os retornos tributários existentes não foram ampliados por este perfil.
