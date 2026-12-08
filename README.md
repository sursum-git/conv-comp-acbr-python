# Componentes fiscais

Pacote Python 3.12 ou superior para gerar arquivos de EFD ICMS/IPI e remessas de pagamento PagFor.

- `efd_fiscal` gera o TXT da EFD ICMS/IPI. O exemplo inclui documentos de entrada e saída, apuração e inventário.
- `pagfor` gera remessas CNAB 240 no leiaute do Banco do Brasil, com um único lote por arquivo. O lote pode conter pagamentos por crédito em conta (Segmento A), boletos de outros bancos (serviço 98, forma 31, Segmentos J e J52) ou DARF comum (serviço 98, forma 16, um registro N com complemento N2 por pagamento).

Para incluir dados PIX no J52 de um boleto de outro banco, informe `pix_key` e `pix_txid` juntos no `BoletoPayment`. A chave aceita até 79 caracteres ASCII e o TXID, até 30. Ao omitir os dois campos, a remessa usa o J52 convencional. O escopo PIX se limita à geração da remessa. A integração via API PIX, a geração de QR Code dinâmico e o processamento do arquivo de retorno estão fora do escopo.

O suporte a tributos cobre a geração de remessas para DARF comum em lote exclusivo de DARFs. Informe o código de receita, o CPF ou CNPJ do contribuinte, o período, a referência, as datas de vencimento e pagamento e os valores de principal, multa e juros no `DarfPayment`. O complemento N2 registra `01` para CNPJ ou `02` para CPF. O gerador soma os três valores no detalhe e acumula o total financeiro no trailer do lote. O trailer do arquivo informa as contagens de lotes e registros.

## Executar os exemplos

Na raiz do repositório, execute os comandos para o seu terminal.

**PowerShell**

```powershell
$env:PYTHONPATH = 'src'
python examples/generate_efd_full.py
python examples/generate_pagfor_banco_do_brasil.py
python examples/generate_pagfor_boleto_banco_do_brasil.py
python examples/generate_pagfor_pix_banco_do_brasil.py
python examples/generate_pagfor_darf_banco_do_brasil.py
```

**Bash**

```bash
export PYTHONPATH=src
python examples/generate_efd_full.py
python examples/generate_pagfor_banco_do_brasil.py
python examples/generate_pagfor_boleto_banco_do_brasil.py
python examples/generate_pagfor_pix_banco_do_brasil.py
python examples/generate_pagfor_darf_banco_do_brasil.py
```

Os exemplos usam dados fictícios e gravam `efd_icms_ipi.txt`, `pagamentos_bb.rem`, `boletos_bb.rem`, `pix_bb.rem` e `pagfor_darf_bb.cnab`, respectivamente, no diretório atual. Para escolher o caminho da remessa de DARF, execute `python examples/generate_pagfor_darf_banco_do_brasil.py minha_remessa.cnab`.

## Validação e homologação

A validação da EFD no PVA está pendente. Importe o arquivo gerado em uma base de testes do PVA e confira os registros, a apuração e o inventário antes de considerar o uso fiscal.

As remessas de exemplo são geradas em modo de teste. A homologação bancária está pendente e deve ser feita com o Banco do Brasil para o convênio que será usado em produção. A aceitação de dados PIX no J52 com a forma 31 depende dessa homologação.

A homologação da remessa de DARF comum com o Banco do Brasil é obrigatória antes do uso em produção.
