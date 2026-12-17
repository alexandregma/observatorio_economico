-- =============================================================
-- Consultas para explorar o banco pelo VS Code.
-- Selecione UMA consulta (do SELECT até o ;) e aperte F5.
-- =============================================================


-- 1) Quais séries o pipeline acompanha
SELECT * FROM ops.series_catalogo;


-- 2) Quantas linhas existem em cada camada
SELECT 'raw' AS camada, count(*) AS linhas FROM raw.bcb_observacoes
UNION ALL SELECT 'staging', count(*) FROM staging.observacoes
UNION ALL SELECT 'analytics.painel_mensal', count(*) FROM analytics.painel_mensal;


-- 3) Painel mensal: os últimos 12 meses
SELECT *
FROM analytics.painel_mensal
ORDER BY mes DESC
LIMIT 12;


-- 4) Investigar o aviso de qualidade: o dia em que o dólar saltou mais de 7%
SELECT *
FROM analytics.dolar_diario
WHERE abs(variacao_dia_pct) > 7;


-- 5) Contexto do salto: 5 dias antes e 5 dias depois
--    (olhe se faltam dias úteis no meio, o que indicaria buraco no dado)
WITH salto AS (
    SELECT data FROM analytics.dolar_diario WHERE abs(variacao_dia_pct) > 7 LIMIT 1
)
SELECT d.*
FROM analytics.dolar_diario d, salto s
WHERE d.data BETWEEN s.data - 7 AND s.data + 7
ORDER BY d.data;


-- 6) Juro real: quando foi mais alto e mais baixo
(SELECT 'maior' AS tipo, mes, selic_meta, ipca_12m, juro_real_12m
 FROM analytics.painel_mensal WHERE juro_real_12m IS NOT NULL
 ORDER BY juro_real_12m DESC LIMIT 1)
UNION ALL
(SELECT 'menor', mes, selic_meta, ipca_12m, juro_real_12m
 FROM analytics.painel_mensal WHERE juro_real_12m IS NOT NULL
 ORDER BY juro_real_12m ASC LIMIT 1);


-- 7) Média anual dos indicadores
SELECT
    extract(year FROM mes)::int     AS ano,
    round(avg(selic_meta), 2)       AS selic_media,
    round(avg(juro_real_12m), 2)    AS juro_real_medio,
    round(avg(dolar_medio), 4)      AS dolar_medio
FROM analytics.painel_mensal
GROUP BY 1
ORDER BY 1;


-- 8) Histórico de execuções do pipeline
SELECT id, iniciado_em, finalizado_em, status
FROM ops.execucoes
ORDER BY id DESC;


-- 9) Resultado das checagens de qualidade da última execução
SELECT checagem, severidade, aprovada, ocorrencias, detalhe
FROM ops.qualidade_resultados
WHERE execucao_id = (SELECT max(id) FROM ops.execucoes)
ORDER BY id;
