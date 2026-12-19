# Plano: retorno de folha Sicredi

## Escopo

Novo parser somente para leitura e conciliação manual de retornos
`748/082/C/30/01/042`.

## Etapas

- [x] Conferir o manual oficial, o leitor ACBr e os parsers existentes.
- [x] Definir o perfil separado e a política conservadora de baixa.
- [x] Escrever testes RED para estrutura, A/B/Z, totais e erros.
- [x] Implementar parser, modelos próprios e exportações públicas.
- [x] Atualizar documentação e cobertura.
- [x] Executar testes focados e suíte completa.
- [x] Fazer revisão independente.
- [ ] Commit, merge, push e conferir remoto.

## Critérios de aceite

- Aceita somente arquivo `748/082`, lote `C/30/01/042`.
- Preserva A/B/Z e ocorrências; rejeita ordem, controles e envelopes inválidos.
- Mantém `is_settled=False` até retorno homologado.
- Não muda `parse_sicredi_account_return()` nem o gerador de folha publicado.
