# Football Staff AI — arquivos iniciais

Este pacote contém os primeiros documentos de contexto para a base RAG e um modelo de configuração de ambiente.

## Documentos para o RAG

Copie os arquivos da pasta `data/documents/` para a pasta equivalente do seu projeto:

- `perfil_bahia.md`
- `criterios_scout.md`
- `criterios_taticos.md`

Os critérios são regras de análise definidas para o protótipo acadêmico; não são documentos oficiais nem representam políticas internas do Esporte Clube Bahia.

## Configuração do ambiente

1. Copie `.env.example` para `.env`.
2. Preencha `OPENAI_API_KEY`, `FOOTBALL_API_KEY`, `TELEGRAM_TOKEN` e `TELEGRAM_CHAT_ID` quando for configurar cada integração.
3. Consulte a API para descobrir `FOOTBALL_TEAM_ID` e `FOOTBALL_LEAGUE_ID`; não invente os identificadores.
4. Mantenha `.env` fora do controle de versão. O `.gitignore` já o exclui.

`OPENAI_API_KEY`, `TELEGRAM_TOKEN` e `TELEGRAM_CHAT_ID` são lidos pelas integrações correspondentes do Agno. As demais variáveis são convenções deste projeto e precisarão ser carregadas/lidas pela aplicação.
