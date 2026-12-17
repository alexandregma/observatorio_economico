"""AGENTE ECONOMISTA

Função: ler o painel mensal e escrever um boletim econômico curto, como
um economista de banco faria para os clientes.

Ele só recebe números já calculados e validados pelo pipeline. Isso evita
que a IA "invente" dados: a conta é do SQL, a interpretação é do agente.
"""
from datetime import date

from .. import config, db, llm

PROMPT = """Você é o economista-chefe de um observatório econômico brasileiro.
Escreva o BOLETIM ECONÔMICO do mês com base SOMENTE nos dados abaixo
(últimos 13 meses do painel, valores em %; dólar em R$).

Regras:
- Use apenas os números da tabela. Não invente dados nem eventos.
- Estrutura em Markdown:
  # Boletim Econômico - <mês/ano do último dado>
  ## Resumo (3 frases)
  ## Juros (Selic e juro real)
  ## Inflação (IPCA e IGP-M, no mês e em 12 meses)
  ## Câmbio (dólar)
  ## O que observar nos próximos meses
- Cite os números com 2 casas decimais e compare com 12 meses antes.
- Linguagem clara, para quem não é economista. Máximo de 350 palavras.
- Se algum campo estiver vazio, diga que o dado ainda não foi divulgado.

Dados (do mais antigo para o mais recente):
{tabela}
"""


def _tabela_markdown(linhas: list[dict]) -> str:
    if not linhas:
        return "(sem dados)"
    colunas = list(linhas[0].keys())
    saida = ["| " + " | ".join(colunas) + " |", "|" + "---|" * len(colunas)]
    for linha in linhas:
        saida.append("| " + " | ".join("" if v is None else str(v) for v in linha.values()) + " |")
    return "\n".join(saida)


def executar(execucao_id: int) -> dict:
    linhas = db.consultar(
        """
        SELECT mes, selic_meta, ipca_mes, ipca_12m, igpm_mes, igpm_12m,
               juro_real_12m, dolar_fechamento, dolar_var_mes, dolar_var_12m
        FROM (SELECT * FROM analytics.painel_mensal ORDER BY mes DESC LIMIT 13) t
        ORDER BY mes
        """
    )
    if not linhas:
        return {"gerado": False, "motivo": "painel vazio"}

    resposta = llm.obter_llm(temperatura=0.4).invoke(PROMPT.format(tabela=_tabela_markdown(linhas)))
    boletim = llm.texto(resposta)
    mes_ref = linhas[-1]["mes"]

    db.executar(
        "INSERT INTO ops.boletins (execucao_id, mes_referencia, conteudo) VALUES (%s, %s, %s)",
        (execucao_id, mes_ref, boletim),
    )
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    arquivo = config.OUTPUT_DIR / f"boletim_{date.today():%Y-%m-%d}.md"
    arquivo.write_text(boletim, encoding="utf-8")
    print(f"  [Economista] boletim salvo em {arquivo}")
    return {"gerado": True, "arquivo": str(arquivo), "mes_referencia": str(mes_ref)}
