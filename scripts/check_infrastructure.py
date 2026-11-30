"""Exercita balanceamento e reinícios em um projeto Compose descartável."""

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4


project = f"guess-infra-{uuid4().hex[:8]}"
environment = os.environ.copy()
environment.update(
    HTTP_PORT="0",
    BACKEND_IMAGE=f"{project}-backend:test",
    FRONTEND_IMAGE=f"{project}-frontend:test",
)
root = Path(__file__).resolve().parent.parent


def command(*args, check=True, input_text=None):
    result = subprocess.run(
        args,
        cwd=root,
        env=environment,
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
        timeout=180,
    )
    if check and result.returncode:
        raise RuntimeError(f"{' '.join(args)} falhou\n{result.stderr[-3000:]}")
    return result


def compose(*args, **kwargs):
    return command("docker", "compose", "-p", project, *args, **kwargs)


def container(service):
    ids = compose("ps", "-q", service).stdout.splitlines()
    if not ids:
        raise RuntimeError(f"Container de {service} ausente")
    return ids[0]


def state(container_id):
    output = command(
        "docker", "inspect", "--format", "{{.RestartCount}} {{.State.Health.Status}}", container_id
    ).stdout.split()
    return int(output[0]), output[1]


def wait_for_restart(service):
    container_id = container(service)
    before, _ = state(container_id)
    # Encerra o processo principal dentro do container. "docker kill" seria
    # uma parada administrativa e suspenderia a política de reinício.
    if service == "db":
        command(
            "docker", "exec", "--user", "postgres", container_id,
            "sh", "-c", 'pg_ctl stop -m immediate -D "$PGDATA"', check=False,
        )
    else:
        command("docker", "exec", container_id, "sh", "-c", "kill -TERM 1", check=False)
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        count, health = state(container_id)
        if count > before and health == "healthy":
            print(f"{service}: reiniciou automaticamente e voltou a healthy (contador {count})", flush=True)
            return
        time.sleep(1)
    raise RuntimeError(f"{service} não reiniciou saudável dentro de 60 segundos")


def play():
    result = compose(
        "exec", "-T", "backend", "python", "-u", "-",
        input_text=(root / "scripts/play.py").read_text(),
    )
    if "recebeu: Correct" not in result.stdout:
        raise RuntimeError(f"A partida não terminou corretamente: {result.stdout}")
    print(result.stdout.strip(), flush=True)
    return re.search(r"partida ([A-Za-z0-9]+)", result.stdout).group(1)


def check_existing_game(game_id):
    code = (
        "import json; from urllib.request import Request, urlopen; "
        f"request = Request('http://frontend/api/guess/{game_id}', "
        "data=b'{\"guess\":\"vento\"}', headers={'Content-Type': 'application/json'}); "
        "print(json.load(urlopen(request, timeout=5))['result'])"
    )
    result = compose("exec", "-T", "backend", "python", "-c", code)
    if result.stdout.strip() != "Correct":
        raise RuntimeError(f"A partida {game_id} não sobreviveu à falha")
    print(f"Partida {game_id} preservada após a falha", flush=True)


def check_balance():
    for _ in range(8):
        response = compose(
            "exec", "-T", "frontend", "wget", "-qO-", "http://127.0.0.1/api/health"
        )
        if json.loads(response.stdout) != {"status": "ok"}:
            raise RuntimeError(f"Resposta de saúde inesperada: {response.stdout}")
    logs = compose("logs", "--no-color", "frontend").stdout
    peers = set(re.findall(r"GET /api/health .*?status=200 upstream=([\d.]+:5000)", logs))
    if len(peers) != 2:
        raise RuntimeError(f"Esperados dois backends nos logs do NGINX: {sorted(peers)}")
    print(f"NGINX: 8 requisições distribuídas entre {', '.join(sorted(peers))}", flush=True)


def main():
    print(f"Projeto de teste: {project}", flush=True)
    try:
        compose("up", "-d", "--build", "--wait", "db", "backend", "frontend")
        check_balance()
        game_id = play()
        for service in ("backend", "db", "frontend"):
            wait_for_restart(service)
            check_existing_game(game_id)
            play()
    finally:
        compose("down", "--volumes", check=False)
        for image in (environment["BACKEND_IMAGE"], environment["FRONTEND_IMAGE"]):
            command("docker", "image", "rm", image, check=False)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"Falha no teste de infraestrutura: {error}", file=sys.stderr)
        sys.exit(1)
