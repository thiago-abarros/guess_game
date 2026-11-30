"""Exercita balanceamento e reinícios em um projeto Compose descartável."""

import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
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
    before, health = state(container_id)
    print(
        f"\n💥 Simulando falha de {service} "
        f"(estado: {health}, reinícios antes: {before})...",
        flush=True,
    )
    # Encerra o processo principal dentro do container. "docker kill" seria
    # uma parada administrativa e suspenderia a política de reinício.
    if service == "db":
        print("   Interrompendo o Postgres imediatamente com pg_ctl.", flush=True)
        command(
            "docker", "exec", "--user", "postgres", container_id,
            "sh", "-c", 'pg_ctl stop -m immediate -D "$PGDATA"', check=False,
        )
    else:
        print(f"   Enviando SIGTERM ao processo principal de {service}.", flush=True)
        command("docker", "exec", container_id, "sh", "-c", "kill -TERM 1", check=False)
    print("   Aguardando o reinício automático e o estado healthy...", flush=True)
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        count, health = state(container_id)
        if count > before and health == "healthy":
            print(f"✅ {service} recuperado (reinícios: {before} → {count}, estado: healthy)", flush=True)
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
    print(f"✅ Partida {game_id} preservada após a falha", flush=True)


def check_balance():
    print("\n🔀 Balanceamento do NGINX, requisição por requisição", flush=True)
    backend_ids = compose("ps", "-q", "backend").stdout.splitlines()
    backends = json.loads(command("docker", "inspect", *backend_ids).stdout)
    names_by_ip = {
        backend["NetworkSettings"]["Networks"][f"{project}_app"]["IPAddress"]: backend["Name"].lstrip("/")
        for backend in backends
    }
    destinations = []
    for index in range(1, 9):
        probe = f"{project}-{index}"
        response = compose(
            "exec", "-T", "frontend", "wget", "-qO-",
            f"http://127.0.0.1/api/health?probe={probe}",
        )
        if json.loads(response.stdout) != {"status": "ok"}:
            raise RuntimeError(f"Resposta de saúde inesperada: {response.stdout}")
        pattern = rf"GET /api/health\?probe={re.escape(probe)} HTTP/1\.1 status=200 upstream=([\d.]+:5000)"
        deadline = time.monotonic() + 5
        while True:
            logs = compose("logs", "--no-color", "frontend").stdout
            match = re.search(pattern, logs)
            if match:
                break
            if time.monotonic() >= deadline:
                raise RuntimeError(f"O NGINX não registrou a requisição {index}")
            time.sleep(0.2)
        destination = match.group(1)
        name = names_by_ip.get(destination.split(":")[0])
        if not name:
            raise RuntimeError(f"O NGINX enviou a requisição {index} a um backend desconhecido: {destination}")
        destinations.append(name)
        print(f"   {index:02d}/08  /api/health → {name} ({destination})", flush=True)
    counts = Counter(destinations)
    if len(counts) != 2:
        raise RuntimeError(f"Esperados dois backends nos logs do NGINX: {dict(counts)}")
    print(f"✅ Duas réplicas receberam tráfego: {dict(sorted(counts.items()))}", flush=True)


def main():
    print(f"🧪 Projeto isolado: {project}", flush=True)
    try:
        print("🚀 Iniciando Postgres, duas réplicas Flask e NGINX...", flush=True)
        compose("up", "-d", "--build", "--wait", "db", "backend", "frontend")
        print("✅ Quatro containers saudáveis", flush=True)
        check_balance()
        print("\n🎮 Criando uma partida para conferir a persistência após as falhas", flush=True)
        game_id = play()
        for service in ("backend", "db", "frontend"):
            wait_for_restart(service)
            check_existing_game(game_id)
            play()
    finally:
        print("\n🧹 Removendo os recursos do projeto de teste...", flush=True)
        compose("down", "--volumes", check=False)
        for image in (environment["BACKEND_IMAGE"], environment["FRONTEND_IMAGE"]):
            command("docker", "image", "rm", image, check=False)
        print("✅ Limpeza concluída", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"Falha no teste de infraestrutura: {error}", file=sys.stderr)
        sys.exit(1)
