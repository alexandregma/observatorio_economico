-- =============================================================
-- CONCEITOS DE BANCO DE DADOS - estudando com os dados do projeto
-- Rode UM bloco por vez: selecione do início ao fim do bloco e aperte F5.
-- Nada aqui altera seus dados: os testes que mexem em algo terminam
-- com ROLLBACK (desfazer).
-- =============================================================


-- -------------------------------------------------------------
-- CONCEITO 0: TIPOS DE DADOS (texto x número x data)
-- No raw, tudo é texto. No staging, cada coluna tem seu tipo.
-- pg_typeof() mostra o tipo de um valor.
-- -------------------------------------------------------------
SELECT valor, pg_typeof(valor) AS tipo_no_raw
FROM raw.bcb_observacoes LIMIT 3;

SELECT valor, pg_typeof(valor) AS tipo_no_staging
FROM staging.observacoes LIMIT 3;

-- Por que importa: compare texto com texto. Como texto, '9' é MAIOR que '10'
-- (compara letra por letra, e '9' vem depois de '1').
SELECT '9' > '10' AS comparando_texto, 9 > 10 AS comparando_numero;


-- -------------------------------------------------------------
-- CONCEITO 1: CHAVE PRIMÁRIA e UPSERT
-- A chave primária do raw é (codigo, data_ref): não pode existir
-- duas linhas da mesma série na mesma data.
-- -------------------------------------------------------------

-- 1a) Ver uma linha que já existe
SELECT * FROM raw.bcb_observacoes WHERE codigo = 433 ORDER BY carregado_em DESC LIMIT 1;

-- 1b) Tentar inserir uma duplicada: o banco RECUSA (erro de "duplicate key").
--     Troque a data abaixo pela data_ref que apareceu na consulta 1a.
INSERT INTO raw.bcb_observacoes (codigo, data_ref, valor) VALUES (433, '01/11/2026', '9.99');

-- 1c) UPSERT = INSERT + UPDATE: "se já existir, atualize".
--     É o que a Ingestão faz quando o Banco Central revisa um valor.
--     BEGIN/ROLLBACK: testa e desfaz, sem alterar seus dados.
BEGIN;
INSERT INTO raw.bcb_observacoes (codigo, data_ref, valor) VALUES (433, '01/11/2026', '9.99')
ON CONFLICT (codigo, data_ref) DO UPDATE SET valor = EXCLUDED.valor;
SELECT codigo, data_ref, valor FROM raw.bcb_observacoes WHERE codigo = 433 AND data_ref = '01/11/2026';
ROLLBACK;


-- -------------------------------------------------------------
-- CONCEITO 2: CARGA INCREMENTAL
-- Em vez de baixar 5 anos toda vez, a Ingestão pergunta:
-- "qual a última data que já tenho?" e busca só o que veio depois.
-- Esta é a mesma pergunta que ela faz ao banco:
-- -------------------------------------------------------------
SELECT c.apelido,
       max(to_date(r.data_ref, 'DD/MM/YYYY')) AS ultima_data_salva,
       count(*)                               AS linhas
FROM raw.bcb_observacoes r
JOIN ops.series_catalogo c USING (codigo)
GROUP BY c.apelido
ORDER BY c.apelido;


-- -------------------------------------------------------------
-- CONCEITO 3: FUNÇÕES DE JANELA (OVER)
-- Uma função de janela faz contas olhando para OUTRAS linhas,
-- sem juntar (agrupar) as linhas como o GROUP BY faz.
-- -------------------------------------------------------------

-- 3a) LAG = "valor da linha anterior". Variação do dólar dia a dia:
SELECT data,
       valor                                           AS cotacao_hoje,
       lag(valor) OVER (ORDER BY data)                 AS cotacao_dia_anterior,
       round((valor / lag(valor) OVER (ORDER BY data) - 1) * 100, 2) AS variacao_pct
FROM staging.observacoes
WHERE apelido = 'dolar'
ORDER BY data DESC
LIMIT 10;

-- 3b) Janela móvel de 12 linhas: IPCA acumulado em 12 meses.
--     Juros compostos: (1+a)(1+b)(1+c)... - 1.
--     Truque: multiplicar = somar logaritmos, e exp() desfaz o log.
SELECT data,
       valor AS ipca_mes,
       round((exp(sum(ln(1 + valor / 100))
             OVER (ORDER BY data ROWS BETWEEN 11 PRECEDING AND CURRENT ROW)) - 1) * 100, 2)
             AS ipca_12m_calculado_agora
FROM staging.observacoes
WHERE apelido = 'ipca'
ORDER BY data DESC
LIMIT 6;
-- Compare com a coluna ipca_12m de analytics.painel_mensal: tem que bater.

-- 3c) Diferença entre GROUP BY e janela:
--     GROUP BY junta as linhas (uma por ano)...
SELECT extract(year FROM data)::int AS ano, round(avg(valor), 2) AS dolar_medio_ano
FROM staging.observacoes WHERE apelido = 'dolar'
GROUP BY 1 ORDER BY 1;
--     ...a janela mantém cada linha e coloca a média do ano ao lado.
SELECT data, valor,
       round(avg(valor) OVER (PARTITION BY extract(year FROM data)), 2) AS media_do_ano
FROM staging.observacoes WHERE apelido = 'dolar'
ORDER BY data DESC LIMIT 5;


-- -------------------------------------------------------------
-- CONCEITO 4: TRANSAÇÃO (tudo ou nada)
-- BEGIN abre, COMMIT confirma, ROLLBACK desfaz.
-- A Transformação roda dentro de uma transação: se o segundo
-- arquivo SQL falhar, o primeiro também é desfeito.
-- -------------------------------------------------------------
BEGIN;
DELETE FROM analytics.painel_mensal;                       -- apaga tudo...
SELECT count(*) AS linhas_dentro_da_transacao FROM analytics.painel_mensal;  -- 0
ROLLBACK;                                                  -- ...e desfaz

SELECT count(*) AS linhas_depois_do_rollback FROM analytics.painel_mensal;   -- voltou tudo


-- -------------------------------------------------------------
-- CONCEITO 5: PERMISSÕES (usuário somente-leitura)
-- O Analista SQL e o Metabase usam o usuário agente_leitor.
-- SET ROLE "veste" esse usuário; RESET ROLE volta ao normal.
-- -------------------------------------------------------------

-- 5a) Como leitor, ler o analytics funciona:
SET ROLE agente_leitor;
SELECT count(*) FROM analytics.painel_mensal;
RESET ROLE;

-- 5b) Como leitor, apagar dá "permission denied":
SET ROLE agente_leitor;
DELETE FROM analytics.painel_mensal;
-- (depois do erro, rode a linha abaixo para voltar ao seu usuário)
RESET ROLE;

-- 5c) Como leitor, ver o schema ops também dá "permission denied":
SET ROLE agente_leitor;
SELECT * FROM ops.execucoes;
RESET ROLE;

-- 5d) Quem tem permissão em quê:
SELECT grantee AS usuario, table_schema AS schema, table_name AS tabela, privilege_type AS permissao
FROM information_schema.role_table_grants
WHERE grantee = 'agente_leitor'
ORDER BY 2, 3;



SELECT * FROM raw.bcb_observacoes LIMIT 10;


SELECT * FROM staging.observacoes WHERE apelido = 'dolar' ORDER BY data LIMIT 10;