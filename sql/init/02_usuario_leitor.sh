#!/bin/bash
# Cria o usuário somente-leitura usado pelo Agente Analista SQL.
# Boa prática: um agente que escreve SQL nunca deve ter permissão de alterar dados.
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    DO \$\$
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'agente_leitor') THEN
            CREATE ROLE agente_leitor LOGIN PASSWORD '${LEITOR_PASSWORD:-leitor_123}';
        END IF;
    END
    \$\$;

    -- Só leitura, com limite de tempo por consulta
    ALTER ROLE agente_leitor SET default_transaction_read_only = on;
    ALTER ROLE agente_leitor SET statement_timeout = '15s';

    GRANT CONNECT ON DATABASE "$POSTGRES_DB" TO agente_leitor;
    GRANT USAGE ON SCHEMA staging, analytics TO agente_leitor;
    GRANT SELECT ON ALL TABLES IN SCHEMA staging, analytics TO agente_leitor;

    -- As tabelas de staging/analytics são recriadas a cada execução:
    -- os privilégios padrão garantem que o leitor continue enxergando.
    ALTER DEFAULT PRIVILEGES FOR ROLE "$POSTGRES_USER" IN SCHEMA staging, analytics
        GRANT SELECT ON TABLES TO agente_leitor;
EOSQL
