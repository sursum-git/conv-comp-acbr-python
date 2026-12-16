# Migração do Project de conversão para o Odoo

## Intenção

Transferir o acompanhamento operacional da conversão ACBr do GitHub Project
para um projeto nativo do Odoo, já refletindo as entregas publicadas após a
última atualização de rastreabilidade.

## Estrutura aprovada

- Um projeto Odoo: `Conversão ACBr para Python`.
- Vinte tarefas-pai, uma por issue #1–#20 do Project de origem.
- Uma subtarefa por entrega funcional publicada desde o commit de
  rastreabilidade `ab724db`, agrupada sob a capacidade-pai correta.
- Documentação e testes são evidências da entrega, não cartões separados.
- Odoo é o quadro operacional; GitHub conserva issues, commits e fontes
  públicas de evidência.

## Metadados e status

Tarefas usam tags nativas `Grupo:*`, `Natureza:*` e `Área:*`, sem campos
personalizados. As issues #2 e #14 permanecem em Backlog; as demais tarefas
pai e todas as entregas publicadas entram em Concluído. Não há homologação
implícita: Concluído representa código publicado, não aceite bancário.

## Não escopo

- Alterar, excluir ou arquivar qualquer registro no GitHub.
- Criar prazos, responsáveis, atividades, versões ou marcos sem confirmação.
- Criar um cartão para documentação, teste ou refatoração isolada.
- Registrar link público de chat que o Codex não conseguiu gerar.

## Critérios de aceite

1. Um projeto Odoo contém as 20 tarefas-pai e todas as entregas funcionais
   publicadas no intervalo auditado.
2. Cada subtarefa aponta ao commit real e à issue-pai correspondente.
3. As tarefas são filtráveis por Grupo, Natureza e Área.
4. Uma leitura de verificação confirma hierarquia, ausência de duplicidade e
   contagens por etapa.
