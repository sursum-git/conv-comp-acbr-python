# Safra Payroll Return Implementation Plan

**Goal:** Implementar a leitura do retorno de folha Safra Produto 590 para
conferência e baixa estritamente condicionada.

**Architecture:** Criar parser dedicado para `422/103/C/30/01/046`. Ele
reaproveita campos comuns de A e Z, mas modela B de folha separadamente. O
leitor Safra de fornecedores continua limitado a `C/20/000`.

**Spec:** `docs/superpowers/specs/2026-12-20-safra-payroll-return-design.md`

## Constraints

- Aceitar somente A+B e A+B+Z, em sequência física.
- Expor matrícula, e-mail e celular de B sem reutilizar a semântica de B de fornecedor.
- Exigir envelope, contagens, identidade, trailers e reservas do Produto 590.
- Baixar apenas com produção, `00`, Z válido, valores/datas/totais conciliados.
- Executar testes com `-p no:cacheprovider`.

### Task 1: Contrato vermelho

- [x] Criar fixtures posicionais e testes para confirmação, liquidação e B de folha.
- [x] Cobrir rejeições de envelope, A/B/Z, sequências, trailers, identidade e retorno de fornecedor.
- [x] Rodar o recorte vermelho.

### Task 2: Parser dedicado

- [x] Criar tipos, parser e exportação pública.
- [x] Implementar validações e regra conservadora de `is_settled`.
- [x] Rodar recorte verde com Safra fornecedor e folha.

### Task 3: Documentação e publicação

- [x] Atualizar README e matriz de cobertura com limites de homologação.
- [x] Rodar suíte completa e revisão independente.
- [x] Integrar, publicar e confirmar `master` remoto.
