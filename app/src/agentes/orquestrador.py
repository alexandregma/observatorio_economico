"""AGENTE ORQUESTRADOR

Função: coordenar o time. Ele não busca nem analisa dados: decide QUEM
trabalha, EM QUE ORDEM, e O QUE FAZER quando algo dá errado.

Fluxo (grafo LangGraph):

    iniciar -> ingestao -> transformacao -> qualidade -> economista -> concluir
                   |                           |
                   +-- todas as séries falharam +-- reprovado
                   v                           v
                 falhar <----------------------+

Regras de decisão:
- Se TODAS as séries falharem na ingestão, para (não há o que transformar).
- Se a Qualidade reprovar (checagem de ERRO), para: dado ruim não chega
  ao Economista nem a ninguém.
- Sem LLM configurado, pula o Economista e conclui só com a parte de dados.
"""
import json
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .. import db, llm
from . import economista, ingestao, qualidade, transformacao


class EstadoPipeline(TypedDict, total=False):
    execucao_id: int
    ingestao: dict
    transformacao: dict
    qualidade: dict
    economista: dict
    status: str
    motivo_falha: str


# ---------- nós (cada um chama um agente) ----------

def no_iniciar(estado: EstadoPipeline) -> EstadoPipeline:
    linha = db.consultar("INSERT INTO ops.execucoes DEFAULT VALUES RETURNING id")
    print(f"=== Execução #{linha[0]['id']} ===")
    return {"execucao_id": linha[0]["id"]}


def no_ingestao(estado: EstadoPipeline) -> EstadoPipeline:
    print("\n>> Agente de Ingestão")
    return {"ingestao": ingestao.executar(estado["execucao_id"])}


def no_transformacao(estado: EstadoPipeline) -> EstadoPipeline:
    print("\n>> Transformação (SQL)")
    return {"transformacao": transformacao.executar()}


def no_qualidade(estado: EstadoPipeline) -> EstadoPipeline:
    print("\n>> Agente de Qualidade")
    return {"qualidade": qualidade.executar(estado["execucao_id"])}


def no_economista(estado: EstadoPipeline) -> EstadoPipeline:
    print("\n>> Agente Economista")
    return {"economista": economista.executar(estado["execucao_id"])}


def no_concluir(estado: EstadoPipeline) -> EstadoPipeline:
    _registrar(estado, "sucesso")
    return {"status": "sucesso"}


def no_falhar(estado: EstadoPipeline) -> EstadoPipeline:
    if estado.get("ingestao", {}).get("todas_falharam"):
        motivo = "Nenhuma série pôde ser baixada da API do Banco Central."
    else:
        motivo = "Reprovado pelo Agente de Qualidade: " + ", ".join(
            estado.get("qualidade", {}).get("erros", [])
        )
    estado = {**estado, "motivo_falha": motivo}
    _registrar(estado, "falha")
    return {"status": "falha", "motivo_falha": motivo}


# ---------- decisões do orquestrador ----------

def decidir_apos_ingestao(estado: EstadoPipeline) -> str:
    return "falhar" if estado["ingestao"]["todas_falharam"] else "transformacao"


def decidir_apos_qualidade(estado: EstadoPipeline) -> str:
    if not estado["qualidade"]["aprovado"]:
        return "falhar"
    if not llm.llm_disponivel():
        print("\n>> Agente Economista: pulado (nenhum LLM configurado em LLM_MODEL)")
        return "concluir"
    return "economista"


def _registrar(estado: EstadoPipeline, status: str) -> None:
    resumo = {k: v for k, v in estado.items() if k != "execucao_id"}
    db.executar(
        "UPDATE ops.execucoes SET status = %s, finalizado_em = now(), resumo = %s WHERE id = %s",
        (status, json.dumps(resumo, ensure_ascii=False, default=str), estado["execucao_id"]),
    )


# ---------- montagem do grafo ----------

def montar_grafo():
    g = StateGraph(EstadoPipeline)
    g.add_node("iniciar", no_iniciar)
    g.add_node("ingestao", no_ingestao)
    g.add_node("transformacao", no_transformacao)
    g.add_node("qualidade", no_qualidade)
    g.add_node("economista", no_economista)
    g.add_node("concluir", no_concluir)
    g.add_node("falhar", no_falhar)

    g.add_edge(START, "iniciar")
    g.add_edge("iniciar", "ingestao")
    g.add_conditional_edges("ingestao", decidir_apos_ingestao, ["transformacao", "falhar"])
    g.add_edge("transformacao", "qualidade")
    g.add_conditional_edges("qualidade", decidir_apos_qualidade, ["economista", "concluir", "falhar"])
    g.add_edge("economista", "concluir")
    g.add_edge("concluir", END)
    g.add_edge("falhar", END)
    return g.compile()


def rodar_pipeline() -> EstadoPipeline:
    return montar_grafo().invoke({})
