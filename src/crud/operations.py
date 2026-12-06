from datetime import datetime
from src.config.database import get_mongo_db, get_neo4j_driver


def atualizar_grafo_aula(session, aula_doc: dict) -> bool:
    """Reflete uma aula no Neo4j. Usada pelo CREATE e pelo seed (populate_db.py).

    Retorna False se o aluno, o professor ou o tópico não existirem no grafo.
    """
    av = aula_doc["avaliacao_aluno"]

    # Nota de conteúdo <= 3 indica dificuldade; acima disso, domínio.
    # As duas relações são exclusivas: ao gravar uma, a outra é apagada.
    if av["nota_conteudo"] <= 3:
        rel_tipo, rel_oposta = "TEM_DIFICULDADE", "DOMINA"
    else:
        rel_tipo, rel_oposta = "DOMINA", "TEM_DIFICULDADE"

    # O tipo de relacionamento entra por f-string porque o Cypher não aceita
    # parâmetro ($) em tipo de relação. É seguro: o valor vem do if acima.
    resultado = session.run(f"""
        MATCH (a:Aluno {{id: $aluno_id}}), (p:Professor {{id: $prof_id}}),
              (t:Topico {{nome: $topico}}), (e:Escola {{nome: 'Conexión América'}})

        MERGE (a)-[rp:AVALIOU_PROFESSOR]->(p)
        ON CREATE SET rp.soma_notas = 0, rp.qtd = 0
        SET rp.soma_notas = rp.soma_notas + $nota_prof, rp.qtd = rp.qtd + 1
        SET rp.media = toFloat(rp.soma_notas) / rp.qtd

        MERGE (a)-[rt:{rel_tipo}]->(t)
        SET rt.ultima_nota_conteudo = $nota_conteudo

        WITH a, t, e
        OPTIONAL MATCH (a)-[antiga:{rel_oposta}]->(t)
        DELETE antiga

        WITH a, e
        MERGE (a)-[re:AVALIOU_ESCOLA]->(e)
        SET re.ultima_nota = $nota_escola
        RETURN count(*) AS n
    """, aluno_id=aula_doc["supabase_aluno_id"], prof_id=aula_doc["supabase_prof_id"],
         topico=aula_doc["topico_principal"], nota_prof=av["nota_professor"],
         nota_conteudo=av["nota_conteudo"], nota_escola=av["nota_escola_plataforma"])

    return resultado.single()["n"] > 0


def registrar_aula_poliglota(aula_doc: dict):
    """CREATE: Insere diário no MongoDB e atualiza as relações no Neo4j."""
    db = get_mongo_db()
    driver = get_neo4j_driver()

    db.diarios_aula.insert_one(aula_doc)

    with driver.session() as session:
        ok = atualizar_grafo_aula(session, aula_doc)

    if ok:
        print(f"[CREATE] Aula {aula_doc['aula_id']} registrada nos dois bancos.")
        return True
    else:
        # O documento fica marcado para ser reprocessado depois.
        db.diarios_aula.update_one({"aula_id": aula_doc["aula_id"]},
                                   {"$set": {"sync_grafo": "pendente"}})
        print(f"[CREATE][ERRO] Aula {aula_doc['aula_id']} gravada no MongoDB, mas aluno, "
              f"professor ou tópico não existe no Neo4j. Marcada como sync_grafo='pendente'.")
        return False


def buscar_historico_aluno(aluno_id: str, limite: int = 3):
    """READ: Busca os últimos diários do aluno no MongoDB."""
    db = get_mongo_db()
    aulas = list(db.diarios_aula.find({"supabase_aluno_id": aluno_id}, {"_id": 0}).sort("data", -1).limit(limite))
    print(f"[READ] {len(aulas)} diário(s) encontrado(s) para {aluno_id}.")
    return aulas


def atualizar_avaliacao_aula(aula_id: str, nova_nota_aula: int, novo_comentario: str):
    """UPDATE: Atualiza avaliação pós-aula no MongoDB.

    nota_aula e comentario não são copiados para o grafo, por isso o Neo4j não muda.
    """
    db = get_mongo_db()
    res = db.diarios_aula.update_one(
        {"aula_id": aula_id},
        {"$set": {
            "avaliacao_aluno.nota_aula": nova_nota_aula,
            "avaliacao_aluno.comentario": novo_comentario,
            "atualizado_em": datetime.now()
        }}
    )
    print(f"[UPDATE] Aula {aula_id} atualizada (documentos modificados: {res.modified_count}).")


def remover_aula_teste(aula_id: str):
    """DELETE: Remove o diário do MongoDB e desfaz a nota do professor no Neo4j.

    O estado DOMINA/TEM_DIFICULDADE do aluno continua como estava.
    """
    db = get_mongo_db()
    driver = get_neo4j_driver()

    aula = db.diarios_aula.find_one({"aula_id": aula_id})
    if aula is None:
        print(f"[DELETE] Aula {aula_id} não encontrada.")
        return

    with driver.session() as session:
        linha = session.run("""
            MATCH (a:Aluno {id: $aluno_id})-[rp:AVALIOU_PROFESSOR]->(p:Professor {id: $prof_id})
            SET rp.soma_notas = rp.soma_notas - $nota_prof, rp.qtd = rp.qtd - 1
            SET rp.media = CASE WHEN rp.qtd > 0 THEN toFloat(rp.soma_notas) / rp.qtd ELSE null END
            RETURN rp.qtd AS qtd
        """, aluno_id=aula["supabase_aluno_id"], prof_id=aula["supabase_prof_id"],
             nota_prof=aula["avaliacao_aluno"]["nota_professor"]).single()

        # Se era a única avaliação, a relação deixa de fazer sentido.
        if linha is not None and linha["qtd"] <= 0:
            session.run("""
                MATCH (a:Aluno {id: $aluno_id})-[rp:AVALIOU_PROFESSOR]->(p:Professor {id: $prof_id})
                DELETE rp
            """, aluno_id=aula["supabase_aluno_id"], prof_id=aula["supabase_prof_id"])

    res = db.diarios_aula.delete_one({"aula_id": aula_id})
    print(f"[DELETE] Aula {aula_id} removida (documentos excluídos: {res.deleted_count}) e nota desfeita no grafo.")


if __name__ == "__main__":
    # O teste usa um aluno próprio, criado e apagado aqui,
    # para não alterar os dados de nenhum aluno do seed.
    driver = get_neo4j_driver()
    with driver.session() as session:
        session.run("MERGE (:Aluno {id: 'usr_teste', nome: 'Aluno Teste CRUD', idioma: 'Espanhol', nivel: 'B1'})")

    teste_aula = {
        "aula_id": "AULA_TESTE_999",
        "supabase_aluno_id": "usr_teste",
        "aluno_nome": "Aluno Teste CRUD",
        "supabase_prof_id": "prof_01",
        "professor_nome": "Minael",
        "idioma": "Espanhol",
        "data": datetime.now(),
        "topico_principal": "Subjuntivo Presente",
        "origem": "sintetico",
        "feedback_professor": {
            "desempenho_fala": 4,
            "dificuldade_identificada": "Concordância verbal",
            "proximo_foco": "Prática dirigida"
        },
        "avaliacao_aluno": {
            "nota_aula": 5,
            "nota_professor": 5,
            "nota_conteudo": 4,
            "nota_escola_plataforma": 5,
            "comentario": "Aula teste CRUD executada com sucesso."
        }
    }
    registrar_aula_poliglota(teste_aula)
    buscar_historico_aluno("usr_teste", limite=2)
    atualizar_avaliacao_aula("AULA_TESTE_999", 5, "Comentário atualizado via CRUD.")
    remover_aula_teste("AULA_TESTE_999")

    with driver.session() as session:
        session.run("MATCH (a:Aluno {id: 'usr_teste'}) DETACH DELETE a")
    print("[TESTE] Aluno de teste removido do grafo.")
