"""ETAPA DE TRANSFORMAÇÃO

Roda, em ordem, os arquivos .sql de sql/transform (staging -> analytics)
dentro de uma única transação: ou tudo dá certo, ou nada muda.
É o mesmo papel que o dbt faz em projetos maiores.
"""
from .. import config, db


def executar() -> dict:
    arquivos = sorted((config.SQL_DIR / "transform").glob("*.sql"))
    with db.conectar() as conn:
        with conn.transaction():
            for arquivo in arquivos:
                conn.execute(arquivo.read_text(encoding="utf-8"))
                print(f"  [Transformação] {arquivo.name} ok")

    contagem = db.consultar(
        """
        SELECT 'staging.observacoes' AS tabela, count(*) AS linhas FROM staging.observacoes
        UNION ALL SELECT 'analytics.serie_mensal', count(*) FROM analytics.serie_mensal
        UNION ALL SELECT 'analytics.dolar_diario', count(*) FROM analytics.dolar_diario
        UNION ALL SELECT 'analytics.painel_mensal', count(*) FROM analytics.painel_mensal
        """
    )
    return {r["tabela"]: r["linhas"] for r in contagem}
