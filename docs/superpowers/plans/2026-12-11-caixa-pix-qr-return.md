# Plano — retorno Pix QR dinâmico Caixa

**Objetivo:** concluir a leitura de retorno da forma Caixa 47 sem ampliar a
autorização de baixa.

## Task 1 — Parser, modelos e testes

Arquivos:

- Modificar: `src/pagfor/caixa_boleto_return.py`
- Modificar: `src/pagfor/__init__.py`
- Modificar: `tests/test_pagfor_caixa_boleto_return.py`

Passos:

1. Escrever primeiro testes RED de arquivo/lote 47 com marcador PIX, J52 Pix
   obrigatório após J, Z opcional, offsets e invariante `is_settled=False`
   mesmo em produção; cobrir `00` como efetivado e `BD` como acatamento.
2. Adicionar o modelo Pix, a exportação pública e a leitura específica de J52.
3. Estender o batch de boletos para 47 apenas quando o cabeçalho trouxer PIX;
   manter 30/31 e suas condições de liquidação inalterados.
4. Cobrir rejeições estruturais e de marcador/perfil, e regressão de baixa das
   formas 30/31.
5. Rodar o arquivo de testes Caixa e a suíte completa com warnings como erro.

Critérios de aceite:

- O conteúdo J52 Pix é acessível no modelo público sem ser confundido com o
  J52 convencional.
- A forma 47 exige J52 Pix, é lida para conferência, mas nunca liquidada
  automaticamente.
- Arquivos incompatíveis falham cedo; dados de negócio estranhos permanecem
  disponíveis para auditoria quando a estrutura é válida.
- Não há alteração comportamental em retorno convencional 30/31.

## Task 2 — Documentação de cobertura

Arquivos:

- Modificar: `README.md`
- Modificar: `docs/pagfor-cobertura.md`

Passos:

1. Registrar retorno Caixa 47 como leitura/conferência, com J52 Pix obrigatório,
   Z opcional e baixa automática explicitamente pendente de homologação.
2. Distinguir o retorno J52 Pix do J52 convencional, `00` efetivado de `BD`
   acatamento e referenciar o manual.
3. Não prometer EndToEndId ou conciliação automática inexistentes.
