# Itaú: CNPJ alfanumérico em GPS e DARF

Para enviar CNPJ alfanumérico do contribuinte em GPS, DARF ou DARF Simples, use `ItauPagForGenerator().generate(remessa, tax_profile="acbr_compatibility")`. A opção também é aceita por `generate_batches`. O campo tem 14 posições: letras maiúsculas ASCII ou números nas 12 primeiras e dígitos nas duas últimas; a biblioteca não verifica os dígitos verificadores.

O perfil padrão continua numérico. Para os mesmos dados numéricos, os bytes não mudam ao selecionar a opção. Na GPS, o código de receita deve admitir CNPJ; outros identificadores continuam numéricos. Na DARF e na DARF Simples, o CPF numérico continua alinhado à esquerda conforme SISPAG. Nos segmentos B opcionais dessas três guias, o CNPJ também pode ter letras. O perfil não amplia GARE, DARJ ou guias veiculares.

A manutenção `ItauScheduleInstruction` identifica o agendamento pelo Nosso Número retornado pelo banco e não envia o documento do contribuinte. O leitor tributário preserva o identificador alfanumérico para conferência, sem habilitar baixa automática com ele. A aceitação e o retorno dependem de homologação com o Itaú.

O [escritor Itaú do ACBr](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas#L603-L721) grava o campo do contribuinte em 14 posições `tcStrCNPJ` nos segmentos N1–N3, assim como no [segmento B](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Bancos/PagFor.Itau.GravarTxtRemessa.pas#L415-L420). Isso comprova a representação estrutural no ACBr, não a aceitação pelo convênio. [Testes](../tests/test_pagfor_itau_federal_cnpj_alpha.py)
