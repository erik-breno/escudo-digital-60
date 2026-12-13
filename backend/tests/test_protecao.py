"""Proteções contra abuso: limites de tamanho, limite de pedidos e CORS."""

import main
from conftest import APP_ORIGIN


def test_texto_grande_demais(client):
    resposta = client.post("/analisar", json={"text": "x" * (main.MAX_TEXT_CHARS + 1)})
    assert resposta.status_code == 422


def test_imagem_grande_demais(client):
    resposta = client.post("/analisar", json={"image_base64": "A" * (main.MAX_IMAGE_B64_CHARS + 4)})
    assert resposta.status_code == 422


def test_corpo_grande_demais(client):
    corpo = b'{"text": "' + b"x" * (main.MAX_BODY_BYTES + 1) + b'"}'
    resposta = client.post("/analisar", content=corpo, headers={"Content-Type": "application/json"})
    assert resposta.status_code == 413


def test_limite_de_pedidos_por_ip(client):
    limite = main.RATE_LIMITS["analisar"][0][0]
    cabecalho = {"X-Forwarded-For": "200.1.1.1"}
    codigos = [client.post("/analisar", json={"text": "oi"}, headers=cabecalho).status_code for _ in range(limite + 1)]
    assert codigos[:limite] == [200] * limite
    assert codigos[limite] == 429


def test_resposta_429_avisa_quando_tentar_de_novo(client):
    cabecalho = {"X-Forwarded-For": "200.1.1.2"}
    for _ in range(main.RATE_LIMITS["analisar"][0][0]):
        client.post("/analisar", json={"text": "oi"}, headers=cabecalho)
    resposta = client.post("/analisar", json={"text": "oi"}, headers=cabecalho)
    assert resposta.status_code == 429
    assert resposta.headers["Retry-After"] == "60"


def test_limite_e_separado_por_ip(client):
    limite = main.RATE_LIMITS["analisar"][0][0]
    for _ in range(limite):
        client.post("/analisar", json={"text": "oi"}, headers={"X-Forwarded-For": "200.1.1.3"})
    resposta = client.post("/analisar", json={"text": "oi"}, headers={"X-Forwarded-For": "200.9.9.9"})
    assert resposta.status_code == 200


def test_limite_global(client, monkeypatch):
    monkeypatch.setattr(main, "GLOBAL_ANALYZE_LIMIT", (3, 60))
    codigos = [
        client.post("/analisar", json={"text": "oi"}, headers={"X-Forwarded-For": f"10.0.0.{i}"}).status_code
        for i in range(4)
    ]
    assert codigos == [200, 200, 200, 429]


def test_limitador_libera_depois_da_janela(monkeypatch):
    agora = [1000.0]
    monkeypatch.setattr(main.time, "monotonic", lambda: agora[0])
    limitador = main.RateLimiter()
    assert limitador.allow("ip", [(1, 60)])
    assert not limitador.allow("ip", [(1, 60)])
    agora[0] += 61
    assert limitador.allow("ip", [(1, 60)])


def test_cors_libera_o_site_do_app(client):
    resposta = client.post("/analisar", json={"text": "oi"}, headers={"Origin": APP_ORIGIN})
    assert resposta.headers.get("access-control-allow-origin") == APP_ORIGIN


def test_cors_bloqueia_outros_sites(client):
    resposta = client.post("/analisar", json={"text": "oi"}, headers={"Origin": "https://site-estranho.com"})
    assert "access-control-allow-origin" not in resposta.headers

    preflight = client.options(
        "/analisar",
        headers={"Origin": "https://site-estranho.com", "Access-Control-Request-Method": "POST"},
    )
    assert preflight.status_code == 400
