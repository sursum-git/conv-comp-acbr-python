# Roadmap público por componente — desenho técnico

## Intenção

Reposicionar o projeto como uma base Python para os componentes ACBr que não possuem ACBrLib. O EFD ICMS/IPI permanece o primeiro componente, sem ser apresentado como escopo exclusivo.

## Objetivos

- Explicar claramente o propósito público do repositório.
- Distinguir componentes existentes, planejados e fora do recorte.
- Registrar, para cada componente, sua finalidade, disponibilidade de ACBrLib, motivo para conversão, prioridade e dependências.
- Não prometer compatibilidade fiscal ou validação PVA que ainda não ocorreu.

## Não objetivos

- Implementar outro componente nesta etapa.
- Reproduzir fontes Delphi literalmente ou redistribuir código ACBr.
- Definir integração Odoo para componentes futuros.

## Abordagens consideradas

1. Roadmap por domínio: comunica bem a visão de negócio, mas oculta a unidade real de implementação.
2. **Roadmap por componente, agrupado por categoria:** cada conversão tem escopo e dependências explícitos; escolhido pelo usuário.

## Conteúdo

`README.md` apresentará o projeto, os princípios técnicos, o estado do componente EFD e o caminho de contribuição/testes. `docs/roadmap.md` conterá uma tabela por componente, priorizada em: obrigações fiscais, documentos fiscais, integração de dispositivos e utilitários.

SPED/EFD ICMS/IPI será marcado como primeiro componente implementado parcialmente, com validação no PVA pendente. Componentes com ACBrLib não serão candidatos à reescrita nesta fase; o roadmap registrará que a preferência é usar a biblioteca oficial disponível.

## Critérios de aceite

- Um visitante entende que o escopo é mais amplo que SPED.
- Cada item do roadmap informa a decisão de uso de ACBrLib ou conversão Python.
- O estado do EFD e suas limitações permanecem verdadeiros.
