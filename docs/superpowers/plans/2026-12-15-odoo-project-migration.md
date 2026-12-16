# Odoo Project Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Criar no Odoo o quadro operacional completo da conversão ACBr, com o histórico publicado atualizado até `origin/master`.

**Architecture:** O projeto possui 20 cartões-pai vindos das issues do GitHub Project. As entregas-filhas são extraídas de commits funcionais posteriores a `ab724db`, classificados pelo banco/capacidade-pai e ligados aos commits públicos. As tags nativas guardam classificação e as etapas guardam o estado operacional.

**Tech Stack:** Odoo 19 JSON-2, cliente seguro local `~/.codex/skills/odoo-projetos/scripts/odoo.ps1`, Git.

**Spec:** `docs/superpowers/specs/2026-12-15-odoo-project-migration-design.md`

## Global Constraints

- Usar a chave Windows protegida pelo cliente Odoo; nunca expor, copiar ou solicitar o segredo.
- Consultar registros existentes, incluindo arquivados, antes de criar.
- Não alterar GitHub, tarefas externas, permissões, prazos ou responsáveis.
- Excluir commits `docs`, `test`, `chore` e refatorações sem comportamento da lista de entregas-filhas.
- Ler de volta o Odoo após cada gravação; não repetir uma gravação de resultado incerto.

## Review Focus

- Reexecução: uma URL de issue ou hash de commit nunca pode gerar dois cartões.
- Classificação: toda entrega-filho deve ter pai, área PagFor/Transversal e três tags válidas.
- Estado: #2 e #14 somente no Backlog; itens publicados somente em Concluído.
- Escopo: documentos e testes devem ficar como evidência dentro da entrega, não como tarefas independentes.
- Segurança: a execução deve usar apenas o arquivo de chave protegido no perfil Windows padrão.

---

### Task 1: Consolidar fonte e matriz de rastreabilidade

**Files:**
- Read: `README.md`
- Read: `docs/pagfor-cobertura.md`
- Read: histórico Git `ab724db..origin/master`
- Create: `.superpowers/sdd/2026-12-15-odoo-project-migration/delivery-matrix.json`

**Interfaces:**
- Produces: 20 pais e uma lista deduplicada de entregas funcionais `{parent_issue, subject, commit_sha, area, tags}`.

- [ ] **Step 1: Capturar as issues #1–#20 e o catálogo local**

Expected: 20 tarefas-pai; #2 e #14 abertas, as demais concluídas.

- [ ] **Step 2: Extrair commits funcionais publicados após `ab724db`**

Manter `feat`, mudanças comportamentais `fix` e títulos funcionais; excluir documentação, testes, chores e refatorações isoladas.

- [ ] **Step 3: Classificar cada entrega pelo pai correto e gravar a matriz local**

Expected: cada linha tem issue-pai, hash único e URL pública de commit; itens genéricos usam fundação/arquitetura.

### Task 2: Criar estrutura exclusiva do Odoo

**Files:**
- Create: Odoo `project.project`, `project.task.type` e `project.tags`

**Interfaces:**
- Consumes: matriz da Task 1.
- Produces: `project_id`, mapas de tags e etapas.

- [ ] **Step 1: Procurar projeto, etapas e tags existentes com `active_test=false`**

Expected: nenhum projeto ACBr existente.

- [ ] **Step 2: Criar o projeto e as nove etapas exclusivas**

Etapas: Backlog, Em análise, Em desenvolvimento, Em revisão, Aguardando homologação, Aguardando correção, Aguardando reteste, Homologado e Concluído. Vincular cada etapa apenas ao projeto novo.

- [ ] **Step 3: Criar as nove tags nativas de Grupo, Natureza e Área**

Expected: projeto, nove etapas e nove tags retornam em leitura de confirmação.

### Task 3: Migrar pais e entregas-filhas

**Files:**
- Create: Odoo `project.task` pais e subtarefas

**Interfaces:**
- Consumes: matriz, `project_id`, mapas de etapas e tags.
- Produces: hierarquia Odoo com rastreabilidade para GitHub.

- [ ] **Step 1: Criar ou localizar as 20 tarefas-pai pelo link da issue**

As descrições contêm contexto, classificação, URL da issue e URL do Project. #2 e #14 usam Backlog; as demais usam Concluído.

- [ ] **Step 2: Criar ou localizar as subtarefas por hash de commit**

Cada descrição contém título da entrega, URL do commit, URL da issue-pai e evidências locais relevantes. Usar `parent_id`, área e tags nativas.

- [ ] **Step 3: Ler todos os cartões do projeto para conferir pai, etapa e tags**

Expected: 20 pais e exatamente uma subtarefa para cada hash presente na matriz.

### Task 4: Atualizar a operação e validar

**Files:**
- Modify: `docs/traceability.md`
- Modify: `README.md`

**Interfaces:**
- Consumes: link e contagens verificadas do Odoo.
- Produces: documentação que aponta Odoo como quadro operacional e GitHub como evidência.

- [ ] **Step 1: Validar contagens, etapas, pais e hashes únicos por leitura no Odoo**

Expected: nenhum cartão sem pai, link ou classificação; Backlog contém somente #2 e #14.

- [ ] **Step 2: Atualizar documentação com o link Odoo verificado e a regra pai/subtarefa**

- [ ] **Step 3: Executar `git diff --check` e `python -m pytest`**

Expected: diff sem whitespace e suíte Python verde.

- [ ] **Step 4: Commitar somente a documentação da migração**

Expected: alterações preexistentes de outros trabalhos permanecem fora do commit.
