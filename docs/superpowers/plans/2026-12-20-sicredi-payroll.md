# Plano: folha salarial Sicredi

## Escopo aprovado

Remessa de inclusão e cancelamento de folha Sicredi. O retorno será a próxima
entrega independente.

## Etapas

- [x] Confirmar o perfil no manual oficial e no fonte ACBr.
- [x] Registrar o desenho, limites e ressalvas de homologação.
- [x] Escrever testes posicionais RED para inclusão, cancelamento e erros.
- [x] Implementar o serializador dedicado, sem alterar `generate()` legado.
- [x] Atualizar exemplo, README e matriz de cobertura.
- [x] Executar testes direcionados e a suíte completa.
- [x] Fazer revisão independente.
- [x] Commit, merge em `master`, push e conferir remoto.

## Critérios de aceite

- Envelope `748/082/C/30/01/042` e CRLF.
- A+B por empregado, sequência física correta e totais/trailers corretos.
- Restrição a CPF e conta interna Sicredi de folha.
- Cancelamento muda somente A.15–17 de `000` para `999`.
- Saída legada de `SicrediPagForGenerator.generate()` permanece inalterada.
