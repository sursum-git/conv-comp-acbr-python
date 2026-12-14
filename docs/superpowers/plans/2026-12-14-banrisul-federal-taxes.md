# Plano: tributos federais Banrisul

1. Criar um iterador reutilizável de lote N1/N2/N3 e migrar o laço idêntico do
   Sicoob sem modificar o resultado existente.
2. Adicionar o perfil Banrisul e conectar GPS, DARF e DARF Simples ao gerador,
   com serviço `22`, formas `17`/`16`/`18`, versão de lote `012` e limites
   físicos; o arquivo segue em `107`.
3. Escrever testes posicionais, de totais, lote homogêneo, diagnósticos e
   compatibilidade Sicoob; iniciar em vermelho.
4. Ampliar exemplo, README e matriz de cobertura; executar testes focados e a
   suíte completa.
5. Revisar a diferença contra o manual, commit, integrar no `master`, testar de
   novo, publicar e verificar sincronização remota.
