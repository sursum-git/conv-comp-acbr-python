# Banrisul: retorno de tributos federais

## Objetivo

Ler retornos BanriPag CNAB 240 de GPS, DARF normal e DARF Simples, para
conferência manual no integrador Python.

## Escopo

- arquivo BanriPag `041`, versão de arquivo `107`;
- lote `C/22`, formas `17` (GPS/N1), `16` (DARF/N2) e `18` (DARF Simples/N3),
  versão de lote `012`;
- registro físico `N` e complementos opcionais `W` e `Z`;
- dados da guia, referências, valores, ocorrências e autenticação disponíveis
  ao chamador;
- decodificador comum dos campos N1/N2/N3, reutilizado também pelos leitores
  Sicoob e Sicredi que usam as mesmas posições.

## Fora de escopo

- baixa automática, mesmo com ocorrência `00`;
- manutenção/cancelamento e reconciliação com títulos do integrador;
- aceitar lote de fornecedores `C/20` ou outras formas tributárias;
- inferir o significado de ocorrências fora de `00`.

## Regras confirmadas

N1, N2 e N3 são variações do campo complementar do único registro físico N,
nas posições 111--230. Os campos comuns incluem seu número (18--37), nosso
número (38--57), contribuinte (58--87), data (88--95), valor (96--110) e
ocorrências (231--240). O Z é opcional e carrega autenticação/rastreabilidade.

O leitor deve preservar os complementos W e Z, inclusive ocorrências, e
manter cada pagamento com `is_settled=False`. O integrador decide qualquer
baixa após homologar o convênio e correlacionar o seu número.

Fontes: [manual BanriPag CNAB 240](https://www.banrisul.com.br/bob/data/Contas_a_Pagar_BanriPag_-_Layout_FEBRABAN_CNAB_240_versao_29012025.pdf?cache=56),
[página BanriPag](https://www.banrisul.com.br/bob/site/link/banripag.html) e
[leitor CNAB 240 do ACBr](https://github.com/frones/ACBr/blob/master/Fontes/ACBrPagFor/Base/Provider/CNAB240.LerTxtRetorno.pas).

## Decisões

- A API será `parse_banrisul_tax_return(content: bytes)`; não terá parâmetros
  de produção ou baixa para evitar uma falsa impressão de liquidação segura.
- O agrupamento físico será `N`, zero ou mais `W`, e no máximo um `Z`, na
  ordem do arquivo. Estruturas fora dessa ordem serão rejeitadas.
- O arquivo reutilizará a validação estrutural BanriPag já existente, mas
  validará lote tributário com regra própria `C/22/*/012`.
- O parser retornará valores mesmo quando totais ou ocorrências exigirem
  conferência; ele não transforma inconsistências em confirmação financeira.
- A leitura posicional federal será centralizada em `_tax_return.py`, sem
  alterar as classes públicas dos retornos Sicoob e Sicredi.

## Risco aceito

O manual público é de 29/01/2025. Antes de usar o retorno para qualquer ação
financeira, validar amostras reais do convênio BanriPag; esta entrega limita-se
propositalmente à leitura segura para conferência.
