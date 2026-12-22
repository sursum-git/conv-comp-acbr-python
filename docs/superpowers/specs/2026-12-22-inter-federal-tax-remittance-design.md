# Remessa tributária federal Inter — desenho técnico

## Objetivo

Permitir que `InterPagForGenerator` gere guias federais GPS, DARF e DARF Simples no perfil CNAB 240 herdado pelo ACBr, para que a remessa `077/103/C/22` tenha a contrapartida do retorno tributário já disponível.

## Interface pública

```python
pagfor.InterPagForGenerator().generate(
    remittance,
    tax_profile="acbr_compatibility",
)
```

O parâmetro é opt-in. Sem ele, as rotas atuais de fornecedor, boleto, concessionária e Pix permanecem byte a byte inalteradas.

## Leiaute e escopo

O perfil emite somente:

- banco `077`, arquivo versão `103`, lote versão `000`;
- compromisso `C/22`;
- GPS N1, forma `17`;
- DARF N2, forma `16`;
- DARF Simples N3, forma `18`.

Os registros N, cabeçalhos e trailers reutilizam o serializador federal compartilhado. A forma é homogênea por lote, os totais são em centavos e cada linha permanece com 240 bytes.

## Validações e limites

- `tax_profile` aceita somente `"acbr_compatibility"` quando informado.
- O lote aceita de 1 a 99.999 guias do mesmo tipo federal.
- DDA, Pix, pagamentos em conta, boletos, concessionárias e N5/N6/N7 são rejeitados antes de gerar conteúdo.
- `dda=True` é rejeitado para o perfil tributário.
- A validação deve permanecer atômica: uma guia posterior inválida não devolve arquivo parcial.

## Arquitetura

`_SupplierBatch` ganhará um modo explícito de tributos federais ACBr. Ele usa `_require_acbr_federal_tax_payments` e `_acbr_federal_tax_batch_details`, sem alterar o modo tributário amplo já usado por bancos que aceitam N5/N6/N7.

Um helper compartilhado resolve o opt-in e devolve a geração especializada. O adaptador Inter o chama antes de escolher a rota Pix; assim, `tax_profile` não pode acidentalmente produzir o leiaute Pix `107/046`.

## Fora de escopo

- N5 IPVA, N6 DPVAT e N7 licenciamento;
- manutenção, baixa automática e homologação bancária;
- mistura de modalidades no mesmo lote;
- alteração do parser `parse_inter_tax_return`, que continua somente para conferência.

## Evidência e compatibilidade

O adaptador Delphi do Inter herda a geração N1/N2/N3 do provider CNAB240 do ACBr. O retorno Python já restringe o Inter a `077/103/000`, `C/22` e formas `17`, `16` e `18`. O aceite final continua dependente do convênio e de homologação no Banco Inter.
