# Componentes fiscais

Pacote Python 3.12 ou superior para gerar arquivos de EFD ICMS/IPI e remessas de pagamento PagFor.

- `efd_fiscal` gera o TXT da EFD ICMS/IPI. O exemplo inclui documentos de entrada e saída, apuração e inventário.
- `pagfor` gera remessas CNAB 240 no leiaute do Banco do Brasil, com um único lote por arquivo. O lote pode conter pagamentos por crédito em conta (Segmento A) ou boletos de outros bancos (serviço 98, forma 31, Segmentos J e J52).

Para incluir dados PIX no J52 de um boleto de outro banco, informe `pix_key` e `pix_txid` juntos no `BoletoPayment`. A chave aceita até 79 caracteres ASCII e o TXID, até 30. Ao omitir os dois campos, a remessa usa o J52 convencional. O escopo PIX se limita à geração da remessa. A integração via API PIX, a geração de QR Code dinâmico e o processamento do arquivo de retorno estão fora do escopo. O pagamento de tributos pelos segmentos N fica para versões futuras.

## Executar os exemplos

Na raiz do repositório, execute os comandos para o seu terminal.

**PowerShell**

```powershell
$env:PYTHONPATH = 'src'
python examples/generate_efd_full.py
python examples/generate_pagfor_banco_do_brasil.py
python examples/generate_pagfor_boleto_banco_do_brasil.py
python examples/generate_pagfor_pix_banco_do_brasil.py
```

**Bash**

```bash
export PYTHONPATH=src
python examples/generate_efd_full.py
python examples/generate_pagfor_banco_do_brasil.py
python examples/generate_pagfor_boleto_banco_do_brasil.py
python examples/generate_pagfor_pix_banco_do_brasil.py
```

Os exemplos usam dados fictícios e gravam `efd_icms_ipi.txt`, `pagamentos_bb.rem`, `boletos_bb.rem` e `pix_bb.rem`, respectivamente, no diretório atual.

## Validação e homologação

A validação da EFD no PVA está pendente. Importe o arquivo gerado em uma base de testes do PVA e confira os registros, a apuração e o inventário antes de considerar o uso fiscal.

As remessas de exemplo são geradas em modo de teste. A homologação bancária está pendente e deve ser feita com o Banco do Brasil para o convênio que será usado em produção. A aceitação de dados PIX no J52 com a forma 31 depende dessa homologação.
