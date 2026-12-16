# Ledger — migração do Project para o Odoo

Plano: `docs/superpowers/plans/2026-12-15-odoo-project-migration.md`

Ruling: os utilitários de workspace não podem criar `.superpowers` neste host (`Bash/E_ACCESSDENIED` e acesso negado) — este ledger versionado substitui o arquivo git-ignorado — custo se errado: o histórico operacional ficará no commit de documentação em vez de artefato temporário.

Pre-flight: Task 1 produz a matriz consumida pelas Tasks 2 e 3; Task 2 produz IDs Odoo consumidos pela Task 3; Task 3 produz link e contagens consumidos pela Task 4.

Task 2: Ruling: `project.tags/search_read` retorna HTTP 500 `builtins.ValueError` para domínios vazio e não vazio, enquanto `fields_get` funciona e o projeto novo confirma `tag_ids={}` — criar as tags nominadas e verificar a associação por leitura do projeto — custo se errado: uma tag global preexistente com o mesmo nome pode ser duplicada.

Task 1: concluída. O intervalo `ab724db..0db250d` contém 325 commits; o filtro de entregas funcionais encontrou 190 commits. A primeira entrega havia sido criada separadamente e as 189 restantes foram importadas em lotes.

Task 2: concluída. Projeto Odoo `10`, nove estágios exclusivos e nove tags foram criados. `Concluído` significa código publicado e não homologação ou aceite.

Task 3: concluída. Foram criadas 20 tarefas-pai (capacidades) e 190 subtarefas de entrega. A validação remota retornou 210 tarefas, 208 concluídas, 2 em backlog, 190 links de commit únicos e nenhuma tag inválida.

Task 4: concluída. README e guia de rastreabilidade apontam o Odoo como quadro operacional e o GitHub como catálogo público. As tentativas de consulta com domínio simples falharam porque o PowerShell achatava a lista do domínio; o comando correto preserva a lista aninhada com `,[object[]]@(...)`.
