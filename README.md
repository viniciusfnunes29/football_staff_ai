# Football Staff AI

Protótipo acadêmico de uma comissão técnica de futebol com Agno 3.2.1,
Ollama, SQLite, RAG local, Google Calendar e Telegram. O menu principal
prioriza uma demonstração guiada: o Scout busca candidatos e o Analista
Tático recomenda um deles usando os dados e os documentos recuperados.

## O que a demonstração apresenta

| Requisito do trabalho | Como aparece no fluxo |
| --- | --- |
| Multiagentes | Scout e Analista Tático são agentes Agno com responsabilidades distintas, executados em sequência. |
| Banco de dados | O Scout chama uma ferramenta que consulta o SQLite de jogadores. |
| RAG | O programa recupera critérios dos documentos locais no Chroma e os fornece ao Analista. |
| Tools | A consulta do Scout é uma tool do Agno; as ferramentas de agenda e mensagem executam ações reais quando confirmadas. |
| Agenda e mensagens | A reunião é criada no Google Calendar e sua notificação é enviada ao chat Telegram configurado. |

Na demonstração, o Python coordena as etapas. O Scout encerra sua execução
após a ferramenta de consulta; o Analista faz uma seleção com justificativa
e referências aos trechos recebidos. A agenda reutiliza diretamente as
funções disponíveis ao Secretário, depois da confirmação no terminal.
Não há uma chamada adicional ao modelo para redigir o agendamento.

O caminho normal da recomendação usa duas chamadas ao modelo, sem o ciclo
de delegação do Manager. O tempo depende do computador e do modelo; a
primeira consulta também pode carregar os modelos locais. Não é necessário
reimportar jogadores nem reindexar documentos a cada execução.

## Instalação

Use Python 3.10 ou superior e instale o [Ollama](https://ollama.com/download).
Na raiz do projeto, em PowerShell:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
ollama pull qwen2.5:7b
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Deixe o Ollama em execução. Se ele não estiver iniciado pelo aplicativo,
execute `ollama serve` em outro terminal.

O `.env.example` configura o modelo `qwen2.5:7b` e o servidor local
`http://localhost:11434`. `OLLAMA_MODEL` e `OLLAMA_HOST` permitem alterar
essas configurações da demonstração e do atendimento livre. Se escolher
outro modelo, ele precisa suportar chamadas de ferramentas e respostas
estruturadas; teste o fluxo antes da apresentação.

Os extras do Agno incluem leitura de PDF e persistência SQLite. O SDK
`openai` também é instalado porque o módulo de Ollama do Agno 3.2.1 importa
classes que dependem dele. A demonstração continua usando Ollama local e
não exige `OPENAI_API_KEY`. O pacote `tzdata` fornece os dados de fuso
horário necessários em sistemas como Windows.

## Começar pelos testes simples

```powershell
python -m app.main
```

| Opção | O que informar | O que observar |
| --- | --- | --- |
| **1 — Recomendar jogador** | Posição, por exemplo `volante`, e mínimo de minutos; Enter aceita `900`. | Candidatos consultados pelo Scout, seleção do Analista, justificativa, fontes e limitações. |
| **2 — Perguntar sobre critérios/tática** | `Quais critérios usar para avaliar um volante?` | Uma resposta fundamentada nos trechos recuperados dos documentos. |
| **3 — Consultar jogador no SQLite** | `Éverton Ribeiro` ou `Lucas Moura`. | Dados disponíveis na temporada, sem usar o modelo nem serviços externos. |
| **4 — Agendar última recomendação** | Data futura, horário e duração. | Confirmação antes da criação e resultados separados para Calendar e Telegram. |
| **5 — Exemplos** | Selecione a opção para ver sugestões. | Entradas curtas para ensaiar cada parte. |
| **0 — Sair** | — | Encerramento da aplicação. |

A opção 4 reutiliza a última recomendação bem-sucedida da execução atual;
não chama Scout e Analista novamente. Uma nova tentativa de recomendação
limpa o resultado anterior para evitar agendar o candidato de uma busca
que já foi substituída. Sair do programa encerra essa seleção do menu.

Veja o [roteiro de apresentação](docs/roteiro_demo.md) para uma sequência
completa, incluindo o que explicar à professora em cada etapa.

## Escopo dos dados e da recomendação

O banco incluído no projeto é uma cópia importada da API-Football para o
**Brasileirão 2024, competição 71**. As consultas da demonstração usam esse
recorte; não representam uma consulta ao elenco ou ao mercado atual.

A pré-seleção considera a categoria ampla da API, o mínimo de minutos e
ordenação por nota média, seguida de minutos. Para um jogador com mais de
um registro de clube no mesmo escopo, usa a passagem com mais minutos e
mantém esse clube explícito. A lista contém jogadores distintos por ID.
As estatísticas de clubes diferentes não são somadas.

`Midfielder` reúne meias e volantes; `Defender` reúne zagueiros e laterais;
`Attacker` reúne atacantes de funções diferentes. Essas categorias não
comprovam a função tática específica. Valores ausentes continuam sendo
exibidos como "Não disponível". Se os filtros não encontrarem candidatos,
o programa informa a ausência sem trocar a temporada ou completar a lista
com nomes inventados.

A seleção do modelo é validada contra os IDs retornados pelo banco e as
referências disponíveis no prompt. Isso valida a identidade do candidato
e a existência das fontes citadas; a correção semântica da justificativa
ainda deve ser conferida. A recomendação é preliminar e não confirma
disponibilidade para contratação, preço, contrato ou adequação tática.

## Configurar Google Calendar e Telegram

As opções de consulta e análise não precisam de credenciais de agenda ou
mensagens. Para usar a opção 4:

1. No Google Cloud, habilite a **Google Calendar API** e configure a tela
   de consentimento OAuth. Crie um cliente OAuth do tipo **aplicativo para
   computador/desktop**. Salve o JSON baixado como `credentials.json` na
   raiz do projeto. Siga o [guia oficial do Google](https://developers.google.com/workspace/calendar/api/quickstart/python).
2. Na primeira operação de agenda, autorize a conta no navegador. O
   programa cria `token.json` para reutilizar e renovar essa autorização.
3. Crie um bot pelo [BotFather](https://t.me/BotFather), envie uma mensagem
   a ele e preencha `TELEGRAM_BOT_TOKEN` e `TELEGRAM_CHAT_ID` no `.env`.
   O utilitário `python get_telegram_chat_id.py` consulta as atualizações
   do bot para identificar o chat; ele acessa o Telegram de verdade.
4. Faça um ensaio com uma reunião de teste em um horário futuro livre.
   Confira o resumo e só confirme quando quiser criar o evento e enviar
   a mensagem.

Os eventos são criados na agenda principal da conta Google autorizada,
com fuso `America/Bahia`. A mensagem vai ao chat configurado. O evento é
uma reunião da comissão para avaliar o jogador; não envia convite ao
atleta nem inclui participantes automaticamente.

Se o Calendar confirmar a criação, mas o Telegram falhar, a reunião já
existe. Confira a agenda antes de repetir a operação. O programa informa
separadamente o resultado da notificação.

Mantenha `.env`, `credentials.json` e `token.json` locais; eles estão no
`.gitignore` e não devem ser compartilhados.

### Autorização do Google expirada (`invalid_grant`)

Se o Google recusar a renovação com `invalid_grant`, a autorização salva
em `token.json` precisa ser refeita. O programa avisa no terminal e abre
o mesmo fluxo de consentimento usado no primeiro acesso. Escolha a conta
cuja agenda será usada e conclua a autorização no navegador. O arquivo
só é substituído depois que esse fluxo termina com sucesso; mantenha
`credentials.json` na raiz do projeto.

Para preparar a autorização antes de iniciar os agentes, execute na raiz
do projeto, com a `.venv` ativa:

```powershell
python -c "from app.tools.google_calendar import get_calendar_service; get_calendar_service(); print('Autorizacao do Google Calendar pronta.')"
```

Esse comando prepara a autorização e o cliente da API. A consulta dos
compromissos continua sendo feita por `listar_eventos`, no teste com o
Secretário. Outros erros de renovação não provocam novo consentimento
automaticamente nem substituem o token salvo.

Uma causa possível é o aplicativo estar configurado como **External** e
**Testing** no Google Cloud: nesse caso, os refresh tokens para os escopos
de agenda expiram em sete dias. Veja a
[documentação de expiração do Google OAuth](https://developers.google.com/identity/protocols/oauth2#expiration).

## Atendimento livre preservado

O modo anterior, com Manager, Scout, Analista e Secretário no `Team`,
continua disponível:

```powershell
python -m app.main --livre
```

Esse modo executa o Manager e permite delegar aos três especialistas.
O terminal mostra um resumo dos agentes e das ferramentas observados na
execução. Use esse registro para distinguir uma delegação executada de
uma resposta que apenas descreve o que deveria acontecer. A presença de
uma chamada no registro não substitui a conferência do retorno da ferramenta.

Cada abertura do atendimento livre começa uma sessão nova. O histórico
permanece disponível durante essa conversa; digite `/nova` para iniciar
outra sessão e `sair` para encerrar. Iniciar uma sessão não apaga os
registros anteriores no banco.

Comece com um pedido pequeno, em uma única linha:

```text
Manager, peça apenas ao Scout que consulte no SQLite até 3 jogadores da categoria Midfielder no Brasileirão 2024, competição 71, com pelo menos 900 minutos. Mostre nome, clube, minutos e nota disponíveis. Nesta etapa, use somente o banco: não faça análise tática nem agendamento.
```

Confira se houve delegação ao Scout, chamada da ferramenta de consulta e
um resultado com os dados solicitados. Só então peça ao Analista que
compare esses mesmos candidatos com os documentos do RAG. Depois da
análise, peça ao Secretário que consulte a agenda para uma data futura
informada por você e apresente a reunião proposta antes da confirmação.
Assim, uma falha na primeira etapa não fica escondida dentro de um pedido
que também exige análise e agendamento.

O Scout mantém as ferramentas de busca. O Analista recebe uma ferramenta
mais específica, `consultar_candidatos`, com três parâmetros: a lista de
`nomes`, a `temporada` e a `liga_id`. Ela consulta de uma vez os candidatos
indicados e exige nomes completos iguais aos do banco, ignorando acentos
e maiúsculas. Nomes ausentes e homônimos são informados, sem substituir
candidatos ou somar passagens por clubes.

Se o modelo enviar descrições de tipos no lugar de valores, a consulta
falha com orientação para corrigir os argumentos. Dois erros de argumentos
sem uma consulta bem-sucedida encerram a execução do Analista. O terminal
identifica ferramentas com erro e deixa a análise incompleta quando as
falhas de consulta não forem recuperadas. `COMPLETED` informa o término
do agente; por si só, não confirma que a consulta funcionou.

### Consulta de agenda pelo Secretário

No modo livre, um pedido que contenha o nome exato `listar_eventos` ativa
uma etapa de somente leitura. Nessa rodada, o Secretário recebe apenas
essa ferramenta: criação, edição, cancelamento e Telegram ficam fora da
lista de ferramentas disponíveis. O Secretário não carrega o RAG tático
para consultar compromissos.

Informe o intervalo com campos explícitos, substituindo a data e os horários
abaixo por valores desejados:

```text
Manager, peça ao Secretário para executar listar_eventos com data_inicio="2026-12-10 14:00" e data_fim="2026-12-10 14:30", no fuso America/Bahia. Retorne o resultado da consulta. Apenas consulte; aguarde minha confirmação antes de criar a reunião ou enviar mensagens.
```

O programa reconhece os campos `data_inicio` e `data_fim` em formato ISO
com hora até minutos. Se ambos forem informados uma única vez, a ferramenta
recusa um intervalo diferente antes de acessar o Google. Não tenta deduzir
esses campos a partir de datas em linguagem natural. O retorno inclui o
intervalo efetivamente consultado e identifica compromissos bloqueantes,
transparentes ou cancelados.

Essa rodada aguarda a validação do resultado antes de exibir a resposta
consolidada. Uma promessa de consulta, uma falha de autenticação ou uma
resposta vazia não confirmam disponibilidade: sem uma chamada válida do
Secretário, o atendimento mostra **Consulta de agenda incompleta**. A
ferramenta continua sendo solicitada pelo agente via Agno; não há chamada
direta como substituição nem repetição automática.

Para criar a reunião depois de revisar a consulta, envie uma nova mensagem
com a confirmação e os dados do evento, pedindo `criar_evento`. Essa função
já verifica conflitos novamente e notifica o Telegram. A etapa de somente
leitura descrita aqui é acionada especificamente pelo nome `listar_eventos`;
ela não é um classificador geral de permissões em linguagem natural.

O fluxo guiado continua coordenado por Python: executa Scout e Analista,
mas chama a agenda diretamente. Ele não demonstra a delegação do Manager
nem uma execução do agente Secretário. O modo livre pode exigir mais
chamadas ao modelo, e o tempo depende do ambiente. `OLLAMA_MODEL` e
`OLLAMA_HOST` configuram o modelo e o servidor usados nos dois modos.

### Se aparecer JSON de delegação sem execução

Um texto contendo `delegate_task_to_member` não comprova uma chamada de
ferramenta. O modelo precisa emitir a chamada no formato reconhecido pelo
Ollama e pelo Agno; imprimir um JSON na resposta não delega a tarefa.
Quando esse caso é detectado, o atendimento informa a falha e inicia uma
sessão nova. Ele não executa o JSON impresso nem repete automaticamente o
pedido. Não há resultado de scouting a apresentar se a consulta não ocorreu.

Antes de repetir a solicitação completa, rode o diagnóstico:

```powershell
python -m app.main --diagnostico
```

O mesmo teste está disponível diretamente:

```powershell
python -m app.diagnostico
```

O diagnóstico consulta o Ollama configurado e verifica se uma ferramenta
local do Agno foi realmente executada. Não carrega o RAG, não consulta a
agenda e não envia mensagens. Isso permite investigar a chamada de tools
sem envolver toda a comissão. Passar nesse teste confirma apenas essa
execução simples; não garante a delegação do Team, a qualidade da análise
ou o funcionamento das integrações.

## Importação e manutenção

A aplicação principal não executa importação da API-Football. A integração
está em `app/integrations/football_api.py`; as variáveis `API_FOOTBALL_KEY`
e `URL_API_FOOTBALL` só são necessárias para rotinas explícitas de
importação. Preserve `football_staff_ai.db`, `data/agno.db`,
`data/vector_db` e `data/documents`.

A base vetorial e os documentos são mantidos separados. Editar um PDF ou
Markdown não atualiza automaticamente o conteúdo já indexado. Nesta
branch, `perfil_bahia.md` foi alinhado ao recorte de 2024. O comando padrão
preserva documentos que já existem no índice:

```powershell
python -m app.knowledge.ingest
```

Para atualizar o conteúdo de documentos já indexados, use explicitamente:

```powershell
python -m app.knowledge.ingest --atualizar
```

Essa opção faz upsert na coleção existente; não apaga nem recria o banco.
Ela deve ser usada durante a preparação da base quando houver edições,
inclusive para incorporar a nova versão de `perfil_bahia.md`.
Confirme os trechos recuperados depois da ingestão. Ela não faz parte da
inicialização nem é necessária a cada apresentação. A demonstração requer
um índice com conteúdo recuperável; não substitui uma busca vazia por uma
resposta sem fonte.

O RAG usa o modelo de embeddings
`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, que é
separado do modelo de linguagem configurado em `OLLAMA_MODEL`. Preserve
essa configuração ao reutilizar a base existente. Se o índice tiver sido
criado com outro modelo de embeddings, confira a compatibilidade antes
de atualizar: `--atualizar` não converte automaticamente a configuração
de um índice antigo.

## Verificações locais

Execute apenas a suíte automatizada de `tests/`:

```powershell
python -m unittest discover -s tests -v
```

Os testes usam serviços simulados e bancos temporários. Eles verificam
filtros, validações, fluxo do menu e confirmações, sem comprovar a qualidade
da resposta do modelo nem a entrega real de uma mensagem. Faça o ensaio
manual no ambiente da apresentação para essas duas verificações.

Os scripts manuais na raiz podem acessar serviços reais:
`test_telegram.py` envia mensagem; `test_google_calendar.py` consulta a
agenda; `test_create_calendar_event.py` e `test_edit_calendar` alteram
eventos. Eles não fazem parte da suíte automatizada acima.

## Referências de configuração

- [Agno: coordenação e delegação de agentes](https://docs.agno.com/teams/delegation)
- [Agno: recuperação de conhecimento](https://docs.agno.com/knowledge/concepts/search-and-retrieval/overview)
- [Ollama: modelo Qwen 2.5](https://ollama.com/library/qwen2.5)
- [Python: ZoneInfo e a dependência tzdata no Windows](https://docs.python.org/3/library/zoneinfo.html)
