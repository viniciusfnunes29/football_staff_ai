# Football Staff AI

Protótipo acadêmico de comissão técnica multiagente com Agno 3.2.1, Ollama
(Qwen 2.5 7B), SQLite, RAG local, Google Calendar e Telegram.

## Requisitos

- Python 3.10 ou superior.
- Ollama instalado e em execução, com o modelo `qwen2.5:7b` disponível.
- Credenciais Telegram para enviar notificações.
- Credenciais Google OAuth apenas para tarefas do Calendar.

## Instalação

No diretório raiz do repositório, crie e ative um ambiente virtual e instale
as dependências:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Crie o arquivo local de configuração a partir do modelo e preencha somente
as integrações que pretende usar:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Não compartilhe nem versione `.env`, `credentials.json` ou `token.json`.
O banco SQLite de jogadores e os arquivos existentes de histórico, vetores
e documentos são mantidos pelo projeto. A inicialização normal não importa
novamente os jogadores nem recria esses dados.

## Iniciar a aplicação

Inicie o Ollama e execute, a partir da raiz:

```powershell
python -m app.main
```

Menu:

1. Atendimento persistente com a comissão técnica.
2. Fluxo integrado de scouting e reunião. Informe a posição; o Scout lista
   até três jogadores do SQLite e o Analista escolhe um nome dessa lista,
   consultando novamente os dados e o RAG. A lista é ordenada por nota média
   e minutos, não por adequação comprovada à função tática. Informe a data,
   horário e duração da reunião e confirme antes da criação. O Secretário
   usa o Calendar para verificar conflitos, criar o evento e enviar a
   notificação pelo Telegram. A aplicação diferencia falha no Calendar de
   falha na notificação. Eventos são criados no calendário principal; não
   são enviados convites a participantes.
3. Encerrar.

O histórico usa `user_id` estável e sessões distintas para atendimento,
Scout e Analista. A síntese do Manager usa os dados retornados pelo SQLite.
A seleção do Analista é gerada pelo modelo e validada apenas para confirmar
que o nome consta na lista do Scout; a justificativa não possui validação
semântica automática. Confira a tabela de fatos antes de decisões esportivas.
A base RAG é consultada localmente junto com os dados do SQLite; não é
necessário reingerir os documentos a cada inicialização.

## Importação e manutenção dos dados

A aplicação principal não executa importação da API-Football. A integração
de importação está em `app/integrations/football_api.py`; execute qualquer
rotina de importação explicitamente e apenas quando necessário. Não apague
nem recrie `football_staff_ai.db`, `data/agno.db`, `data/vector_db` ou
`data/documents`.

Para reindexar documentos, use `python -m app.knowledge.ingest` somente se
necessário; isso não faz parte da inicialização normal.

## Verificações locais

Execute os testes automatizados sem chamar serviços externos:

```powershell
python -m unittest discover -s tests -v
```

Os scripts de integração manuais na raiz podem acessar serviços reais:
`test_telegram.py` envia mensagem; `test_google_calendar.py` consulta a agenda;
`test_create_calendar_event.py` e `test_edit_calendar` alteram eventos.
Não os execute como parte dos testes automatizados.
