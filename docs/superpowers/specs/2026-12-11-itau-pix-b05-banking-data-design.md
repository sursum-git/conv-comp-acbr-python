# Itaú SISPAG — Pix por dados bancários do ACBr

## Intenção

Converter o caminho tcpDadosBancarios do ACBrPagFor para o adaptador Itaú sem alterar a remessa Pix por chave já disponível.

## Evidência e decisão

O escritor Delphi TArquivoW_Itau.GeraSegmentoA grava banco, agência/conta, câmara 009 e IDTipoTransfencia em A.113–114. Quando PixTipoChave é tcpDadosBancarios, GeraSegmentoB grava o código 05, inscrição, PixTXID, mensagem e chave em branco. A fonte é a revisão ACBr 2784a56 adotada pela matriz do projeto.

O manual público SISPAG v085 documenta A.113–114 como 01 (corrente), PG (pagamento), 03 (poupança) e 04 (chave), e B.15–16 como 01–04. A tabela pública de B mostra B.33–62 em branco, enquanto a nota 38 trata o TXID como opcional; nenhuma delas documenta B05. Portanto, B05 deve ser exposto como conversão do ACBr, nunca como confirmação de aceite do SISPAG público.

## Contrato desta entrega

- PixTransferPayment com pix_key=None seleciona o perfil ACBr B05 somente quando o favorecido for Beneficiary com conta e account_type="01".
- A saída preserva o arquivo e lote atuais: 081, C/20/45/040, câmara 009, banco/agência/conta do favorecido, ISPB zerado e tipo de transferência 01 em A.113–114.
- B repete o mesmo sequencial lógico de A, começa com B05, traz CPF/CNPJ em B.18–32, TXID opcional em B.33–62, mensagem opcional em B.63–127, deixa B.128–227 e o final em branco.
- TXID usa até 30 caracteres e mensagem até 65, com a validação textual reutilizável já aplicada aos campos Pix. Esta escolha reproduz o escritor ACBr; a documentação deve registrar a divergência do manual SISPAG público.
- ispb é rejeitado, pois a fonte e o manual não confirmam essa rota para Pix por dados bancários.
- Conta sem tipo, PG/02, 03, banco 000, favorecido sem conta ou qualquer pix_key não nula não pertencem a esse caminho. Os dois últimos casos mantêm, respectivamente, o erro e o fluxo Pix por chave já existentes.

## Reaproveitamento

- Reutilizar _account_fields, _pix_registration, _transfer_txid_message_fields, _record, _finish_transfer_file e a montagem atual de A/B.
- Encapsular somente a seleção/validação de dados bancários do Itaú; não copiar o leiaute B05 de Santander, Bradesco ou Sicredi, pois o Itaú repete o sequencial de A em B.

## Fora de escopo

- Conta de pagamento, poupança, ISPB, segmento C, retorno da forma 45, alteração de versões 081/040, transmissão e homologação bancária.
- Modificar os bytes, a validação ou os testes de Pix por chave (01–04).

## Critérios de aceite

- Um lote B05 de conta corrente tem A/B de 240 posições, posições A e B acima, total e trailer corretos.
- TXID ausente e presente seguem o contrato ACBr; mensagem e inscrição CPF/CNPJ são preservadas.
- Casos inválidos abortam o arquivo inteiro e apontam a referência do segundo pagamento.
- A regressão Pix por chave e toda a suíte continuam verdes.
- README e matriz de cobertura distinguem a conversão ACBr da homologação do SISPAG.
