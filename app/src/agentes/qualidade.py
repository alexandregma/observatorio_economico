"""AGENTE DE QUALIDADE

Função: decidir se os dados estão confiáveis antes de alguém usá-los.

1. Roda checagens em SQL (regras objetivas, sempre iguais).
2. Checagens de severidade ERRO reprovam o pipeline; AVISO só alerta.
3. Se houver LLM, escreve um diagnóstico em português explicando o que
   falhou, a causa provável e o que fazer. A regra decide; a IA explica.
"""
import json

from .. import db, llm

# Cada checagem é uma consulta que devolve as LINHAS PROBLEMÁTICAS.
# Zero linhas = checagem aprovada.
CHECAGENS = [
    {
        "nome": "valores_invalidos_no_raw",
        "severidade": "ERRO",
        "descricao": "Valores ou datas que não são números/datas válidos na camada raw",
        "sql": r"""
            SELECT codigo, data_ref, valor FROM raw.bcb_observacoes
            WHERE valor IS NULL
               OR valor !~ '^-?[0-9]+(\.[0-9]+)?$'
               OR data_ref !~ '^[0-9]{2}/[0-9]{2}/[0-9]{4}$'
            LIMIT 50
        """,
    },
    {
        "nome": "duplicados_no_staging",
        "severidade": "ERRO",
        "descricao": "Mais de um valor para a mesma série na mesma data",
        "sql": """
            SELECT apelido, data, count(*) AS qtd FROM staging.observacoes
            GROUP BY apelido, data HAVING count(*) > 1 LIMIT 50
        """,
    },
    {
        "nome": "fora_da_faixa_plausivel",
        "severidade": "ERRO",
        "descricao": "Valores fora da faixa mínima/máxima definida no catálogo",
        "sql": """
            SELECT o.apelido, o.data, o.valor, c.valor_min, c.valor_max
            FROM staging.observacoes o
            JOIN ops.series_catalogo c USING (codigo)
            WHERE o.valor < c.valor_min OR o.valor > c.valor_max
            LIMIT 50
        """,
    },
    {
        "nome": "salto_anormal_do_dolar",
        "severidade": "AVISO",
        "descricao": "Dólar variou mais de 7% de um dia útil para o outro",
        "sql": """
            SELECT data, cotacao, variacao_dia_pct FROM analytics.dolar_diario
            WHERE abs(variacao_dia_pct) > 7 LIMIT 50
        """,
    },
    {
        "nome": "series_desatualizadas",
        "severidade": "AVISO",
        "descricao": "Série diária sem dado há mais de 7 dias ou mensal há mais de 75 dias",
        "sql": """
            SELECT c.apelido, c.periodicidade, max(o.data) AS ultima_data
            FROM ops.series_catalogo c
            LEFT JOIN staging.observacoes o USING (codigo)
            WHERE c.ativo
            GROUP BY c.apelido, c.periodicidade
            HAVING max(o.data) IS NULL
                OR (c.periodicidade = 'diaria' AND max(o.data) < current_date - 7)
                OR (c.periodicidade = 'mensal' AND max(o.data) < current_date - 75)
        """,
    },
    {
        "nome": "painel_sem_dados_recentes",
        "severidade": "ERRO",
        "descricao": "O painel mensal não tem nenhum mês nos últimos 4 meses",
        "sql": """
            SELECT 'painel vazio ou antigo' AS problema, max(mes) AS ultimo_mes
            FROM analytics.painel_mensal
            HAVING max(mes) IS NULL OR max(mes) < date_trunc('month', current_date) - interval '4 months'
        """,
    },
]

PROMPT_DIAGNOSTICO = """Você é o Agente de Qualidade de Dados de um pipeline que coleta
séries econômicas do Banco Central (Selic, IPCA, IGP-M, dólar) para um Postgres.

As checagens automáticas abaixo encontraram problemas. Para cada problema, explique
em português simples: o que aconteceu, a causa mais provável e o que o time de dados
deve fazer. Seja direto, use no máximo 10 linhas no total.

Resultados das checagens com problema:
{falhas}
"""


def executar(execucao_id: int) -> dict:
    resultados = []
    for chk in CHECAGENS:
        linhas = db.consultar(chk["sql"])
        aprovada = len(linhas) == 0
        resultados.append(
            {
                "checagem": chk["nome"],
                "severidade": chk["severidade"],
                "descricao": chk["descricao"],
                "aprovada": aprovada,
                "ocorrencias": len(linhas),
                "exemplos": linhas[:5],
            }
        )
        marca = "ok" if aprovada else f"{chk['severidade']} ({len(linhas)} ocorrências)"
        print(f"  [Qualidade] {chk['nome']:<28} {marca}")

    with db.conectar() as conn:
        for r in resultados:
            conn.execute(
                """
                INSERT INTO ops.qualidade_resultados
                    (execucao_id, checagem, severidade, aprovada, ocorrencias, detalhe)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    execucao_id,
                    r["checagem"],
                    r["severidade"],
                    r["aprovada"],
                    r["ocorrencias"],
                    json.dumps(r["exemplos"], default=str),
                ),
            )

    erros = [r for r in resultados if not r["aprovada"] and r["severidade"] == "ERRO"]
    avisos = [r for r in resultados if not r["aprovada"] and r["severidade"] == "AVISO"]

    diagnostico = None
    if (erros or avisos) and llm.llm_disponivel():
        falhas = json.dumps(erros + avisos, ensure_ascii=False, indent=2, default=str)
        resposta = llm.obter_llm().invoke(PROMPT_DIAGNOSTICO.format(falhas=falhas))
        diagnostico = llm.texto(resposta)

    return {
        "aprovado": not erros,
        "erros": [e["checagem"] for e in erros],
        "avisos": [a["checagem"] for a in avisos],
        "diagnostico": diagnostico,
    }
