"""AGENTE DE INGESTÃO

Função: trazer os dados novos da API do Banco Central para a camada raw.

- Carga incremental: para cada série, descobre a última data já salva e
  busca só o que veio depois (na primeira vez, busca ANOS_HISTORICO anos).
- Upsert: se o BC revisar um valor antigo, a linha é atualizada.
- Falha isolada: se uma série der erro, as outras continuam.

Este agente é determinístico (não usa LLM). Nem toda etapa precisa de IA:
buscar dados de uma API é trabalho de código, que é previsível e barato.
"""
from datetime import date, timedelta

from .. import bcb, config, db


def _ultima_data(codigo: int) -> date | None:
    linhas = db.consultar(
        """
        SELECT max(to_date(data_ref, 'DD/MM/YYYY')) AS ultima
        FROM raw.bcb_observacoes WHERE codigo = %s
        """,
        (codigo,),
    )
    return linhas[0]["ultima"]


def _salvar(codigo: int, registros: list[dict], execucao_id: int) -> int:
    if not registros:
        return 0
    with db.conectar() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO raw.bcb_observacoes (codigo, data_ref, valor, execucao_id)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (codigo, data_ref) DO UPDATE
                    SET valor = EXCLUDED.valor,
                        execucao_id = EXCLUDED.execucao_id,
                        carregado_em = now()
                """,
                [(codigo, r.get("data"), r.get("valor"), execucao_id) for r in registros],
            )
    return len(registros)


def executar(execucao_id: int) -> dict:
    series = db.consultar(
        "SELECT codigo, apelido, periodicidade FROM ops.series_catalogo WHERE ativo ORDER BY codigo"
    )
    hoje = date.today()
    resultado = {"series": {}, "total_linhas": 0, "series_com_erro": []}

    for s in series:
        ultima = _ultima_data(s["codigo"])
        if ultima:
            # Séries mensais: rebusca os 3 últimos meses para pegar revisões do BC
            recuo = timedelta(days=90) if s["periodicidade"] == "mensal" else timedelta(days=1)
            inicio = ultima - recuo + timedelta(days=1)
        else:
            inicio = hoje.replace(year=hoje.year - config.ANOS_HISTORICO)

        try:
            registros = bcb.buscar_serie(s["codigo"], inicio, hoje)
            n = _salvar(s["codigo"], registros, execucao_id)
            resultado["series"][s["apelido"]] = {"linhas": n, "desde": inicio.isoformat()}
            resultado["total_linhas"] += n
            print(f"  [Ingestão] {s['apelido']:<14} {n:>6} linhas (desde {inicio:%d/%m/%Y})")
        except bcb.ErroAPI as erro:
            resultado["series"][s["apelido"]] = {"erro": str(erro)}
            resultado["series_com_erro"].append(s["apelido"])
            print(f"  [Ingestão] {s['apelido']:<14} ERRO: {erro}")

    resultado["todas_falharam"] = len(resultado["series_com_erro"]) == len(series)
    return resultado
