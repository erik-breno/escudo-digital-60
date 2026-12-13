from types import SimpleNamespace

import pytest

import main


class FakeCommunicate:
    """Substitui edge_tts.Communicate: devolve o áudio em pedaços, como o serviço real."""

    instancias = 0
    falhar = False

    def __init__(self, text, voice, rate):
        FakeCommunicate.instancias += 1
        self.text = text

    async def stream(self):
        if FakeCommunicate.falhar:
            raise ConnectionError("serviço de voz fora do ar")
        yield {"type": "WordBoundary", "offset": 0}
        yield {"type": "audio", "data": b"parte1-"}
        yield {"type": "audio", "data": b"parte2"}


@pytest.fixture
def voz(monkeypatch):
    FakeCommunicate.instancias = 0
    FakeCommunicate.falhar = False
    monkeypatch.setattr(main, "edge_tts", SimpleNamespace(Communicate=FakeCommunicate))
    return FakeCommunicate


def test_gera_audio_em_streaming(client, voz):
    resposta = client.get("/falar", params={"text": "Olá"})
    assert resposta.status_code == 200
    assert resposta.headers["content-type"] == "audio/mpeg"
    assert resposta.content == b"parte1-parte2"


def test_segundo_pedido_vem_do_cache(client, voz):
    client.get("/falar", params={"text": "Olá"})
    resposta = client.get("/falar", params={"text": "Olá"})
    assert resposta.content == b"parte1-parte2"
    assert voz.instancias == 1


def test_usa_voz_reserva_quando_a_principal_falha(client, voz, monkeypatch):
    voz.falhar = True
    monkeypatch.setattr(main, "_gtts_bytes", lambda texto: b"audio-gtts")
    resposta = client.get("/falar", params={"text": "Olá"})
    assert resposta.status_code == 200
    assert resposta.content == b"audio-gtts"


def test_erro_500_quando_as_duas_vozes_falham(client, voz, monkeypatch):
    voz.falhar = True

    def gtts_quebrado(texto):
        raise RuntimeError("sem internet")

    monkeypatch.setattr(main, "_gtts_bytes", gtts_quebrado)
    resposta = client.get("/falar", params={"text": "Olá"})
    assert resposta.status_code == 500


def test_texto_grande_demais(client, voz):
    resposta = client.get("/falar", params={"text": "a" * 1501})
    assert resposta.status_code == 422


def test_cache_descarta_os_mais_antigos(monkeypatch):
    monkeypatch.setattr(main, "AUDIO_CACHE_MAX", 2)
    main._cache_audio("a", b"1")
    main._cache_audio("b", b"2")
    main._cache_audio("c", b"3")
    assert list(main.AUDIO_CACHE) == ["b", "c"]


def test_limite_de_pedidos_de_voz(client, voz):
    limite = main.RATE_LIMITS["falar"][0][0]
    cabecalho = {"X-Forwarded-For": "200.2.2.2"}
    codigos = [
        client.get("/falar", params={"text": f"frase {i}"}, headers=cabecalho).status_code
        for i in range(limite + 1)
    ]
    assert codigos[-1] == 429


def test_audio_do_cache_nao_conta_no_limite(client, voz):
    cabecalho = {"X-Forwarded-For": "200.3.3.3"}
    limite = main.RATE_LIMITS["falar"][0][0]
    codigos = [client.get("/falar", params={"text": "mesma frase"}, headers=cabecalho).status_code for _ in range(limite + 5)]
    assert set(codigos) == {200}
