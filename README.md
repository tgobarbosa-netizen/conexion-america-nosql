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

## Como conectar a base de outra escola

O projeto não depende do Supabase. O que ele precisa é que os dados da outra escola cheguem no formato do documento `diarios_aula` e que alunos, professores e tópicos existam no grafo. A ligação entre os dois bancos são os IDs de aluno e professor vindos do sistema de origem. Os campos se chamam `supabase_aluno_id` e `supabase_prof_id` por causa da Conexión América, mas guardam o ID de qualquer sistema. Numa próxima versão, o ideal seria renomear para `origem_aluno_id` e `origem_prof_id`.

### 1. Dados mínimos que a outra escola precisa ter

| Campo no projeto | Para que serve | Obrigatório? |
| :--- | :--- | :--- |
| `supabase_aluno_id`, `supabase_prof_id` | ligar o diário (MongoDB) aos nós do grafo (Neo4j) | sim |
| `idioma`, `data`, `topico_principal` | histórico, ranking e trilha de pré-requisitos | sim |
| `avaliacao_aluno.nota_aula`, `nota_professor`, `nota_conteudo`, `nota_escola_plataforma` | alerta de retenção (Q1), ranking (Q2) e regra DOMINA / TEM_DIFICULDADE do grafo | sim, no código atual |
| `feedback_professor` e `comentario` | dossiê do aluno e plano de aula com IA | não, mas o plano fica mais pobre sem eles |
| interesses do aluno e especialidades do professor | recomendação por afinidade (Q3) | não, mas sem eles a Q3 não retorna nada |

Se a escola registra outras informações (presença, lição de casa, nível CEFR por habilidade), elas podem entrar no mesmo documento sem mudar a estrutura dos anteriores. Essa é a vantagem do MongoDB aqui.

### 2. Duas formas de organizar

* **Uma base por escola (mais simples):** a outra escola recebe um banco próprio no Atlas (outro `MONGO_DB_NAME`), uma instância própria no AuraDB e um `.env` próprio. Os dados ficam separados, o que facilita a LGPD. No código, só muda o nome da escola, que hoje está fixo como `'Conexión América'` em `atualizar_grafo_aula` (`src/crud/operations.py`) e no seed. Ele teria que vir do `.env`.
* **Bancos compartilhados:** as escolas ficam nos mesmos bancos. Seria preciso acrescentar um campo `escola_id` em todo diário e em todo nó `Aluno`/`Professor`, filtrar as 5 consultas por escola e trocar o nome fixo por parâmetro. Isso dá mais trabalho, mas permite comparar escolas. Nesse modelo, o `populate_db.py` não pode rodar, porque ele apaga os dois bancos inteiros.

### 3. Passo a passo da carga

1. **Extrair** os dados do sistema da escola (consulta SQL, exportação em CSV ou API), com um usuário só de leitura.
2. **Mapear** cada campo da origem para o campo do projeto, usando a tabela acima como dicionário de dados.
3. **Pseudonimizar** os IDs com `anonimizar_id()`, usando um `ANON_SALT` próprio da escola, e evitar levar nomes reais quando não forem necessários.
4. **Carregar primeiro os cadastros no Neo4j:** a escola, os professores com suas especialidades, os tópicos com a trilha de pré-requisitos (montada com a coordenação pedagógica da escola) e os alunos com seus interesses.
5. **Carregar as aulas** com `registrar_aula_poliglota()`, que já grava no MongoDB e atualiza o grafo. Aulas cujo aluno, professor ou tópico não existe no grafo ficam marcadas com `sync_grafo: "pendente"`, e é preciso conferir essas aulas depois da carga.
6. **Manter atualizado:** se a origem for PostgreSQL/Supabase, usar um gatilho (webhook) ao final de cada aula, como descrito na conclusão do relatório. Nos outros casos, uma rotina agendada pode buscar as aulas novas pela data.

O `populate_db.py` **não** serve para essa carga, porque ele apaga os bancos e gera dados sintéticos. A importação real seria um script novo (por exemplo, `src/seed/importar_escola.py`), que ainda não foi implementado. A ideia dele:

```python
# Exemplo ilustrativo: uma linha exportada da outra escola vira um diário do projeto
from src.seed.populate_db import anonimizar_id
from src.crud.operations import registrar_aula_poliglota

def converter_linha(linha: dict) -> dict:
    return {
        "aula_id": f"ESC2_{linha['id_aula']}",
        "supabase_aluno_id": anonimizar_id(linha["id_estudante"], "usr"),
        "supabase_prof_id": anonimizar_id(linha["id_docente"], "prof"),
        "idioma": linha["curso"],
        "data": linha["data_aula"],
        "topico_principal": linha["conteudo"],
        "origem": "escola_2",
        "feedback_professor": {"dificuldade_identificada": linha.get("obs_professor", "")},
        "avaliacao_aluno": {
            "nota_aula": linha["nota_aula"], "nota_professor": linha["nota_professor"],
            "nota_conteudo": linha["nota_conteudo"], "nota_escola_plataforma": linha["nota_escola"],
        },
    }

# for linha in linhas_exportadas:
#     registrar_aula_poliglota(converter_linha(linha))
```

### 4. Cuidados com dados reais (LGPD)

* A outra escola é a dona dos dados (controladora). Antes da carga, é preciso um acordo formal dizendo o que será tratado e para quê.
* Dados reais e credenciais da escola nunca vão para este repositório: ficam só no `.env` e nos bancos dela.
* O plano de aula envia o dossiê do aluno para a API do Gemini, que é um serviço externo. Com dados reais, isso precisa estar previsto no acordo, e os nomes devem ser retirados do dossiê. Outra opção é usar só o plano de contingência local, que não envia nada para fora.
* Em produção, `MODO_OPERACAO` deve ficar diferente de `HOMOLOGACAO`, o que bloqueia o seed.

## Limitações

Create e Delete escrevem nos dois bancos sem transação conjunta; falhas no grafo ficam marcadas como `sync_grafo: "pendente"`, sem rotina de reprocessamento. Não há índices nem restrições de unicidade criados, o que seria necessário com volume real. Os detalhes e a evolução proposta estão no relatório técnico.