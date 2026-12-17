# Próximos passos - Observatório Econômico

Marque com `x` dentro dos colchetes conforme for concluindo: `- [x]`

## 1. Ambiente
- [x] Docker Desktop instalado
- [x] Projeto em `C:\Users\alexa\Documents\observatorio-economico`
- [x] Banco subiu (`docker compose up -d db`)
- [x] Primeiro pipeline com dados reais do Banco Central (execução #1: sucesso)
- [x] Extensão PostgreSQL instalada no VS Code
- [x] Conectar a extensão ao banco (ver "Como conectar" no fim deste arquivo)

## 2. Explorar o banco
- [x] Abrir `sql/consultas/exploracao.sql` e rodar as consultas, uma por vez
- [x] Entender as camadas: `raw` -> `staging` -> `analytics` -> `ops`
- [x] Ver o painel mensal (`analytics.painel_mensal`) com os dados reais

## 3. Investigar o aviso de qualidade
- [x] Rodar a consulta "salto anormal do dólar" do arquivo de consultas
- [x] Descobrir se é erro do dado ou um evento real (evento real: 26/10/2026, pós 2º turno)
- [x] Anotar a conclusão no README (seção "Aprendizados")

## 4. Ligar a IA (Gemini, gratuito)
- [x] Criar chave em aistudio.google.com -> Get API key
- [x] No `.env`: `LLM_MODEL=google_genai:gemini-2.5-flash` e `GOOGLE_API_KEY=...`
- [x] Rodar `docker compose run --rm app pipeline` de novo
- [x] Ler o boletim gerado em `output/boletim_AAAA-MM-DD.md`
- [ ] Conversar com o Analista SQL: `docker compose run --rm app chat`
- [ ] Testar as 4 perguntas de exemplo do README

## 5. Visualização (Metabase)
- [ ] Subir o Metabase: `docker compose --profile bi up -d metabase`
- [ ] Abrir http://localhost:3000 e criar a conta de administrador
- [ ] Conectar o banco (host `db`, usuário `agente_leitor`, senha `leitor_123`)
- [ ] Criar as perguntas: Selic x IPCA 12m, juro real, dólar mensal, cartões de indicadores
- [ ] Montar o dashboard "Observatório Econômico"
- [ ] Tirar prints para o README

## 6. Publicar no GitHub
- [x] Criar repositório `observatorio-economico` no GitHub
- [x] Conferir que o `.env` NÃO vai junto (está no .gitignore)
- [x] `git init` -> `git add .` -> `git commit` -> `git push`
- [ ] Adicionar prints no README: terminal do pipeline, boletim, Power BI, organograma
- [ ] Fixar o repositório no perfil do GitHub
- [ ] Post no LinkedIn contando o projeto (e a história do aviso do dólar)

## 7. Evoluções (opcional)
- [ ] Economista: avisar quando o último mês ainda está incompleto (hoje ele diz "fechou o mês")
- [ ] Agendar o pipeline diário (n8n ou Agendador de Tarefas do Windows)
- [ ] Novas séries no catálogo: CDI, desemprego
- [ ] Trocar a transformação SQL por dbt
- [ ] Analista SQL respondendo pelo WhatsApp ou Telegram

---

## Como conectar a extensão PostgreSQL ao banco

O Docker Desktop precisa estar aberto e o banco rodando (`docker compose up -d db`).

1. `Ctrl + Shift + P` -> digite **PostgreSQL: Add Connection**
2. Preencha:
   - Host: `localhost`
   - Usuário: `obs_admin`
   - Senha: `obs_admin_123`
   - Porta: `5432`
   - SSL: **Standard Connection**
   - Banco: `observatorio`
   - Nome da conexão: `Observatório`
3. Abra `sql/consultas/exploracao.sql`
4. `Ctrl + Shift + P` -> **PostgreSQL: Select Connection** -> Observatório -> observatorio
5. Selecione uma consulta e aperte **F5** para rodar

## Comandos do dia a dia

```powershell
docker compose up -d db                  # liga o banco
docker compose run --rm app pipeline     # roda o time completo
docker compose run --rm app status       # últimas execuções
docker compose run --rm app chat         # conversa com o Analista SQL
docker compose down                      # desliga tudo (os dados ficam salvos)
```
