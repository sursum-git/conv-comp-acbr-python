# PagFor: comparação com fontes recentes

A matriz principal foi construída com o espelho ACBr `2784a56` de 2025. Em 28/12/2026, a comparação foi atualizada contra o [espelho de terceiros `d0cf914`](https://github.com/joaoduarte19/ACBr/tree/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor), identificado como SVN r50030. O HEAD do SVN oficial não foi confirmado; esta comparação não comprova paridade com ele.

| Área examinada | Resultado e limite |
| --- | --- |
| BB e Caixa | Foram comparadas alterações dos escritores e verificados A/B e cabeçalhos do depósito judicial BB. Guias N/W e retornos não foram auditados integralmente. |
| Itaú e Bradesco | Os escritores mudaram e os leitores específicos examinados permanecem iguais ao espelho antigo. O Itaú recente usa arquivo 080; a API preserva 081 por padrão e oferece 080 explicitamente. Não foram confrontadas todas as combinações de campos. |
| Bradesco, forma 20 | Há conversão estrutural de pagamento com autenticação conforme ACBr. O manual não detalha os dados contratuais; a aceitação depende de confirmação e homologação. [Uso e limitações](pagfor-bradesco-autenticacao.md). |
| Santander, Sicoob e Sicredi | Foram comparados os três escritores e os três leitores específicos entre as revisões. Isso não cobre todos os segmentos herdados da base. O indicador de débito do boleto Sicoob forma 30 foi alinhado ao escritor recente. |
| CNPJ alfanumérico | Suporte parcial em conta e J52 de boleto convencional para BB, Caixa, Itaú, Bradesco, Santander, Sicoob e Sicredi nos perfis atuais; inclui Pix do perfil atual Sicredi nos campos revisados. O J53 de Bradesco e Sicoob também aceita o formato; outros fluxos J53, tributos e QR Pix não foram integralmente auditados. Cabeçalhos compartilhados podem permitir CNPJ de origem alfanumérico em modalidades ainda não verificadas. Há identificação rigorosa opcional para alguns retornos; ela não compara a remessa nem valida dígitos verificadores. A homologação bancária permanece pendente. Consulte o README para o escopo e as opções. |
| Segmento W | No BB, o wrapper de informações 1/2 cobre O e N1–N8, com retorno W para conferência. Um adaptador opt-in acrescenta W a O e N simples de inclusão em Bradesco, Caixa, CECRED, Cresol, Safra, HSBC, Santander, Sicoob, Banrisul, Unicred 042, Inter legado 103 e Sicredi legado 082. Os leitores legados de O do Inter e do Sicredi preservam W para conferência; o leitor Caixa aceita W em N em perfil opt-in, sem baixa. A aceitação bancária exige homologação, e os demais retornos e variantes não foram auditados integralmente. |
| Sicredi segmento B | O escritor recente passou a usar zeros em campos que o guia bancário atual reserva em branco. O perfil vigente da biblioteca mantém o guia; a divergência precisa de confirmação da cooperativa. |

## Verificações posteriores

- A comparação das rotas específicas do escritor BB encontrou caminhos Python para A/B/C/J/J52/O e N1–N8. Isso não comprova todas as combinações de campos nem a homologação dos arquivos.
- Para GPS, DARF e DARF Simples, BB, Bradesco, Santander, Caixa, Sicoob e Sicredi oferecem CNPJ alfanumérico do contribuinte em `tax_profile="acbr_compatibility"`. O formato padrão permanece numérico; a aceitação depende de homologação. [Detalhes e limites](../README.md#cnpj-alfanumérico-no-pagfor)
- A revisão dos cancelamentos não encontrou instrução CNAB de exclusão no [guia Sicoob](https://www.sicoob.com.br/documents/20128/1635942/Guia%2Bde%2Bimportacao%2Bde%2Barquivos%2BCNAB%2B240.pdf/1c857be9-c3a0-64bd-a023-604533f9bf68?download=true&t=1745426919012&version=1.0#page=41) nem na [cópia do manual Inter v1.20](https://pt.scribd.com/document/900333115/Manual-CNAB240-Pagamentos). Isso não prova que o serviço seja impossível; é necessário o leiaute aplicável ao convênio para implementá-lo.
- A captura DDA de Sicredi e Sicoob tem leitura estrutural G/H conforme o ACBr, ainda sem envelope bancário real confirmado. A captura do BB cobre apenas o perfil histórico. [Sicredi](pagfor-sicredi-captura-dda-acbr.md) · [Sicoob](pagfor-sicoob-dda-acbr.md)

As operações e detalhes não examinados não devem ser considerados concluídos por ausência de divergências nesta lista. A comparação de fontes também não substitui homologação com arquivos aceitos pelos bancos. Não há denominador auditado suficiente para informar um percentual global confiável.
