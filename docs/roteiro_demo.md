# Roteiro curto de apresentação

## Preparação

Instale as dependências, deixe o Ollama aberto e faça uma consulta de ensaio
antes da aula. A primeira execução pode carregar o modelo de linguagem e
o modelo de embeddings; a duração depende do computador.

Se for incorporar a revisão de `perfil_bahia.md` desta branch, atualize
os documentos com `python -m app.knowledge.ingest --atualizar` durante a
preparação, conforme o README, e confira os trechos recuperados. Não há
ingestão automática ao iniciar a demonstração.

Confira previamente as credenciais Google e o chat Telegram se for
apresentar o agendamento. Use um horário futuro livre na sua agenda.

Inicie:

```powershell
python -m app.main
```

## 1. Mostrar o banco sem esperar pelo modelo

Escolha **3 — Consultar jogador** e digite:

```text
Éverton Ribeiro
```

Explique que a resposta vem do SQLite, com escopo **Brasileirão 2024,
competição 71**. Observe os campos preenchidos e os marcados como
"Não disponível". Ausência de dado não equivale a zero.

Essa etapa demonstra consulta ao banco. Ela não utiliza um agente para
reescrever os números.

## 2. Mostrar uma pergunta simples com RAG

Escolha **2 — Perguntar sobre critérios/tática** e digite:

```text
Quais critérios usar para avaliar um volante?
```

Mostre a resposta e as referências aos trechos recuperados. Explique que
os documentos fornecem critérios de avaliação; as estatísticas dos
jogadores vêm do banco.

Outras perguntas curtas para ensaiar, uma de cada vez:

```text
Por que os minutos jogados importam ao comparar jogadores?
```

```text
Quais limitações devo considerar ao avaliar um atacante pelas estatísticas?
```

Se a base não recuperar conteúdo utilizável ou o modelo não conseguir
fundamentar a resposta, apresente a limitação. Não complete o resultado
manualmente como se tivesse sido produzido pelo sistema.

## 3. Executar os dois agentes

Escolha **1 — Recomendar jogador**. Informe a posição:

```text
volante
```

No mínimo de minutos, pressione Enter para usar **900**.

Observe as etapas separadas:

1. O **Scout**, agente Agno, solicita a execução da ferramenta SQLite.
   A consulta usa os filtros do terminal e retorna até três jogadores
   distintos por ID.
2. O programa recupera critérios dos documentos pelo **RAG**.
3. O **Analista Tático**, outro agente Agno, usa candidatos e critérios
   para produzir uma escolha, uma justificativa e fontes.

Mostre a lista, o jogador escolhido e as limitações informadas. O nome
escolhido pode variar conforme o modelo e os dados; o roteiro não exige
um resultado esportivo predeterminado.

Explique que a categoria `Midfielder` é ampla e não prova, sozinha, que
o jogador atua como volante. A seleção é uma indicação preliminar para
análise da comissão.

## 4. Mostrar agenda e mensagem

Escolha **4 — Agendar última recomendação**. Informe uma data futura no
formato `AAAA-MM-DD HH:MM`, a duração e confira o resumo antes de confirmar.

Essa operação reutiliza o resultado anterior e chama as ferramentas de
agenda e mensagem disponíveis ao Secretário. O fluxo guiado faz essa
chamada diretamente, sem pedir outra decisão ao modelo.

Mostre:

- O resultado da criação no Google Calendar, incluindo ID ou link.
- O resultado separado da notificação Telegram.
- O evento na agenda e a mensagem no chat, se as duas integrações
  confirmarem sucesso.

A reunião é da comissão para avaliar o jogador. Ela não é um convite
enviado ao atleta. Se a notificação falhar depois da criação, explique
essa falha parcial e confira a agenda antes de repetir.

## 5. Relacionar a execução aos requisitos

| Requisito | Evidência apresentada |
| --- | --- |
| Agno | Criação e execução dos agentes Scout e Analista. |
| Multiagentes | Dois agentes com papéis diferentes em um fluxo coordenado por Python. |
| RAG | Recuperação de trechos que entram na resposta e na análise. |
| Banco de dados | Consulta às estatísticas do SQLite. |
| Tools | Chamada da ferramenta de consulta pelo Scout e uso das integrações de Calendar/Telegram. |

O atendimento livre com Manager e os três especialistas continua disponível
em `python -m app.main --livre`. Ele é um caminho adicional; esta
apresentação usa a demonstração guiada.

## Ensaio do Manager e dos três especialistas

Para demonstrar a delegação do Manager e a participação do agente
Secretário, use o atendimento livre. A opção 4 do menu guiado chama as
funções de agenda diretamente e não executa esse agente.

Antes de enviar uma tarefa longa à comissão, confira uma chamada de tool:

```powershell
python -m app.main --diagnostico
```

Também é possível usar `python -m app.diagnostico`. Esse teste usa o
Ollama e uma ferramenta local do Agno, sem RAG, Calendar ou Telegram.
Sucesso aqui não garante que a comissão inteira funcionará; é uma etapa
de diagnóstico antes do ensaio.

Abra o atendimento:

```powershell
python -m app.main --livre
```

Envie uma linha por vez, começando apenas pelo Scout e pelo banco:

```text
Manager, peça ao Scout que consulte no SQLite até 3 jogadores Midfielder do Brasileirão 2024, competição 71, com pelo menos 900 minutos. Mostre nome, clube, minutos e nota. Use somente o banco nesta etapa, sem análise tática ou agendamento.
```

Confira os dados e o resumo de execução real dos agentes e tools. Uma
resposta com JSON de `delegate_task_to_member`, sem execução registrada,
é uma falha de delegação. Nesse caso, o programa informa o problema e
troca a sessão; não executa o JSON nem tenta novamente sozinho. Não prossiga
como se o Scout tivesse consultado o banco. Use o diagnóstico e repita
primeiro o pedido pequeno.

Quando a consulta tiver sido executada, prossiga na mesma sessão:

```text
Manager, peça ao Analista Tático que compare somente os candidatos consultados pelo Scout, na mesma competição e temporada. Use os documentos do RAG, indique uma recomendação preliminar e apresente fontes e limitações.
```

Depois, peça ao Secretário uma consulta de disponibilidade. Substitua os
campos entre colchetes por uma data futura e pelos horários desejados:

```text
Manager, peça ao Secretário para executar listar_eventos com data_inicio="[AAAA-MM-DD HH:MM]" e data_fim="[AAAA-MM-DD HH:MM]", no fuso America/Bahia. Retorne o resultado da consulta para preparar a reunião sobre o jogador escolhido. Apenas consulte; aguarde minha confirmação antes de criar o evento ou enviar mensagem.
```

A consulta acessa o Google Calendar. O nome `listar_eventos` ativa a etapa
em que somente essa ferramenta fica disponível ao Secretário. Informe os
dois campos com datas ISO reais, sem os colchetes, para fixar o intervalo;
uma tentativa de ampliar a consulta será recusada antes do acesso ao Google.
O programa mostra o resultado após a validação, inclusive o intervalo e os
compromissos que bloqueiam o horário. `COMPLETED` com `ferramentas: nenhuma`
não demonstra consulta; nesse caso, a etapa fica incompleta.

Confira o retorno antes de autorizar a criação em uma nova mensagem que
peça `criar_evento` e informe os dados da reunião. Pedidos genéricos em
linguagem natural não têm a mesma restrição automática desta etapa explícita.
A ferramenta `criar_evento` já notifica pelo Telegram, portanto não peça
uma segunda mensagem idêntica como outra etapa.

Cada abertura usa uma sessão nova. Dentro do atendimento, `/nova` começa
outra conversa sem apagar os registros anteriores; use `sair` para encerrar.
As configurações `OLLAMA_MODEL` e `OLLAMA_HOST` também valem para esse modo.
