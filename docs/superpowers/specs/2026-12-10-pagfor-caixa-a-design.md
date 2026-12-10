# PagFor Caixa — pagamentos em conta CNAB 240

Implementar adaptador Caixa para pagamentos por A+B, reutilizando os modelos e o núcleo CNAB240. Cabeçalhos e campos específicos Caixa serão isolados; boleto J/J52 é incremento posterior. O adaptador deve separar modalidades, validar conta/convenção próprios, garantir arquivo de 240 posições/CRLF e nunca emitir conteúdo parcial. Homologação Caixa é obrigatória.
