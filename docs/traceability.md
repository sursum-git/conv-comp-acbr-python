# Rastreabilidade da conversão

O [Project Conversão ACBr para Python](https://github.com/users/sursum-git/projects/3) é o índice das decisões, capacidades e entregas deste repositório.

Cada issue é a unidade de contexto: ela registra o pedido resumido, limites, decisões, conversa dedicada, commits, push e validação. O chat detalha a discussão; a issue preserva o contexto mínimo para o próximo trabalho.

## Como consultar uma nova demanda

1. Pesquise no Project e nas issues pela área (`EFD`, `PagFor` ou `Transversal`) e pela capacidade ou banco.
2. Use a issue existente quando a demanda ampliar o mesmo comportamento e os mesmos contratos públicos.
3. Abra uma issue de capacidade quando introduzir um novo leiaute, banco, tipo de pagamento ou comportamento independente.
4. Abra ou use uma issue de fundação para arquitetura, contratos, testes, fixtures, empacotamento e rastreabilidade compartilhados.
5. Se o encaixe ainda for incerto, abra uma issue de decisão curta antes de implementar.

## Operação no Codex

- Cada atividade recebe um chat dedicado com o título `#<issue> — <título>`.
- A primeira mensagem do chat resume o contexto que será registrado na issue; o link público do chat também é adicionado à issue.
- Commits usam `Refs #<issue>`; o PR ou commit que encerra a entrega usa `Closes #<issue>`.
- Depois de cada push, registre um comentário na issue com branch, intervalo de commits e destino remoto.
- Ao terminar, atualize a issue com a validação executada e o resultado.

## Catálogo inicial

As issues [#1](https://github.com/sursum-git/conv-comp-acbr-python/issues/1) a [#20](https://github.com/sursum-git/conv-comp-acbr-python/issues/20) reconstituem a fundação, EFD, PagFor Banco do Brasil e as remessas bancárias já implementadas. A [#14](https://github.com/sursum-git/conv-comp-acbr-python/issues/14) mantém o plano da NF-e 55, ainda sem implementação.
