# Núcleo NF-e 55 em Python — desenho técnico

## Intenção

Reimplementar em Python o núcleo de autorização de NF-e modelo 55 hoje coberto pelo componente Delphi `ACBrNFe`, sem DLL, `ctypes`, API ACBr ou execução de código Delphi em produção.

Os fontes oficiais do ACBr serão referência de comportamento, regras, formatos de XML e casos de retorno. Não serão traduzidos linha a linha nem incorporados ao repositório.

## Objetivo da primeira entrega

Em ambiente de homologação, transformar uma NF-e de saída em XML 4.00 válido, assiná-lo com certificado A1, transmiti-lo de modo síncrono à SEFAZ e devolver chave, protocolo, status e XML processado/autorizado.

## Fora de escopo

- NFC-e (modelo 65), QR Code e CSC;
- DANFE e envio de e-mail;
- certificado A3/token;
- contingência;
- cancelamento, CC-e, inutilização e demais eventos;
- distribuição DF-e e consulta cadastral;
- cálculo tributário: recebe os valores já calculados.

## Referência analisada

O ponto de entrada Delphi `ACBrNFe.pas` delega os domínios principais a `ACBrNFeNotasFiscais.pas`, `ACBrNFeWebServices.pas` e `ACBrNFeConfiguracoes.pas`. O recorte inicial reproduzirá apenas as responsabilidades necessárias para autorização síncrona.

## Abordagens consideradas

1. Tradução literal das classes Delphi: preserva a forma, mas transfere dependências e padrões do Delphi para Python.
2. Reimplementação Python por comportamento: usa ACBr como oráculo e cria limites próprios em Python. **Escolhida.**
3. Reescrita total do ecossistema: incluiria NFC-e, DANFE e eventos desde o começo; foi descartada para reduzir risco de homologação.

## Arquitetura proposta

```text
NfeDocument (modelo de domínio)
        |
        v
NfeXmlBuilder -> XML NF-e 4.00
        |
        v
XmlSignatureService -> XMLDSig enveloped com A1
        |
        +--> XsdValidator -> schemas oficiais
        |
        v
SefazServiceClient -> SOAP por UF/ambiente
        |
        v
AuthorizationResult -> cStat, motivo, chave, protocolo, nfeProc
```

### Módulos

- `nfe/models`: dataclasses tipadas para identificação, emitente, destinatário, itens, impostos, totais e transporte/pagamento necessários ao XML 4.00.
- `nfe/xml`: serialização determinística no namespace NF-e e validação contra XSD.
- `nfe/security`: leitura segura de PKCS#12 A1, assinatura XMLDSig e conferência da assinatura.
- `nfe/sefaz`: catálogo de serviços por UF/ambiente, SOAP, TLS mútua, envio síncrono e parser de respostas.
- `nfe/application`: orquestra validação, assinatura, transmissão e construção do resultado.
- `nfe/exceptions`: erros de domínio explícitos; nenhum status SEFAZ é convertido silenciosamente em sucesso.

## Contratos

`NfeAuthorizer.authorize(document, certificate, environment)` retorna um objeto imutável com:

- `cstat` e `reason` recebidos da SEFAZ;
- `access_key` e `protocol` quando disponíveis;
- XML assinado enviado;
- XML processado quando autorizado;
- dados brutos da resposta para auditoria.

Somente `cStat` 100 e 150 representam autorização. Outros códigos permanecem como resultado explícito, sem gerar `nfeProc` local falso.

## Decisões técnicas

- Python 3.12+ e API tipada por dataclasses.
- `lxml` para XML, namespaces, canonicalização e XSD.
- `xmlsec` para assinatura XMLDSig, com certificado A1 carregado de PKCS#12; a escolha será validada em Windows e Linux no primeiro spike.
- `httpx` para SOAP síncrono, timeout explícito e TLS mútua.
- Sem framework web e sem banco de dados no núcleo: persistência é responsabilidade da aplicação integradora.
- Schemas NF-e oficiais serão versionados separadamente, com origem e hash registrados.

## Compatibilidade e licença

O ACBr é LGPL. A implementação nova deve ser escrita de forma independente, usando o comportamento público, documentação, schemas oficiais e resultados de testes como referência. A inclusão, cópia ou adaptação textual de fontes ACBr exigirá revisão jurídica/licença antes de ser versionada.

## Estratégia de validação

1. Testes unitários para chave de acesso, dígito verificador, obrigatoriedade e serialização.
2. Fixtures de XML válidos, inválidos e assinados; validação XSD em CI.
3. Vetores de comparação: mesmos dados devem produzir XML semanticamente equivalente ao XML de referência, desconsiderando assinatura, ordem permitida e timestamps.
4. Testes de integração SOAP simulados para autorização, rejeição, lote em processamento e falha de rede.
5. Homologação SEFAZ com certificado de teste antes de habilitar produção.

## Marcos

1. Esqueleto do pacote, modelo mínimo e geração de chave/XML sem transmissão.
2. XSD e assinatura A1 verificada localmente.
3. Cliente SOAP e retorno síncrono simulado.
4. Homologação real para uma UF piloto.
5. Expansão para eventos, contingência, DANFE e NFC-e em documentos próprios.

## Critérios de aceite da primeira entrega

- Um documento NF-e 55 mínimo e um documento com múltiplos itens geram XML 4.00 válido no XSD.
- A assinatura A1 é verificável.
- O cliente envia e interpreta corretamente resposta síncrona simulada.
- Em homologação, uma nota autorizada retorna chave, protocolo e XML processado.
- Nenhuma biblioteca ACBr, DLL ou chamada HTTP a serviço ACBr é necessária em runtime.
