"""Simula Maker e Breaker pela API do NGINX na rede do Compose."""

import json
from urllib.error import URLError
from urllib.request import Request, urlopen


def post(path, payload, field):
    request = Request(
        f"http://frontend/api/{path}",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=5) as response:
            data = json.load(response)
    except (URLError, TimeoutError, ValueError) as error:
        raise SystemExit(f"Falha em POST /api/{path}: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get(field), str) or not data[field]:
        raise SystemExit(f"Resposta inesperada de /api/{path}: {data!r}")
    return data[field]


def play():
    word = "vento"
    game_id = post("create", {"password": word}, "game_id")
    print(f'Maker criou a partida {game_id} com a palavra "{word}".')

    path = f"guess/{game_id}"
    hint = post(path, {"guess": "lento"}, "result")
    print(f'Breaker tentou "lento" e recebeu a dica: {hint}')
    if not hint.startswith("Incorrect"):
        raise SystemExit("O jogo deveria ter rejeitado o primeiro palpite.")

    result = post(path, {"guess": word}, "result")
    print(f'Breaker tentou "{word}" e recebeu: {result}')
    if result != "Correct":
        raise SystemExit("O jogo deveria ter aceitado o segundo palpite.")


if __name__ == "__main__":
    play()
