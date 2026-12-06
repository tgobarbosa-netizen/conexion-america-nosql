import os
from dotenv import load_dotenv
from google import genai
from src.config.database import get_mongo_db, get_neo4j_driver

load_dotenv()

# Modelo principal e alternativo (fallback). Os dois precisam existir na API do Gemini.
MODELOS = ["gemini-3.8-flash", "gemini-3.7-flash"]


def montar_plano_contingencia(perfil, diarios) -> str:
    """Plano de 50 min montado só com os dados do aluno, sem IA."""
    idioma = perfil["idioma"]
    tema = " e ".join(perfil["interesses"]) or "temas do cotidiano"

    if perfil["dificuldades"]:
        foco = perfil["dificuldades"][0]
    elif diarios:
        foco = diarios[0]["topico_principal"]
    else:
        foco = f"conteúdos do nível {perfil['nivel']}"

    if perfil["prerequisitos"]:
        revisao = f"Revisão do pré-requisito '{perfil['prerequisitos'][0]}', base para '{foco}'"
    else:
        revisao = f"Revisão guiada de '{foco}'"

    proximo_foco = diarios[0]["feedback_professor"]["proximo_foco"] if diarios else "definir com o aluno"

    linhas = [
        f"Aluno: {perfil['nome']} ({idioma} - {perfil['nivel']})",
        f"Tema de engajamento (interesses): {tema}",
        "Estrutura sugerida (50 min):",
        f"  1. Aquecimento (10 min): conversa em {idioma} sobre {tema}.",
        f"  2. {revisao} (15 min).",
        f"  3. Prática contextualizada (15 min): exercícios de '{foco}' com exemplos sobre {tema}.",
        f"  4. Fechamento (10 min): autoavaliação do aluno. Próximo foco indicado pelo professor: {proximo_foco}.",
    ]
    return "\n".join(linhas)


def gerar_plano_aula_ia(aluno_id: str = "usr_001"):
    db = get_mongo_db()
    driver = get_neo4j_driver()

    with driver.session() as session:
        perfil = session.run("""
            MATCH (a:Aluno {id: $id})
            OPTIONAL MATCH (a)-[:INTERESSE_EM]->(i:Interesse)
            OPTIONAL MATCH (a)-[:TEM_DIFICULDADE]->(td:Topico)
            OPTIONAL MATCH (prereq:Topico)-[:PREREQUISITO_PARA]->(td)
            RETURN a.nome AS nome, a.idioma AS idioma, a.nivel AS nivel,
                   collect(DISTINCT i.nome) AS interesses,
                   collect(DISTINCT td.nome) AS dificuldades,
                   collect(DISTINCT prereq.nome) AS prerequisitos
        """, id=aluno_id).single()

    if perfil is None:
        print(f"[ERRO] Aluno {aluno_id} não encontrado no grafo.")
        return None, None

    diarios = list(db.diarios_aula.find({"supabase_aluno_id": aluno_id}, {"_id": 0}).sort("data", -1).limit(3))

    contexto = f"""
    Aluno: {perfil['nome']} | Idioma: {perfil['idioma']} | Nível CEFR: {perfil['nivel']}
    Interesses (Neo4j): {', '.join(perfil['interesses'])}
    Tópicos com dificuldade (Neo4j): {', '.join(perfil['dificuldades'])}
    Pré-requisitos recomendados (Neo4j): {', '.join(perfil['prerequisitos'])}
    Histórico recente de diários (MongoDB):
    """
    for d in diarios:
        contexto += f"- Tópico: {d['topico_principal']} | Obs. Prof: {d['feedback_professor']['dificuldade_identificada']} | Nota Aluno: {d['avaliacao_aluno']['nota_aula']} ({d['avaliacao_aluno']['comentario']})\n"

    prompt = f"""
    Você é o Coordenador Pedagógico da escola de idiomas Conexión América.
    Com base nos dados do aluno abaixo, consolidados do Neo4j e do MongoDB, elabore um Plano de Aula de 50 minutos personalizado para recuperar a confiança deste aluno, conectando os tópicos gramaticais difíceis aos seus interesses pessoais:
    {contexto}
    """

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or "sua_chave" in api_key:
        print("\n[AVISO] GEMINI_API_KEY não configurada no .env. Exibindo prompt estruturado:\n")
        print(prompt)
        return prompt, "sem_chave"

    client = genai.Client(api_key=api_key)

    for modelo in MODELOS:
        try:
            response = client.models.generate_content(
                model=modelo,
                contents=prompt,
            )
            print(f"\n=== PLANO DE AULA GERADO PELA IA ({modelo} + MONGODB + NEO4J) ===\n")
            print(response.text)
            return response.text, modelo
        except Exception as e:
            print(f"[AVISO] Modelo {modelo} indisponível ({e.args[0] if e.args else e}). Tentando alternativa...")

    # Contingência: o plano sai identificado como gerado sem IA
    plano = montar_plano_contingencia(perfil, diarios)
    print("\n=== PLANO DE AULA (MODO CONTINGÊNCIA — gerado sem IA, a partir do Neo4j + MongoDB) ===\n")
    print(plano)
    return plano, "contingencia_local"


if __name__ == "__main__":
    gerar_plano_aula_ia("usr_001")
