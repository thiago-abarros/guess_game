import psycopg2

bind = "0.0.0.0:5000"
workers = 1


def pre_request(worker, req):
    # O demo guarda uma conexão por processo. Detectar uma sessão interrompida
    # antes da rota evita reenviar o POST de criação de uma partida.
    repo = worker.wsgi.db
    try:
        with repo.conn, repo.conn.cursor() as cursor:
            cursor.execute("SELECT 1")
    except (psycopg2.InterfaceError, psycopg2.OperationalError):
        repo.conn.close()
        repo.conn = psycopg2.connect(repo.db_string)
