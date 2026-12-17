-- =============================================================
-- STAGING: limpa e tipa os dados brutos.
-- Texto 'dd/mm/aaaa' vira DATE, texto '10.50' vira NUMERIC.
-- Linhas com valor inválido ficam de fora aqui; o Agente de
-- Qualidade conta e reporta essas linhas a partir da camada raw.
-- =============================================================

DROP TABLE IF EXISTS staging.observacoes;

CREATE TABLE staging.observacoes AS
SELECT
    r.codigo,
    c.apelido,
    c.periodicidade,
    to_date(r.data_ref, 'DD/MM/YYYY')  AS data,
    r.valor::NUMERIC                    AS valor,
    r.carregado_em
FROM raw.bcb_observacoes r
JOIN ops.series_catalogo c USING (codigo)
WHERE r.valor ~ '^-?[0-9]+(\.[0-9]+)?$'
  AND r.data_ref ~ '^[0-9]{2}/[0-9]{2}/[0-9]{4}$';

CREATE INDEX ON staging.observacoes (apelido, data);

COMMENT ON TABLE staging.observacoes IS
    'Observações das séries do Banco Central, limpas e tipadas. Uma linha por série por data.';
