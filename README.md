# Conexión América — Persistência Poliglota com MongoDB e Neo4j

Projeto final, em dupla, da disciplina de **Banco de Dados NoSQL** (3º semestre — Ciência de Dados e Inteligência Artificial, Centro Universitário Senac-RS, 2026/2).

**Autores:** Pedro Cordeiro Júnior e Thiago Barbosa · **Professor:** Lucas G. F. Alves

📄 [Relatório técnico](docs/Trabalho_Final_Banco_de_Dados_no_SQL.pdf) · 📊 [Apresentação](docs/apresentacao_final_conexion_america.pptx.pdf)

> **Versão publicada após triagem de segurança.** Antes de tornar o repositório público, revisamos o código e o histórico de commits: não há credenciais, chaves de API, endereços das instâncias em nuvem nem dados reais de alunos ou professores. Para executar o projeto, é preciso criar suas próprias contas no MongoDB Atlas, no Neo4j AuraDB e no Google AI Studio (ver [Como executar](#como-executar)).

O projeto simula a camada pedagógica de uma escola de idiomas online com aulas 1-on-1 (inglês e espanhol), inspirada na escola **Conexión América**. **Todos os dados são sintéticos**: nenhum dado real de alunos ou professores da escola é usado.

## Arquitetura

* **MongoDB Atlas (documental — coleção `diarios_aula`):** um documento por aula, com o feedback do professor e a avaliação do aluno aninhados. Usado no histórico do aluno, no alerta de retenção e no ranking de professores.
* **Neo4j AuraDB (grafo):** nós `Aluno`, `Professor`, `Topico`, `Interesse` e `Escola`. Usado na recomendação de professor por interesses em comum e no diagnóstico de pré-requisitos gramaticais.
* **Google Gemini:** recebe o dossiê do aluno (Neo4j + MongoDB) e gera um plano de aula de 50 minutos. Se a API falhar, o sistema tenta outro modelo e, por último, monta um plano de contingência a partir dos próprios dados.
* **Supabase (PostgreSQL):** origem prevista em produção para cadastros e agendamentos. Neste trabalho ela é **simulada** pelo gerador sintético; os campos `supabase_aluno_id` e `supabase_prof_id` indicam essa origem.

## Estrutura

```
src/
├── config/database.py          # conexões com MongoDB Atlas e Neo4j AuraDB (.env)
├── seed/populate_db.py         # gerador sintético (Faker, seed 42) e carga dos dois bancos
├── crud/operations.py          # CRUD de diários, com reflexo no grafo
├── queries/analytics.py        # 5 consultas (MongoDB, Cypher e híbrida)
└── ai_assistant/lesson_planner.py  # dossiê híbrido + Gemini com fallback
app.py                          # Painel do Professor (Streamlit) para a demonstração
docs/
├── Trabalho_Final_Banco_de_Dados_no_SQL.pdf      # relatório técnico (modelo SBC)
└── apresentacao_final_conexion_america.pptx.pdf  # slides da apresentação

```

## Como executar

1. Crie o ambiente virtual e instale as dependências:
   ```bash
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1      # Windows (PowerShell)
   # source .venv/bin/activate       # Linux / macOS
   pip install -r requirements.txt
   ```
2. Copie `.env.example` para `.env` e preencha as credenciais do Atlas, do AuraDB e do Gemini. Gere um sal novo para `ANON_SALT`:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
3. Rode os módulos **a partir da raiz do projeto**, com `python -m` (os imports usam `src.`):
   ```bash
   python -m src.seed.populate_db           # 1. cria a base sintética (apaga a anterior)
   python -m src.queries.analytics          # 2. executa as 5 consultas
   python -m src.crud.operations            # 3. testa o CRUD com um aluno de teste
   python -m src.queries.analytics          # 4. as médias devem continuar iguais às do passo 2
   python -m src.ai_assistant.lesson_planner  # 5. gera o plano de aula do aluno usr_001
   ```
4. Para a demonstração, abra o painel (também a partir da raiz):
   ```bash
   streamlit run app.py
   ```
   O painel só chama as funções acima: registrar aula, alertas e ranking, perfil do aluno e plano de aula.

## Dados sintéticos e cenário de teste

O seed usa sementes fixas, então toda execução gera os mesmos dados: 4 professores, 7 tópicos em duas trilhas de pré-requisitos, 5 interesses, 15 alunos e 45 aulas nos últimos 60 dias. O aluno `usr_001` foi **plantado** com notas baixas para validar o alerta de retenção e o plano de aula. Todo diário leva o campo `origem: "sintetico"`.

## Segurança e LGPD

* Credenciais ficam só no `.env`, que não vai para o Git (`.gitignore`). O repositório publica apenas o `.env.example`, sem valores reais.
* Os IDs de origem passam por SHA-256 com sal secreto (`ANON_SALT`), como passariam com dados reais. Isso é **pseudonimização**, não anonimização: quem conhece o sal consegue recalcular os IDs.
* As conexões usam TLS. No MongoDB, o `certifi` fornece a cadeia de certificados (`tlsCAFile=certifi.where()`). No Neo4j, o recomendado é `neo4j+s://`, que valida o certificado. Durante o desenvolvimento no Windows usamos `neo4j+ssc://` para contornar um erro de certificado (seção 4 do relatório); esse modo criptografa a conexão, mas **não** valida o certificado, então não deve ser usado em produção.
* O seed só roda com `MODO_OPERACAO=HOMOLOGACAO`.

## Limitações

Create e Delete escrevem nos dois bancos sem transação conjunta; falhas no grafo ficam marcadas como `sync_grafo: "pendente"`, sem rotina de reprocessamento. Não há índices nem restrições de unicidade criados, o que seria necessário com volume real. Os detalhes e a evolução proposta estão no relatório técnico.