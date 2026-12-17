-- =============================================================
-- Estrutura do banco. Roda automaticamente na primeira vez que o
-- container do Postgres sobe.
--   raw       -> dados brutos, do jeito que vieram da API
--   staging   -> dados limpos e tipados
--   analytics -> tabelas prontas para análise (indicadores)
--   ops       -> operação: catálogo, execuções, qualidade, boletins
-- =============================================================

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS analytics;
CREATE SCHEMA IF NOT EXISTS ops;

-- Catálogo: quais séries do SGS/Banco Central o pipeline acompanha
CREATE TABLE IF NOT EXISTS ops.series_catalogo (
    codigo         INTEGER PRIMARY KEY,
    apelido        TEXT NOT NULL UNIQUE,
    nome           TEXT NOT NULL,
    unidade        TEXT NOT NULL,
    periodicidade  TEXT NOT NULL CHECK (periodicidade IN ('diaria', 'mensal')),
    valor_min      NUMERIC,           -- faixa plausível (usada pelo Agente de Qualidade)
    valor_max      NUMERIC,
    ativo          BOOLEAN NOT NULL DEFAULT TRUE
);

INSERT INTO ops.series_catalogo (codigo, apelido, nome, unidade, periodicidade, valor_min, valor_max) VALUES
    (432,  'selic_meta',    'Meta da taxa Selic definida pelo Copom',          '% a.a.',  'diaria', 0,   50),
    (4189, 'selic_efetiva', 'Selic acumulada no mês, anualizada (base 252)',   '% a.a.',  'mensal', 0,   50),
    (433,  'ipca',          'IPCA - variação mensal',                          '% a.m.',  'mensal', -5,  10),
    (189,  'igpm',          'IGP-M - variação mensal',                         '% a.m.',  'mensal', -10, 15),
    (1,    'dolar',         'Dólar comercial (venda) - PTAX livre',            'R$/US$',  'diaria', 1,   15)
ON CONFLICT (codigo) DO NOTHING;

-- Dados brutos: texto puro, exatamente como a API devolveu
CREATE TABLE IF NOT EXISTS raw.bcb_observacoes (
    codigo        INTEGER NOT NULL REFERENCES ops.series_catalogo(codigo),
    data_ref      TEXT    NOT NULL,   -- 'dd/mm/aaaa'
    valor         TEXT,
    execucao_id   INTEGER,
    carregado_em  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (codigo, data_ref)
);

-- Cada vez que o Orquestrador roda o pipeline
CREATE TABLE IF NOT EXISTS ops.execucoes (
    id             SERIAL PRIMARY KEY,
    iniciado_em    TIMESTAMPTZ NOT NULL DEFAULT now(),
    finalizado_em  TIMESTAMPTZ,
    status         TEXT NOT NULL DEFAULT 'rodando',  -- rodando | sucesso | falha
    resumo         JSONB
);

-- Resultado de cada checagem do Agente de Qualidade
CREATE TABLE IF NOT EXISTS ops.qualidade_resultados (
    id             SERIAL PRIMARY KEY,
    execucao_id    INTEGER REFERENCES ops.execucoes(id),
    checagem       TEXT NOT NULL,
    severidade     TEXT NOT NULL CHECK (severidade IN ('ERRO', 'AVISO')),
    aprovada       BOOLEAN NOT NULL,
    ocorrencias    INTEGER NOT NULL DEFAULT 0,
    detalhe        JSONB,
    criado_em      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Boletins escritos pelo Agente Economista
CREATE TABLE IF NOT EXISTS ops.boletins (
    id             SERIAL PRIMARY KEY,
    execucao_id    INTEGER REFERENCES ops.execucoes(id),
    mes_referencia DATE,
    conteudo       TEXT NOT NULL,
    criado_em      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Histórico de perguntas feitas ao Agente Analista SQL
CREATE TABLE IF NOT EXISTS ops.perguntas_analista (
    id             SERIAL PRIMARY KEY,
    pergunta       TEXT NOT NULL,
    consultas_sql  JSONB,
    resposta       TEXT,
    criado_em      TIMESTAMPTZ NOT NULL DEFAULT now()
);
