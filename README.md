# Observatório Econômico com Agentes de IA

Pipeline de **engenharia de dados** em Docker que coleta séries econômicas da
**API pública do Banco Central (SGS)**, organiza tudo em um **banco PostgreSQL**
em camadas e coloca um **time de agentes de IA** para operar e analisar esses dados.

> Projeto de portfólio: ingestão incremental, modelagem em camadas (raw → staging → analytics),
> qualidade de dados, orquestração com LangGraph e um agente Text-to-SQL com acesso somente-leitura.

---

## Organograma do time

```mermaid
flowchart TD
    U([Você / usuário])

    O["🧭 Orquestrador<br/><i>coordena o time e decide o que fazer em caso de falha</i><br/>LangGraph"]

    I["📥 Agente de Ingestão<br/><i>busca dados novos na API do BC</i><br/>Python, sem LLM"]
    T["🔧 Transformação<br/><i>raw → staging → analytics</i><br/>SQL"]
    Q["🛡️ Agente de Qualidade<br/><i>checagens SQL + diagnóstico</i><br/>regras + LLM"]
    E["📊 Agente Economista<br/><i>escreve o boletim do mês</i><br/>LLM"]
    A["💬 Agente Analista SQL<br/><i>responde perguntas consultando o banco</i><br/>LLM + tools"]

    API[(API Banco Central<br/>SGS)]
    DB[(PostgreSQL<br/>raw · staging · analytics · ops)]

    O --> I --> T --> Q
    Q -- aprovado --> E
    Q -- reprovado --> X[[Pipeline bloqueado<br/>+ diagnóstico]]
    API --> I
    I --> DB
    T --> DB
    Q --> DB
    E --> DB
    U -- pergunta --> A
    A -- "SELECT (usuário somente-leitura)" --> DB
    A -- resposta --> U
```

| Membro | Usa IA? | Papel |
|---|---|---|
| **Orquestrador** | não (regras) | Monta o fluxo no LangGraph. Para tudo se a ingestão falhar por completo ou se a Qualidade reprovar. |
| **Agente de Ingestão** | não | Carga incremental: busca só as datas novas, respeita o limite de 10 anos por consulta da API, tenta de novo em caso de erro e faz upsert quando o BC revisa um valor. |
| **Transformação** | não | Arquivos SQL em uma transação: tipa os dados (staging) e calcula indicadores (analytics). |
| **Agente de Qualidade** | sim (opcional) | 6 checagens em SQL. A regra decide se aprova; o LLM explica o problema em português. |
| **Agente Economista** | sim | Lê o painel validado e escreve um boletim em Markdown. Só usa números já calculados pelo SQL. |
| **Agente Analista SQL** | sim | Agente com ferramentas (`listar_tabelas`, `descrever_tabela`, `executar_sql`). Transforma pergunta em SQL, corrige o próprio erro e responde. |

**Decisão de arquitetura:** nem tudo é LLM. O que é previsível (buscar API, transformar,
validar) é código; a IA entra onde há linguagem: explicar, interpretar e conversar.
Isso deixa o pipeline mais barato, mais rápido e auditável.

---

## Dados

Séries do SGS (cadastradas em `ops.series_catalogo`; para incluir outra, basta inserir uma linha):

| Código | Apelido | Série | Periodicidade |
|---|---|---|---|
| 432 | `selic_meta` | Meta Selic (Copom), % a.a. | diária |
| 4189 | `selic_efetiva` | Selic acumulada no mês, anualizada base 252 | mensal |
| 433 | `ipca` | IPCA, variação mensal % | mensal |
| 189 | `igpm` | IGP-M, variação mensal % | mensal |
| 1 | `dolar` | Dólar comercial (venda), R$ | diária |

### Camadas do banco

```
raw.bcb_observacoes        texto puro, como veio da API (chave: série + data)
staging.observacoes        datas e números tipados
analytics.serie_mensal     cada série resumida por mês (média e fechamento)
analytics.dolar_diario     dólar dia a dia + variação %
analytics.painel_mensal    tabela principal: Selic, IPCA 12m, IGP-M 12m, juro real, dólar
ops.*                      catálogo, execuções, resultados de qualidade, boletins, perguntas
```

O **juro real** usa a fórmula de Fisher: `(1 + Selic) / (1 + IPCA 12m) − 1`.
O **IPCA 12 meses** é o produto composto dos últimos 12 meses, calculado com função de janela.

---

## Como rodar

Pré-requisito: **Docker Desktop** instalado e aberto.

```powershell
# 1. Configuração
copy .env.example .env          # (Linux/Mac: cp .env.example .env)

# 2. Sobe o banco (cria schemas, catálogo e usuário somente-leitura)
docker compose up -d db

# 3. Roda o time completo
docker compose run --rm app pipeline
```

Sem LLM configurado, o pipeline roda ingestão, transformação e qualidade, e pula o Economista.
Para ativar os agentes de IA, edite o `.env`:

```env
LLM_MODEL=google_genai:gemini-2.5-flash
GOOGLE_API_KEY=sua_chave
```

Também funciona com `anthropic:...`, `openai:...` ou `ollama:...` (local e grátis).

### Comandos

```powershell
docker compose run --rm app pipeline                                   # time completo
docker compose run --rm app chat                                       # conversar com o Analista SQL
docker compose run --rm app perguntar "qual foi o juro real médio em 2025?"
docker compose run --rm app status                                     # últimas execuções e checagens
docker compose run --rm app grafo                                      # fluxo do Orquestrador em Mermaid
docker compose --profile bi up -d                                      # Metabase em http://localhost:3000
```

Na primeira vez o `app` demora alguns minutos porque o Docker constrói a imagem.

Conexão do banco para DBeaver/pgAdmin/Power BI: `localhost:5432`, banco `observatorio`,
usuário `obs_admin`, senha a do `.env`.

### Perguntas para testar o Analista SQL

- Qual foi o juro real médio em 2025?
- Em que mês dos últimos 5 anos a Selic esteve mais alta?
- Quantos dias o dólar subiu mais de 2% num único dia?
- Compare o IPCA e o IGP-M acumulados em 12 meses no último mês disponível.

---

## Estrutura

```
observatorio-economico/
├── docker-compose.yml          Postgres + app + Metabase (opcional)
├── .env.example
├── sql/
│   ├── init/                   roda na criação do banco
│   │   ├── 01_schemas.sql      schemas, catálogo, tabelas de operação
│   │   └── 02_usuario_leitor.sh  usuário somente-leitura dos agentes
│   └── transform/              roda a cada pipeline (em transação)
│       ├── 01_staging.sql
│       └── 02_analytics.sql
└── app/
    ├── Dockerfile
    ├── requirements.txt
    └── src/
        ├── main.py             linha de comando
        ├── config.py · db.py · llm.py
        ├── bcb.py              cliente da API do Banco Central
        └── agentes/
            ├── orquestrador.py   grafo LangGraph
            ├── ingestao.py
            ├── transformacao.py
            ├── qualidade.py
            ├── economista.py
            └── analista_sql.py
```

## Segurança

- O Analista SQL conecta com `agente_leitor`: só pode ler `staging` e `analytics`, em transação
  somente-leitura e com limite de 15 s por consulta. Além disso, a ferramenta recusa qualquer
  comando que não seja `SELECT`/`WITH` e limita o resultado a 200 linhas.
- Toda pergunta e todo SQL executado ficam registrados em `ops.perguntas_analista` (auditoria).
- Senhas e chaves ficam no `.env`, que está no `.gitignore`.

## Aprendizados

### O dólar subiu 9% em um dia: erro no dado ou evento real?

Na segunda execução, o **Agente de Qualidade** emitiu um aviso: o dólar variou **9,19% em 26/10/2026**,
acima do limite de 7% da checagem `salto_anormal_do_dolar`. Com o LLM ligado, o agente também
escreveu um diagnóstico em português e sugeriu, entre as opções, "corrigir o registro manualmente no Postgres".

Investiguei antes de mexer em qualquer coisa:

1. Consultei os dias vizinhos em `analytics.dolar_diario`: não havia buraco na série, a variação era de fato de um dia útil para o outro.
2. Confrontei com o noticiário: 26/10/2026 foi o dia seguinte ao segundo turno da eleição presidencial, e o dólar teve forte alta no mercado.
3. A diferença entre os 9,19% da série do Banco Central e a alta noticiada no fechamento do mercado vem da forma de medir (série oficial x fechamento do dia).

**Decisão:** o dado foi mantido. Era um movimento real de mercado.

**Lições:**
- **A camada raw não se corrige à mão.** Ela é o registro fiel da fonte; se eu tivesse seguido a sugestão, teria apagado um dado verdadeiro.
- **Saltos são AVISO, não ERRO.** A checagem alerta sem travar o pipeline, porque eventos extremos acontecem.
- **A IA explica, a decisão é humana.** O diagnóstico do agente acelerou a investigação, mas a conclusão exigiu checar a fonte.

## Próximos passos (ideias)

- Agendar o `pipeline` diariamente (cron, n8n ou Airflow).
- Trocar a transformação por dbt, com testes.
- Expor o Analista SQL via API (FastAPI) ou num bot de WhatsApp/Telegram.
- Novas séries: CDI, desemprego (PNAD), resultado fiscal.

Fonte dos dados: [Banco Central do Brasil – Dados Abertos](https://dadosabertos.bcb.gov.br) (licença ODbL).
