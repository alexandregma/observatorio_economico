"""AGENTE ANALISTA SQL

Função: responder perguntas em português consultando o banco.
Ex.: "qual foi o juro real médio em 2025?"

É um agente com ferramentas (tools). Ele mesmo decide o que fazer:
1. listar as tabelas disponíveis
2. ver as colunas da tabela que interessa
3. escrever e rodar o SQL
4. ler o resultado e responder (ou corrigir o SQL se deu erro)

Segurança: conecta com o usuário agente_leitor, que só pode LER
os schemas staging e analytics. Mesmo que o modelo erre, não apaga nada.
"""
import json
import re

from langchain.agents import create_agent
from langchain_core.tools import tool

from .. import db, llm

LIMITE_LINHAS = 200
_consultas_executadas: list[str] = []

PROMPT_SISTEMA = """Você é o Analista de Dados de um observatório econômico.
Responda perguntas sobre a economia brasileira consultando um banco PostgreSQL.

Como trabalhar:
1. Use listar_tabelas e descrever_tabela antes de escrever SQL.
2. Prefira analytics.painel_mensal (uma linha por mês, indicadores prontos).
   Para o dólar dia a dia use analytics.dolar_diario.
3. Escreva SQL de PostgreSQL. Só SELECT/WITH.
4. Se der erro, leia a mensagem, corrija e tente de novo.
5. Responda em português, com os números e o período usado.
   Diga de qual tabela veio o dado. Nunca invente números.

Contexto: valores em % (Selic em % ao ano, IPCA/IGP-M em % ao mês e em 12 meses);
dólar em R$. Juro real = Selic meta descontada do IPCA de 12 meses."""


@tool
def listar_tabelas() -> str:
    """Lista as tabelas disponíveis para consulta, com a descrição de cada uma."""
    linhas = db.consultar(
        """
        SELECT n.nspname || '.' || c.relname AS tabela,
               coalesce(obj_description(c.oid), '') AS descricao
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname IN ('staging', 'analytics') AND c.relkind = 'r'
        ORDER BY 1
        """,
        leitor=True,
    )
    return json.dumps(linhas, ensure_ascii=False)


@tool
def descrever_tabela(tabela: str) -> str:
    """Mostra colunas, tipos e descrições de uma tabela. Ex.: 'analytics.painel_mensal'."""
    if "." not in tabela:
        return "Informe no formato schema.tabela, ex.: analytics.painel_mensal"
    schema, nome = tabela.split(".", 1)
    linhas = db.consultar(
        """
        SELECT a.attname AS coluna,
               format_type(a.atttypid, a.atttypmod) AS tipo,
               coalesce(col_description(a.attrelid, a.attnum), '') AS descricao
        FROM pg_attribute a
        JOIN pg_class c ON c.oid = a.attrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = %s AND c.relname = %s AND a.attnum > 0 AND NOT a.attisdropped
        ORDER BY a.attnum
        """,
        (schema, nome),
        leitor=True,
    )
    return json.dumps(linhas, ensure_ascii=False) if linhas else f"Tabela {tabela} não encontrada."


@tool
def executar_sql(consulta: str) -> str:
    """Executa uma consulta SQL de leitura (SELECT ou WITH) e devolve o resultado em JSON."""
    sql = consulta.strip().rstrip(";")
    if not re.match(r"^(select|with)\b", sql, re.IGNORECASE):
        return "Recusado: só consultas SELECT/WITH são permitidas."
    if ";" in sql:
        return "Recusado: envie uma consulta por vez."
    _consultas_executadas.append(sql)
    try:
        linhas = db.consultar(f"SELECT * FROM ({sql}) AS q LIMIT {LIMITE_LINHAS}", leitor=True)
    except Exception as erro:  # o agente lê o erro e corrige o SQL
        return f"Erro no SQL: {erro}"
    return json.dumps(linhas, ensure_ascii=False, default=str)


def criar_agente():
    return create_agent(
        llm.obter_llm(temperatura=0),
        tools=[listar_tabelas, descrever_tabela, executar_sql],
        system_prompt=PROMPT_SISTEMA,
    )


def perguntar(pergunta: str, agente=None) -> str:
    agente = agente or criar_agente()
    _consultas_executadas.clear()
    estado = agente.invoke({"messages": [{"role": "user", "content": pergunta}]})
    resposta = llm.texto(estado["messages"][-1])

    db.executar(
        "INSERT INTO ops.perguntas_analista (pergunta, consultas_sql, resposta) VALUES (%s, %s, %s)",
        (pergunta, json.dumps(_consultas_executadas, ensure_ascii=False), resposta),
    )
    return resposta
