# Código de receita no retorno tributário Banrisul

Nos retornos de GPS, DARF e DARF Simples, o campo `guide.revenue_code`
preserva também os caracteres das posições N.115–116 quando preenchidos. O
campo completo de receita ocupa as posições N.111–116. Antes, a propriedade
retornava apenas as quatro primeiras posições, mesmo quando o banco enviava
as seis. A sequência original permanece disponível em `raw_guide`.

Para a remessa habitual com quatro dígitos e dois espaços finais, a propriedade
continua com os mesmos quatro caracteres. Os leitores unitário e misto seguem
sem baixa automática para essas guias; a aceitação de conteúdo e retorno reais
depende de homologação bancária. A leitura de DARJ N8 não foi alterada.

O [leitor-base ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.LerTxtRetorno.pas#L1048-L1182)
lê seis posições para a receita. O [manual Banrisul BRR](https://pt.scribd.com/document/806738088/Banrisul-Contas-a-Pagar-Brr-Layout-Febraban-Cnab-240-Versao-14-06-24) também descreve seis posições para N1, N2 e N3.

Para a geração de GPS e DARF, consulte [o código de receita na remessa](pagfor-banrisul-remessa-receita-tributaria.md).
