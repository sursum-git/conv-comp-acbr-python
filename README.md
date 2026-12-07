# Componentes fiscais

Pacote Python 3.12 ou superior para gerar arquivos de EFD ICMS/IPI e remessas de pagamento PagFor.

- `efd_fiscal` gera o TXT da EFD ICMS/IPI. O exemplo inclui documentos de entrada e saída, apuração e inventário.
- `pagfor` gera remessas CNAB 240 exclusivamente no leiaute do Banco do Brasil, com um lote de pagamentos por crédito em conta pelo Segmento A.

## Executar os exemplos

Na raiz do repositório, execute os comandos para o seu terminal.

**PowerShell**

```powershell
$env:PYTHONPATH = 'src'
python examples/generate_efd_full.py
python examples/generate_pagfor_banco_do_brasil.py
```

**Bash**

```bash
export PYTHONPATH=src
python examples/generate_efd_full.py
python examples/generate_pagfor_banco_do_brasil.py
```

Os exemplos usam dados fictícios e gravam `efd_icms_ipi.txt` e `pagamentos_bb.rem`, respectivamente, no diretório atual.

## Validação e homologação

A validação da EFD no PVA está pendente. Importe o arquivo gerado em uma base de testes do PVA e confira os registros, a apuração e o inventário antes de considerar o uso fiscal.

A remessa de exemplo é gerada em modo de teste. A homologação bancária está pendente e deve ser feita com o Banco do Brasil para o convênio que será usado em produção.
