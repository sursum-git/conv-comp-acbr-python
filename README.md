# Componentes fiscais

Pacote Python 3.12 ou superior para gerar arquivos de EFD ICMS/IPI e remessas de pagamento PagFor.

- `efd_fiscal` gera o TXT da EFD ICMS/IPI. O exemplo inclui documentos de entrada e saída, apuração e inventário.
- `pagfor` gera remessas CNAB 240 no leiaute do Banco do Brasil, com um único lote por arquivo. O lote pode conter pagamentos por crédito em conta (Segmento A) ou boletos convencionais de outros bancos (serviço 98, forma 31, Segmentos J e J52).

O J52 convencional identifica o pagador e o beneficiário. PIX de boleto com QR Code via J52 e pagamento de tributos pelos segmentos N ficam para versões futuras.

## Executar os exemplos

Na raiz do repositório, execute os comandos para o seu terminal.

**PowerShell**

```powershell
$env:PYTHONPATH = 'src'
python examples/generate_efd_full.py
python examples/generate_pagfor_banco_do_brasil.py
python examples/generate_pagfor_boleto_banco_do_brasil.py
```

**Bash**

```bash
export PYTHONPATH=src
python examples/generate_efd_full.py
python examples/generate_pagfor_banco_do_brasil.py
python examples/generate_pagfor_boleto_banco_do_brasil.py
```

Os exemplos usam dados fictícios e gravam `efd_icms_ipi.txt`, `pagamentos_bb.rem` e `boletos_bb.rem`, respectivamente, no diretório atual.

## Validação e homologação

A validação da EFD no PVA está pendente. Importe o arquivo gerado em uma base de testes do PVA e confira os registros, a apuração e o inventário antes de considerar o uso fiscal.

As remessas de exemplo são geradas em modo de teste. A homologação bancária está pendente e deve ser feita com o Banco do Brasil para o convênio que será usado em produção.
