# Portal Conexión América — Simulação de Produção (MongoDB + Neo4j + Gemini)
# Executar na raiz do projeto: streamlit run app.py
import os
from datetime import datetime
import pandas as pd
import streamlit as st

from src.crud.operations import registrar_aula_poliglota
from src.queries.analytics import (
    alerta_retencao,
    ranking_docente,
    recomendar_professores,
    diagnostico_prerequisitos,
    dossie_aluno,
    listar_alunos,
    listar_professores,
    listar_topicos,
)
from src.ai_assistant.lesson_planner import gerar_plano_aula_ia
from src.config.database import get_mongo_db

st.set_page_config(
    page_title="Conexión América | Plataforma Pedagógica",
    page_icon="🌎",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Estilo visual customizado para simular o portal da escola
st.markdown(
    """
    <style>
    .main-header {
        background: linear-gradient(90deg, #0F2C59 0%, #1E4E8C 100%);
        padding: 1.5rem 2rem;
        border-radius: 12px;
        color: white;
        margin-bottom: 1.5rem;
    }
    .main-header h1 {
        margin: 0;
        font-size: 1.8rem;
        color: #FFFFFF;
    }
    .main-header p {
        margin: 0.3rem 0 0 0;
        font-size: 0.95rem;
        color: #D9E6F2;
    }
    .card-box {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-left: 5px solid #1E4E8C;
        padding: 1rem 1.2rem;
        border-radius: 8px;
        margin-bottom: 1rem;
    }
    .badge-tag {
        display: inline-block;
        background-color: #E0E7FF;
        color: #1E3A8A;
        padding: 0.2rem 0.6rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
        margin-right: 0.4rem;
    }
    .badge-warn {
        display: inline-block;
        background-color: #FEE2E2;
        color: #991B1B;
        padding: 0.2rem 0.6rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
        margin-right: 0.4rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Cabeçalho Institucional
st.markdown(
    """
    <div class="main-header">
        <h1>🌎 Conexión América — Ecossistema Pedagógico 1-on-1</h1>
        <p>Protótipo acadêmico com dados sintéticos • Persistência Poliglota (MongoDB Atlas + Neo4j AuraDB + Gemini)</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# Carregar dados base do grafo (se o Neo4j estiver fora do ar, a página para aqui com um aviso)
try:
    alunos = listar_alunos()
except Exception as e:
    st.error("Não foi possível conectar ao Neo4j. Verifique se a instância está 'Running' em console.neo4j.io.")
    st.caption(f"Detalhe técnico: {e}")
    st.stop()

# Teste real de conexão com o MongoDB (comando ping)
try:
    get_mongo_db().command("ping")
    mongo_ok = True
except Exception:
    mongo_ok = False
gemini_ok = bool(os.getenv("GEMINI_API_KEY")) and "sua_chave" not in os.getenv("GEMINI_API_KEY", "")
opcoes_alunos = {f"{a['nome']} • {a['idioma']} ({a['id']})": a for a in alunos}

# ---------- BARRA LATERAL (SIMULAÇÃO DE LOGIN E AMBIENTE) ----------
with st.sidebar:
    st.markdown("## 🌎")
    st.markdown("### Acesso ao Portal")
    perfil_acesso = st.radio(
        "Simular visão de:",
        ["👩‍🏫 Sala do Professor", "🎓 Portal do Aluno (Pós-Aula)", "📊 Coordenação Pedagógica"],
    )

    st.divider()
    st.markdown("### Sessão Ativa (Mock Supabase)")
    escolha_aluno = st.selectbox("Aluno selecionado:", list(opcoes_alunos.keys()))
    aluno = opcoes_alunos[escolha_aluno]
    perfil_grafo, ultimas_aulas = dossie_aluno(aluno["id"], qtd_aulas=5)

    if perfil_grafo:
        st.info(
            f"**ID:** `{aluno['id']}`\n\n"
            f"**Idioma:** {aluno['idioma']} | **Nível:** {perfil_grafo.get('nivel', 'N/A')}\n\n"
            f"**Interesses:** {', '.join(perfil_grafo.get('interesses', [])) or 'Geral'}"
        )

    st.divider()
    st.caption("🟢 Neo4j AuraDB: conectado")
    st.caption("🟢 MongoDB Atlas: conectado" if mongo_ok else "🔴 MongoDB Atlas: sem conexão (verifique o IP no Network Access)")
    st.caption("🟢 Google Gemini: chave configurada (com fallback)" if gemini_ok else "🟡 Google Gemini: sem chave (modo contingência)")

# ==============================================================================
# VISÃO 1: SALA DO PROFESSOR (PRÉ-AULA + IA + DIÁRIO DE CLASSE)
# ==============================================================================
if perfil_acesso == "👩‍🏫 Sala do Professor":
    st.subheader(f"Preparação de Aula 1-on-1 — Aluno(a): {aluno['nome']}")

    col_dossie, col_ia = st.columns([1.1, 1.3], gap="large")

    with col_dossie:
        st.markdown("#### 1. Dossiê Híbrido (Neo4j + MongoDB)")
        if perfil_grafo:
            interesses_html = "".join(
                [f"<span class='badge-tag'>{i}</span>" for i in perfil_grafo.get("interesses", [])]
            )
            dificuldades = perfil_grafo.get("dificuldades_grafo", [])
            dif_html = (
                "".join([f"<span class='badge-warn'>{d}</span>" for d in dificuldades])
                if dificuldades
                else "<span class='badge-tag'>Nenhuma dificuldade crítica</span>"
            )
            st.markdown(
                f"""
                <div class="card-box">
                    <strong>Perfil no Grafo (Neo4j):</strong><br>
                    Nível CEFR: <b>{perfil_grafo.get('nivel', 'N/A')}</b> | Idioma: <b>{aluno['idioma']}</b><br><br>
                    <strong>Interesses Pessoais:</strong><br>{interesses_html}<br><br>
                    <strong>Pontos de Atenção (Grafo):</strong><br>{dif_html}
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown("**Trilha de Pré-Requisitos a Revisar (Cypher):**")
        diag = [d for d in diagnostico_prerequisitos(limite=50) if d["aluno"] == aluno["id"]]
        if diag:
            for d in diag:
                prereq = d["revisar_prerequisito"] or "Fundamentos iniciais do idioma"
                st.warning(f"Dificuldade em **{d['topico_dificuldade']}** → Revisar antes: **{prereq}**")
        else:
            st.success("O aluno está apto a avançar na trilha curricular sem pendências.")

        st.markdown("**Histórico Recente de Sessões (MongoDB):**")
        if ultimas_aulas:
            for a in ultimas_aulas[:3]:
                data_fmt = a["data"].strftime("%d/%m/%Y") if hasattr(a["data"], "strftime") else str(a["data"])[:10]
                nota = a["avaliacao_aluno"]["nota_aula"]
                st.markdown(
                    f"- **{data_fmt}** | *{a['topico_principal']}* (Prof. {a['professor_nome']}) — "
                    f"Nota: **{nota}/5** — *\"{a['avaliacao_aluno']['comentario']}\"*"
                )
        else:
            st.caption("Nenhuma aula anterior registrada.")

    with col_ia:
        st.markdown("#### 2. Copiloto Pedagógico (Google Gemini)")
        st.markdown(
            "Gera automaticamente um roteiro personalizado de **50 minutos** cruzando interesses, "
            "pré-requisitos do Neo4j e feedbacks anteriores do MongoDB."
        )
        if st.button("✨ Gerar Plano de Aula Personalizado (50 min)", type="primary", use_container_width=True):
            with st.spinner("Consultando grafo, histórico e sintetizando roteiro..."):
                plano, origem = gerar_plano_aula_ia(aluno["id"])
            if origem == "contingencia_local":
                st.warning("⚠️ API externa indisponível: plano gerado pelo motor de contingência local.")
                st.text(plano or "")
            elif origem == "sem_chave":
                st.info("ℹ️ Chave GEMINI_API_KEY ausente: exibindo prompt estruturado.")
                st.text(plano or "")
            else:
                st.success(f"✅ Roteiro gerado com sucesso ({origem})")
                with st.container(border=True):
                    st.markdown(plano or "")

# ==============================================================================
# VISÃO 2: PORTAL DO ALUNO (AVALIAÇÃO 360° + MATCH DE PROFESSORES)
# ==============================================================================
elif perfil_acesso == "🎓 Portal do Aluno (Pós-Aula)":
    tab_avaliar, tab_match = st.tabs(["📝 Avaliar Última Aula (CRUD Create)", "🤝 Encontrar Professor por Afinidade"])

    with tab_avaliar:
        st.subheader(f"Olá, {aluno['nome']}! Como foi a sua aula hoje?")
        professores = listar_professores(aluno["idioma"])
        topicos = listar_topicos(aluno["idioma"])

        with st.form("form_avaliacao_aluno", border=True):
            c1, c2 = st.columns(2)
            prof_nome = c1.selectbox("Professor da sessão", [p["nome"] for p in professores])
            topico = c2.selectbox("Tópico estudado", [t["nome"] for t in topicos])

            st.markdown("##### Sua Avaliação (1 a 5 estrelas)")
            n1, n2, n3, n4 = st.columns(4)
            nota_aula = n1.slider("Nota Geral da Aula", 1, 5, 5)
            nota_prof = n2.slider("Didática do Professor", 1, 5, 5)
            nota_conteudo = n3.slider("Clareza do Conteúdo", 1, 5, 4)
            nota_escola = n4.slider("Plataforma / Meet", 1, 5, 5)

            comentario = st.text_area(
                "Deixe um comentário sobre a aula:",
                "Gostei muito da dinâmica de conversação aplicada aos meus interesses!",
            )

            with st.expander("Campos preenchidos pelo Professor no fechamento da sala"):
                desempenho_fala = st.slider("Desempenho oral do aluno (1-5)", 1, 5, 4)
                dificuldade = st.text_input("Dificuldade observada", "Nenhuma dificuldade crítica")
                proximo_foco = st.text_input("Foco recomendado para próxima aula", f"Aprofundar {topico}")

            submitted = st.form_submit_button("💾 Finalizar Sessão e Gravar nos Bancos", type="primary")

        if submitted:
            prof = next(p for p in professores if p["nome"] == prof_nome)
            aula_doc = {
                "aula_id": f"AULA_APP_{datetime.now():%Y%m%d%H%M%S}",
                "supabase_aluno_id": aluno["id"],
                "aluno_nome": aluno["nome"],
                "supabase_prof_id": prof["id"],
                "professor_nome": prof["nome"],
                "idioma": aluno["idioma"],
                "data": datetime.now(),
                "topico_principal": topico,
                "origem": "sintetico",
                "feedback_professor": {
                    "desempenho_fala": desempenho_fala,
                    "dificuldade_identificada": dificuldade,
                    "proximo_foco": proximo_foco,
                },
                "avaliacao_aluno": {
                    "nota_aula": nota_aula,
                    "nota_professor": nota_prof,
                    "nota_conteudo": nota_conteudo,
                    "nota_escola_plataforma": nota_escola,
                    "comentario": comentario,
                },
            }
            if registrar_aula_poliglota(aula_doc):
                st.success(
                    f"✅ Sessão `{aula_doc['aula_id']}` salva no **MongoDB Atlas** e sincronizada no grafo do **Neo4j AuraDB**!"
                )
            else:
                st.warning("Gravado no MongoDB, mas houve falha na sincronização com o Neo4j.")

    with tab_match:
        st.subheader("Professores Recomendados pelo Grafo de Afinidades (Neo4j)")
        st.caption("Cruzamento direto entre os interesses do aluno e as especialidades dos professores.")
        recs = recomendar_professores(aluno["id"])
        if recs:
            cols = st.columns(len(recs))
            for idx, r in enumerate(recs):
                with cols[idx]:
                    with st.container(border=True):
                        st.markdown(f"### 👨‍🏫 {r.get('professor', 'Professor')}")
                        st.write(f"**Interesses em comum:** {', '.join(r.get('interesses_comuns', []))}")
                        st.write(f"**Afinidade:** {len(r.get('interesses_comuns', []))} tema(s)")
                        if st.button("📅 Agendar Aula Experimental", key=f"btn_agendar_{idx}", use_container_width=True):
                            st.info("Ilustrativo: em produção, o agendamento ficaria no Supabase.")
        else:
            st.info("Nenhum professor encontrado com interesses em comum para este idioma.")

# ==============================================================================
# VISÃO 3: COORDENAÇÃO PEDAGÓGICA (ANALYTICS MONGODB + NEO4J)
# ==============================================================================
else:
    st.subheader("Painel Executivo da Coordenação — Conexión América")

    alertas = alerta_retencao()
    ranking = ranking_docente()
    total_aulas_escola = sum(r["total_aulas"] for r in ranking) if ranking else 0
    media_geral = (
        round(sum(r["media_professor"] * r["total_aulas"] for r in ranking) / total_aulas_escola, 2)
        if total_aulas_escola
        else 0
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Sessões Registradas (MongoDB)", total_aulas_escola)
    k2.metric("Média Docente Global", f"{media_geral} / 5.0")
    k3.metric("Alunos Ativos no Grafo", len(alunos))
    k4.metric("Alertas de Retenção (Nota ≤ 3)", len(alertas), delta_color="inverse")

    st.divider()
    c_left, c_right = st.columns([1.2, 1], gap="large")

    with c_left:
        st.markdown("#### 🚨 Radar de Retenção (Consulta Q1 — MongoDB)")
        if alertas:
            df_alertas = pd.DataFrame(
                [
                    {
                        "Aluno ID": a["supabase_aluno_id"],
                        "Nome": a.get("aluno_nome", "-"),
                        "Professor": a["professor_nome"],
                        "Nota Aula": a["avaliacao_aluno"]["nota_aula"],
                        "Feedback do Aluno": a["avaliacao_aluno"]["comentario"],
                    }
                    for a in alertas
                ]
            )
            st.dataframe(df_alertas, hide_index=True, use_container_width=True)
        else:
            st.success("Nenhum alerta de evasão registrado.")

    with c_right:
        st.markdown("#### 🏆 Ranking de Professores (Aggregation Pipeline)")
        if ranking:
            df_rank = pd.DataFrame(
                [
                    {
                        "Professor": r["_id"]["professor"],
                        "Idioma": r["_id"]["idioma"],
                        "Aulas": r["total_aulas"],
                        "Média Prof.": round(r["media_professor"], 2),
                        "Média Conteúdo": round(r["media_conteudo"], 2),
                    }
                    for r in ranking
                ]
            )
            st.dataframe(df_rank, hide_index=True, use_container_width=True)