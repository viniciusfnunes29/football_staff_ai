"""Limita correções de argumentos da consulta do Analista pelo próprio Agno."""

import sqlite3

from agno.exceptions import RetryAgentRun, StopAgentRun
from pydantic import ValidationError


def criar_limite_argumentos_consulta():
    """Permite uma correção; a segunda chamada inválida encerra o membro.

    O estado guarda somente a execução atual. O hook não altera argumentos,
    não preenche valores ausentes e não repete consultas por conta própria.
    """
    def limitar_argumentos(function_name, function_call, arguments, run_context):
        if function_name != "consultar_candidatos":
            return function_call(**arguments)

        if run_context.session_state is None:
            run_context.session_state = {}
        estado = run_context.session_state.get("_analyst_argumentos_consulta")
        if not isinstance(estado, dict) or estado.get("run_id") != run_context.run_id:
            estado = {"run_id": run_context.run_id, "falhas": 0, "interrompido": None}
            run_context.session_state["_analyst_argumentos_consulta"] = estado

        # Um retorno do modelo pode trazer várias tool_calls no mesmo lote.
        if estado.get("interrompido"):
            raise StopAgentRun(estado["interrompido"])

        try:
            resultado = function_call(**arguments)
        except (ValidationError, ValueError) as error:
            estado["falhas"] += 1
            if estado["falhas"] >= 2:
                estado["interrompido"] = (
                    "Consulta interrompida após duas chamadas com argumentos inválidos. "
                    "Os dados dos candidatos não foram confirmados por esta consulta; "
                    "informe a falha em vez de concluir uma recomendação."
                )
                raise StopAgentRun(estado["interrompido"]) from error

            raise RetryAgentRun(
                "Argumentos inválidos em consultar_candidatos. Corrija uma vez: "
                "nomes deve ser uma lista de 1 a 5 nomes em texto recebidos do Scout; "
                "temporada e liga_id devem ser os números inteiros informados na tarefa. "
                "Envie esses valores, não objetos descrevendo tipos. "
                "Não invente nomes nem substitua o escopo solicitado."
            ) from error
        except FileNotFoundError as error:
            estado["interrompido"] = (
                "A consulta não foi executada porque o arquivo do banco SQLite não foi encontrado. "
                "Informe a falha e verifique o banco antes de recomendar um candidato."
            )
            raise StopAgentRun(estado["interrompido"]) from error
        except sqlite3.Error as error:
            estado["interrompido"] = (
                "A consulta ao SQLite falhou. Os dados dos candidatos não foram confirmados; "
                "informe a falha e verifique o banco antes de repetir a análise."
            )
            raise StopAgentRun(estado["interrompido"]) from error

        estado["falhas"] = 0
        return resultado

    return limitar_argumentos
