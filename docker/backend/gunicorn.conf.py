from contextlib import closing
import os

import psycopg2

bind = "0.0.0.0:5000"
workers = 1


def post_fork(server, worker):
    # A fábrica Flask cria a tabela game. Carregue a aplicação de cada worker
    # sob o mesmo lock no Postgres, inclusive na primeira subida com volume vazio.
    with closing(psycopg2.connect(
        host=os.environ["FLASK_DB_HOST"],
        dbname=os.environ["FLASK_DB_NAME"],
        user=os.environ["FLASK_DB_USER"],
        password=os.environ["FLASK_DB_PASSWORD"],
    )) as connection:
        with connection, connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext('guess-game-schema'))")
            worker.app.wsgi()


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
