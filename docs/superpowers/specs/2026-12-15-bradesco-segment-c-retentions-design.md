# Segmento C de retenções Bradesco — desenho

## Intenção

Completar a remessa Multipag Bradesco em conta com o segmento C opcional do CNAB 240. O objetivo é permitir que uma integração informe retenções, ajustes e a conta substituta sem acrescentar campos Bradesco a `AccountPayment` nem tornar Pix, boletos ou manutenção implicitamente compatíveis.

O recurso atende à meta do pacote de converter as operações dos escritores ACBr, mantendo uma API que possa ser reutilizada por outros adaptadores CNAB 240 quando houver evidência de que usam o mesmo perfil.

## Estado atual e evidência

O escritor Bradesco do ACBr na revisão `2784a56` herda `GeraSegmentoC` do escritor CNAB 240 genérico. Ele só sobrescreve os segmentos 0, 1, B, J52 e 5. O C genérico vem após A/B e contém IR, ISS, IOF, deduções, acréscimos, conta substituta, INSS e conta de pagamento creditada.

O retorno Python Bradesco já reconhece esse perfil em `bradesco_account_return.py`; a remessa atual gera apenas A/B para `AccountPayment`.

O fonte ACBr não incrementa o sequencial quando grava C. Isso faz C repetir o número de B. O leitor Multipag já existente, os retornos documentados e a semântica do campo CNAB exigem sequência física crescente. Portanto, o Python usará sequência física para C e registrará a divergência do ACBr; isso é uma correção deliberada de interoperabilidade, não paridade de bytes com esse defeito da revisão fixada. A homologação Bradesco continua obrigatória.

## Escopo

- Adicionar `Cnab240Retention`, um valor de domínio reutilizável para os campos do segmento C genérico.
- Adicionar `BradescoRetentionPayment`, wrapper opt-in de um `AccountPayment` e uma tupla não vazia de retenções.
- Emitir A/B/C para cada wrapper e permitir misturá-lo a `AccountPayment` simples no mesmo lote de conta.
- Usar um serializador privado e parametrizável do C genérico; somente o Bradesco o habilita nesta entrega.
- Validar valores monetários como `Decimal` de centavos, campos textuais de até 20 posições e a conta substituta antes de criar qualquer arquivo.
- Contar C fisicamente nos trailers, mas totalizar somente o valor de A.
- Atualizar exportações, exemplo, README e matriz de cobertura.

## Fora de escopo

- Pix, boleto, tributos, DDA ou manutenção acompanhados de C.
- Ativar automaticamente o C genérico para Banco do Brasil, Itaú ou outros bancos. BB e Itaú possuem formatos próprios.
- Alterar baixa automática do retorno Bradesco.
- Declarar homologação bancária ou corrigir a fonte Delphi upstream.

## Abordagens consideradas

1. Acrescentar campos de retenção a `AccountPayment`. Rejeitada: outros bancos poderiam ignorar silenciosamente dados fiscais e o tipo base perderia seu contrato simples.
2. Criar um tipo público distinto por banco, com serialização copiada. Rejeitada: atende Bradesco, mas duplica um leiaute genérico que outros adaptadores podem reutilizar.
3. Usar um valor genérico de retenção, um wrapper Bradesco e um serializador privado comum. Escolhida: expõe somente a operação confirmada no Bradesco e concentra as posições CNAB compartilháveis em uma unidade testável.

## Contrato público

```python
@dataclass(frozen=True, slots=True)
class Cnab240Retention:
    income_tax: Decimal = Decimal("0")
    service_tax: Decimal = Decimal("0")
    financial_operations_tax: Decimal = Decimal("0")
    other_deductions: Decimal = Decimal("0")
    other_additions: Decimal = Decimal("0")
    substitute_account: BankAccount | None = None
    social_security: Decimal = Decimal("0")
    payment_account: str = ""

@dataclass(frozen=True, slots=True)
class BradescoRetentionPayment:
    payment: AccountPayment
    retentions: tuple[Cnab240Retention, ...]
```

`retentions` deve ser uma tupla não vazia. Cada elemento resulta em um C após o B do mesmo pagamento. `substitute_account=None` reproduz a conta vazia do ACBr: agência e conta numéricas zeradas, dígitos em branco. O `bank_code` de uma `BankAccount` substituta não é serializado pelo leiaute.

## Layout e regras

O C usa banco/lote/registro/seq/C nas posições 1–14, espaços em 15–17, cinco valores `N15.2` em 18–92, conta substituta em 93–112, INSS em 113–127, conta creditada alfanumérica em 128–147 e espaços até 240.

Para o Bradesco, A, B e cada C recebem sequenciais físicos consecutivos. O contador de registros de lote e de arquivo inclui todos os C; o total financeiro continua a soma dos `AccountPayment.amount`. Como o sequencial de detalhe tem cinco posições, o pré-flight limita o lote a 99.999 detalhes; o gerador não divide a remessa em múltiplos lotes. O chamador deve separar uma remessa maior antes de gerá-la.

## Decisão do builder check

O limite de 99.999 detalhes prevalece sobre a capacidade de seis posições dos trailers. Ele é imposto pelo sequencial físico de cinco posições e preserva a regra CNAB de sequenciamento crescente. A divisão automática em lotes ficaria fora do contrato atual de `PaymentRemittance`, portanto não será introduzida nesta entrega.

## Qualidade e limites

- O teste deve mostrar o registro C posicional completo, ordem A/B/C e trailers físico e financeiro.
- O teste deve cobrir múltiplos C, mistura com conta simples, validação atômica, limite físico e rejeição de wrapper inválido.
- Os fluxos preexistentes sem wrapper devem manter os mesmos bytes.
- A documentação deve distinguir a correção do sequencial da omissão na fonte ACBr e manter a necessidade de homologação.
