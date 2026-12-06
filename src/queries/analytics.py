from src.config.database import get_mongo_db, get_neo4j_driver

# Cada consulta é uma função que RETORNA os dados.
# O terminal (executar_consultas) e o painel (app.py) usam as mesmas funções.


def alerta_retencao(limite: int = 5):
    """Consulta 1 (MongoDB): aulas com nota da aula ou da plataforma <= 3."""
    db = get_mongo_db()
    return list(db.diarios_aula.find(
        {"$or": [
            {"avaliacao_aluno.nota_aula": {"$lte": 3}},
            {"avaliacao_aluno.nota_escola_plataforma": {"$lte": 3}}
        ]},
        {"_id": 0, "aula_id": 1, "supabase_aluno_id": 1, "aluno_nome": 1, "professor_nome": 1, "avaliacao_aluno": 1}
    ).sort("data", -1).limit(limite))


def ranking_docente():
    """Consulta 2 (MongoDB): total de aulas e médias por professor e idioma."""
    db = get_mongo_db()
    pipeline = [
        {"$group": {
            "_id": {"professor": "$professor_nome", "idioma": "$idioma"},
            "total_aulas": {"$sum": 1},
            "media_professor": {"$avg": "$avaliacao_aluno.nota_professor"},
            "media_conteudo": {"$avg": "$avaliacao_aluno.nota_conteudo"}
        }},
        {"$sort": {"media_professor": -1, "total_aulas": -1}}
    ]
    return list(db.diarios_aula.aggregate(pipeline))


def recomendar_professores(aluno_id: str):
    """Consulta 3 (Neo4j): professores do mesmo idioma com interesses em comum."""
    driver = get_neo4j_driver()
    with driver.session() as session:
        res = session.run("""
            MATCH (a:Aluno {id: $id})-[:INTERESSE_EM]->(i:Interesse)<-[:ESPECIALISTA_EM]-(p:Professor)
            WHERE p.idioma = a.idioma
            OPTIONAL MATCH (a)-[r:AVALIOU_PROFESSOR]->(p)
            RETURN p.nome AS professor, collect(DISTINCT i.nome) AS interesses_comuns, coalesce(r.media, 0) AS nota_historica
            ORDER BY size(interesses_comuns) DESC, nota_historica DESC
        """, id=aluno_id)
        return [dict(row) for row in res]


def diagnostico_prerequisitos(limite: int = 5):
    """Consulta 4 (Neo4j): tópico com dificuldade e o pré-requisito a revisar."""
    driver = get_neo4j_driver()
    with driver.session() as session:
        res = session.run("""
            MATCH (a:Aluno)-[d:TEM_DIFICULDADE]->(t_atual:Topico)
            OPTIONAL MATCH (t_prereq:Topico)-[:PREREQUISITO_PARA]->(t_atual)
            RETURN a.id AS aluno, t_atual.nome AS topico_dificuldade, t_prereq.nome AS revisar_prerequisito
            LIMIT $limite
        """, limite=limite)
        return [dict(row) for row in res]


def dossie_aluno(aluno_id: str, qtd_aulas: int = 2):
    """Consulta 5 (híbrida): perfil no Neo4j + últimas aulas no MongoDB."""
    db = get_mongo_db()
    driver = get_neo4j_driver()
    with driver.session() as session:
        perfil = session.run("""
            MATCH (a:Aluno {id: $id})
            OPTIONAL MATCH (a)-[:INTERESSE_EM]->(i:Interesse)
            OPTIONAL MATCH (a)-[:TEM_DIFICULDADE]->(td:Topico)
            RETURN a.nome AS nome, a.idioma AS idioma, a.nivel AS nivel,
                   collect(DISTINCT i.nome) AS interesses, collect(DISTINCT td.nome) AS dificuldades_grafo
        """, id=aluno_id).single()
    if perfil is None:
        return None, []
    ultimas_aulas = list(db.diarios_aula.find({"supabase_aluno_id": aluno_id}, {"_id": 0}).sort("data", -1).limit(qtd_aulas))
    return dict(perfil), ultimas_aulas


# ---------- listas usadas no formulário do painel ----------

def listar_alunos():
    driver = get_neo4j_driver()
    with driver.session() as session:
        res = session.run("MATCH (a:Aluno) RETURN a.id AS id, a.nome AS nome, a.idioma AS idioma ORDER BY a.nome")
        return [dict(row) for row in res]


def listar_professores(idioma: str):
    driver = get_neo4j_driver()
    with driver.session() as session:
        res = session.run("MATCH (p:Professor {idioma: $idioma}) RETURN p.id AS id, p.nome AS nome ORDER BY p.nome", idioma=idioma)
        return [dict(row) for row in res]


def listar_topicos(idioma: str):
    driver = get_neo4j_driver()
    with driver.session() as session:
        res = session.run("MATCH (t:Topico {idioma: $idioma}) RETURN t.nome AS nome, t.nivel AS nivel ORDER BY t.nivel", idioma=idioma)
        return [dict(row) for row in res]


# ---------- execução pelo terminal ----------

def executar_consultas(aluno_id: str = "usr_001"):
    print("\n=== 1. [MongoDB] Alerta de Retenção (Notas <= 3) ===")
    for r in alerta_retencao():
        print(f" -> Aluno {r['supabase_aluno_id']} | Prof: {r['professor_nome']} | Nota Aula: {r['avaliacao_aluno']['nota_aula']} | Comentário: {r['avaliacao_aluno']['comentario']}")

    print("\n=== 2. [MongoDB] Agregação de Desempenho por Professor e Idioma ===")
    for doc in ranking_docente():
        print(f" -> {doc['_id']['professor']} ({doc['_id']['idioma']}): {doc['total_aulas']} aulas | Nota Prof: {doc['media_professor']:.2f} | Nota Conteúdo: {doc['media_conteudo']:.2f}")

    print(f"\n=== 3. [Neo4j] Recomendação de Professor por Afinidade ({aluno_id}) ===")
    for row in recomendar_professores(aluno_id):
        print(f" -> Prof. {row['professor']} | Interesses em comum: {row['interesses_comuns']} | Média dada pelo aluno: {row['nota_historica']:.1f}")

    print("\n=== 4. [Neo4j] Trilha Pedagógica e Gargalos de Pré-Requisito ===")
    for row in diagnostico_prerequisitos():
        prereq = row["revisar_prerequisito"] or "Tópico Base (sem pré-requisito)"
        print(f" -> Aluno {row['aluno']} com dificuldade em '{row['topico_dificuldade']}' -> Sugestão: revisar '{prereq}'")

    print(f"\n=== 5. [Híbrido Neo4j + MongoDB] Dossiê Pedagógico do Aluno ({aluno_id}) ===")
    perfil, ultimas_aulas = dossie_aluno(aluno_id)
    if perfil is None:
        print(f" -> Aluno {aluno_id} não encontrado no grafo.")
    else:
        print(f" -> Perfil Grafo: {perfil['nome']} | {perfil['idioma']} ({perfil['nivel']}) | Interesses: {perfil['interesses']} | Gargalos: {perfil['dificuldades_grafo']}")
        for a in ultimas_aulas:
            print(f"    * Última Aula ({a['topico_principal']}): Feedback Prof='{a['feedback_professor']['dificuldade_identificada']}' | Nota={a['avaliacao_aluno']['nota_aula']}")


if __name__ == "__main__":
    executar_consultas("usr_001")