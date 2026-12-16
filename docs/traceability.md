# Rastreabilidade da conversão

O [projeto Conversão ACBr para Python no Odoo](https://157.173.110.195:8443/odoo/project/10) é o quadro operacional das decisões, capacidades e entregas deste repositório. O [Project público no GitHub](https://github.com/users/sursum-git/projects/3) permanece como catálogo público e origem das issues.

Cada issue pública e tarefa-pai é uma unidade de contexto: registra o pedido resumido, limites, decisões, conversa dedicada, commits, push e validação. O chat detalha a discussão; o Odoo e a issue preservam o contexto mínimo para o próximo trabalho.

## Estrutura operacional

- Cada capacidade é uma tarefa-pai, identificada pela issue pública correspondente.
- Cada commit funcional publicado desde o último catálogo é uma subtarefa de entrega, com link direto para o commit e para a capacidade-pai.
- `Concluído` registra código publicado; não representa homologação bancária nem aceite de negócio. Itens ainda planejados ficam em `Backlog`.
- As tags distinguem grupo (`Fundação` ou `Capacidade`), natureza e área (`EFD`, `PagFor` ou `Transversal`).

Na migração de 15 de dezembro de 2026, foram importadas 20 capacidades e 190 entregas vinculadas a 190 commits únicos. A atualização parte do commit de catálogo `ab724db` e alcança `0db250d`.

## Como consultar uma nova demanda

1. Pesquise primeiro no Odoo pela área (`EFD`, `PagFor` ou `Transversal`) e pela capacidade ou banco; abra a tarefa-pai para ver as entregas já publicadas.
2. Use a tarefa-pai existente quando a demanda ampliar o mesmo comportamento e os mesmos contratos públicos; registre a nova entrega como subtarefa.
3. Use a issue pública correspondente para contexto, discussão e evidência pública; abra uma nova capacidade quando introduzir um leiaute, banco, tipo de pagamento ou comportamento independente.
4. Abra ou use uma capacidade de fundação para arquitetura, contratos, testes, fixtures, empacotamento e rastreabilidade compartilhados.
5. Se o encaixe ainda for incerto, crie primeiro uma tarefa de decisão curta.

## Operação no Codex

- Cada atividade recebe um chat dedicado com o título `#<capacidade> — <título>`.
- Antes de implementar, consulte a tarefa-pai e as últimas subtarefas no Odoo; copie para o chat apenas o contexto necessário.
- Ao publicar, crie uma subtarefa de entrega com links para o commit, a issue e a validação. Vincule a conversa pública quando ela estiver disponível; o trabalho não depende desse link.
- Commits usam `Refs #<issue>` quando houver issue pública; o PR ou commit que encerra a capacidade usa `Closes #<issue>`.
- Depois de cada push, registre branch, intervalo de commits, destino remoto e validação na subtarefa de entrega.

## Catálogo inicial

As issues [#1](https://github.com/sursum-git/conv-comp-acbr-python/issues/1) a [#20](https://github.com/sursum-git/conv-comp-acbr-python/issues/20) reconstituem a fundação, EFD, PagFor Banco do Brasil e as remessas bancárias já implementadas. A [#14](https://github.com/sursum-git/conv-comp-acbr-python/issues/14) mantém o plano da NF-e 55, ainda sem implementação.
