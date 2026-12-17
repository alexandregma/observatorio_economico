-- =============================================================
-- ANALYTICS: indicadores prontos para análise.
-- =============================================================

-- 1) Cada série resumida por mês (média e fechamento do mês)
DROP TABLE IF EXISTS analytics.serie_mensal CASCADE;

CREATE TABLE analytics.serie_mensal AS
SELECT
    apelido,
    date_trunc('month', data)::DATE                  AS mes,
    round(avg(valor), 4)                             AS media,
    (array_agg(valor ORDER BY data DESC))[1]         AS fechamento,
    count(*)                                         AS n_observacoes
FROM staging.observacoes
GROUP BY apelido, date_trunc('month', data);

COMMENT ON TABLE analytics.serie_mensal IS
    'Uma linha por série por mês. media = média do mês; fechamento = último valor do mês.';

-- 2) Dólar dia a dia, com variação diária
DROP TABLE IF EXISTS analytics.dolar_diario;

CREATE TABLE analytics.dolar_diario AS
SELECT
    data,
    valor AS cotacao,
    round((valor / lag(valor) OVER (ORDER BY data) - 1) * 100, 4) AS variacao_dia_pct
FROM staging.observacoes
WHERE apelido = 'dolar';

COMMENT ON TABLE analytics.dolar_diario IS
    'Cotação diária do dólar comercial (venda, R$/US$) e variação % em relação ao dia útil anterior.';

-- 3) Painel mensal: a tabela principal para análises e para o Economista
DROP TABLE IF EXISTS analytics.painel_mensal;

CREATE TABLE analytics.painel_mensal AS
WITH pivot AS (
    SELECT
        mes,
        max(fechamento) FILTER (WHERE apelido = 'selic_meta')    AS selic_meta,
        max(fechamento) FILTER (WHERE apelido = 'selic_efetiva') AS selic_efetiva,
        max(fechamento) FILTER (WHERE apelido = 'ipca')          AS ipca_mes,
        max(fechamento) FILTER (WHERE apelido = 'igpm')          AS igpm_mes,
        max(media)      FILTER (WHERE apelido = 'dolar')         AS dolar_medio,
        max(fechamento) FILTER (WHERE apelido = 'dolar')         AS dolar_fechamento
    FROM analytics.serie_mensal
    GROUP BY mes
),
acumulados AS (
    SELECT
        *,
        -- IPCA acumulado em 12 meses: produto de (1 + taxa) nos últimos 12 meses
        CASE WHEN count(ipca_mes) OVER w12 = 12
             THEN (exp(sum(ln(1 + ipca_mes / 100)) OVER w12) - 1) * 100 END AS ipca_12m,
        CASE WHEN count(igpm_mes) OVER w12 = 12
             THEN (exp(sum(ln(1 + igpm_mes / 100)) OVER w12) - 1) * 100 END AS igpm_12m,
        (dolar_fechamento / lag(dolar_fechamento) OVER (ORDER BY mes) - 1) * 100 AS dolar_var_mes,
        (dolar_fechamento / lag(dolar_fechamento, 12) OVER (ORDER BY mes) - 1) * 100 AS dolar_var_12m
    FROM pivot
    WINDOW w12 AS (ORDER BY mes ROWS BETWEEN 11 PRECEDING AND CURRENT ROW)
)
SELECT
    mes,
    selic_meta,
    selic_efetiva,
    ipca_mes,
    round(ipca_12m, 2)                                                  AS ipca_12m,
    igpm_mes,
    round(igpm_12m, 2)                                                  AS igpm_12m,
    -- Juro real ex-post: Selic meta descontada da inflação de 12 meses (fórmula de Fisher)
    round(((1 + selic_meta / 100) / (1 + ipca_12m / 100) - 1) * 100, 2) AS juro_real_12m,
    round(dolar_medio, 4)                                               AS dolar_medio,
    dolar_fechamento,
    round(dolar_var_mes, 2)                                             AS dolar_var_mes,
    round(dolar_var_12m, 2)                                             AS dolar_var_12m
FROM acumulados
ORDER BY mes;

COMMENT ON TABLE analytics.painel_mensal IS
    'Painel macroeconômico mensal: Selic, IPCA, IGP-M (mês e 12 meses), juro real e dólar. Uma linha por mês.';
COMMENT ON COLUMN analytics.painel_mensal.mes            IS 'Primeiro dia do mês de referência';
COMMENT ON COLUMN analytics.painel_mensal.selic_meta     IS 'Meta Selic no fim do mês (% a.a.)';
COMMENT ON COLUMN analytics.painel_mensal.selic_efetiva  IS 'Selic efetiva acumulada no mês, anualizada base 252 (% a.a.)';
COMMENT ON COLUMN analytics.painel_mensal.ipca_mes       IS 'IPCA do mês (%)';
COMMENT ON COLUMN analytics.painel_mensal.ipca_12m       IS 'IPCA acumulado em 12 meses (%)';
COMMENT ON COLUMN analytics.painel_mensal.igpm_mes       IS 'IGP-M do mês (%)';
COMMENT ON COLUMN analytics.painel_mensal.igpm_12m       IS 'IGP-M acumulado em 12 meses (%)';
COMMENT ON COLUMN analytics.painel_mensal.juro_real_12m  IS 'Juro real ex-post: (1+Selic meta)/(1+IPCA 12m)-1 (%)';
COMMENT ON COLUMN analytics.painel_mensal.dolar_medio    IS 'Dólar médio do mês (R$)';
COMMENT ON COLUMN analytics.painel_mensal.dolar_fechamento IS 'Dólar no último dia útil do mês (R$)';
COMMENT ON COLUMN analytics.painel_mensal.dolar_var_mes  IS 'Variação % do dólar no mês';
COMMENT ON COLUMN analytics.painel_mensal.dolar_var_12m  IS 'Variação % do dólar em 12 meses';
