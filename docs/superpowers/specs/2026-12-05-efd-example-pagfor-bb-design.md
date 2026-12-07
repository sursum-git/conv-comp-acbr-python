# Exemplo EFD e ACBrPagFor Banco do Brasil — Desenho

## Intenção

Disponibilizar um programa executável que demonstre o uso real da EFD ICMS/IPI e iniciar a conversão do ACBrPagFor para Python. O primeiro layout de pagamento será o CNAB 240 do Banco do Brasil, voltado a pagamentos de fornecedores por crédito em conta.

## Objetivos

- Criar `examples/generate_efd_full.py`, executável sem Odoo e sem dados de teste, que construa uma `EfdInput`, gere a escrituração e grave `efd_icms_ipi.txt`.
- Criar o pacote público `pagfor` com modelos imutáveis para empresa, conta, favorecido, pagamento e remessa.
- Gerar remessa Banco do Brasil CNAB 240 com registros de arquivo `0` e `9`, registros de lote `1` e `5` e Segmento `A`.
- Produzir bytes determinísticos em ASCII, sem acentos e em maiúsculas, em linhas de 240 posições com CRLF e totais coerentes.
- Validar campos necessários e retornar diagnósticos antes de devolver conteúdo.
- Cobrir o gerador por testes de largura, posição, totais, validação e saída determinística.

## Não objetivos

- Não integrar Odoo nem acessar banco, API bancária, FTP/SFTP ou certificados.
- Não ler arquivo de retorno nesta etapa.
- Não cobrir boletos (Segmento J), tributos (Segmentos N/O), PIX, descontos, segmentos opcionais B/C, nem outros bancos.
- Não assumir agência, conta, convênio, sequência ou data: todos serão fornecidos pelo chamador.
- Não substituir nem reproduzir ACBrLib existentes.

## Abordagens consideradas

1. Gerador exclusivo do Banco do Brasil: é menor, mas exige duplicar modelos e regras ao incluir outro banco.
2. Núcleo de pagamentos agnóstico com adaptador Banco do Brasil: escolhido. Centraliza domínio, validação e resultado; cada banco implementa somente seu layout.
3. CNAB 240 genérico: descartado, pois posições, versões e validações são específicas de cada banco.

## Arquitetura escolhida

`src/pagfor/models.py` conterá dataclasses do domínio normalizado. `src/pagfor/diagnostics.py` exporá `Diagnostic` e `GenerationResult`. `src/pagfor/banco_do_brasil.py` será o adaptador inicial e `PagForGenerator.generate(remittance)` retornará o resultado em memória.

O adaptador usará o layout observado em `PagFor.BancodoBrasil.GravarTxtRemessa.pas` do ACBr: código bancário 001, versão de arquivo 003, registros 0/1/A/5/9, 240 caracteres por linha. O primeiro segmento suportado será A, para crédito em conta do favorecido. Valores monetários serão `Decimal` e datas serão `date`/`datetime`, sem uso de relógio implícito.

Cada remessa conterá um único lote de serviço 20 (pagamentos). O favorecido poderá possuir conta em qualquer banco: banco destino, agência, conta, câmara, modalidade de transferência (TED/DOC) e código TED/DOC serão campos explícitos do pagamento. O gerador validará presença e tamanho dos dados, mas não inferirá códigos bancários nem a modalidade.

O exemplo EFD continuará usando apenas a API pública de `efd_fiscal`; após verificar que `GenerationResult.errors` está vazio, gravará os bytes em `efd_icms_ipi.txt` na pasta atual.

## Contrato público proposto

```python
result = PagForGenerator().generate(
    PaymentRemittance(
        company=Company(...),
        sequence=1,
        generated_at=datetime(...),
        payments=(AccountPayment(...),),
        test_mode=False,
    )
)

if result.errors:
    raise ValueError(result.errors)
Path("pagamentos.rem").write_bytes(result.content)
```

`content` será `None` quando houver erros. A remessa não fará cálculos de tributos ou regras de negócio do Odoo: receberá pagamentos já autorizados e normalizados.

## Critérios de aceite

- O exemplo EFD roda com `python examples/generate_efd_full.py` e escreve um TXT válido para inspeção.
- Uma remessa com um pagamento Banco do Brasil gera exatamente cinco linhas de 240 caracteres: 0, 1, A, 5 e 9.
- Os contadores dos trailers refletem a quantidade de registros, lotes e valor do lote.
- Campos obrigatórios ausentes, identificadores inválidos e valores não positivos retornam diagnósticos, sem conteúdo parcial.
- Um pagamento a favorecido de outro banco preserva banco destino, câmara e códigos TED/DOC nas posições do Segmento A.
- Testes não dependem da data/hora atual nem de conectividade.

## Decisões do implementador

- Usar somente biblioteca padrão do Python.
- Codificar o arquivo como ASCII, removendo acentos e convertendo campos alfanuméricos a maiúsculas.
- Suportar um único lote de serviço 20 por remessa nesta primeira versão.
- Criar fixtures de referência a partir das posições publicadas nos fontes do ACBr, sem reutilizar código Delphi.
- O retorno bancário e os segmentos adicionais serão incrementos posteriores do mesmo pacote.
