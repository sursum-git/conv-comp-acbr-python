# Retorno J99: recortes do ACBr

Os leitores de boleto que compartilham o leitor-base expõem `payment.j99s` em
adição aos complementos brutos já existentes. Cada item mantém o registro
completo e os recortes textuais lidos pelo ACBr: movimento (16–17), autenticação
(20–29), documento (30–54), data (55–62) e protocolo (39–108).

No leitor Delphi, o recorte de protocolo se sobrepõe aos de documento e data.
Esses campos são apenas uma representação estrutural da fonte; não comprovam o
leiaute usado por cada banco. A data não é interpretada e a presença do J99 não
determina liquidação: `is_settled` permanece `False`. Confirme as posições com o
banco e homologue o retorno antes de usá-lo para conciliação.

[Leitor-base ACBr, J99](https://github.com/joaoduarte19/ACBr/blob/d0cf914c5042a9e155663ed92b38fa7f9d2ba1d9/Fontes/ACBrPagFor/Base/Provider/CNAB240.LerTxtRetorno.pas#L1006-L1028)
