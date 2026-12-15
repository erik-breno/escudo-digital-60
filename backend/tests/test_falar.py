import logging
from types import SimpleNamespace

import pytest

import main


class FakeCommunicate:
    """Substitui edge_tts.Communicate: devolve o áudio em pedaços, como o serviço real."""

    instancias = 0
    falhar = False
    vozes = []

    def __init__(self, text, voice, rate):
        FakeCommunicate.instancias += 1
        FakeCommunicate.vozes.append(voice)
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
    FakeCommunicate.vozes = []
    monkeypatch.setattr(main, "edge_tts", SimpleNamespace(Communicate=FakeCommunicate))
    main.PENDING_TTS.clear()
    return FakeCommunicate


def preparar(client, texto, headers=None):
    resposta = client.post("/falar/preparar", json={"text": texto}, headers=headers or {})
    assert resposta.status_code == 200, resposta.text
    return resposta.json()["id"]


def test_gera_audio_em_duas_etapas(client, voz):
    audio_id = preparar(client, "Olá")
    resposta = client.get(f"/falar/{audio_id}")
    assert resposta.status_code == 200
    assert resposta.headers["content-type"] == "audio/mpeg"
    assert resposta.content == b"parte1-parte2"


def test_endereco_do_audio_nao_contem_o_texto(client, voz):
    texto = "Meu CPF é 123 e a senha é 4567"
    audio_id = preparar(client, texto)
    assert len(audio_id) == 32
    for pedaco in ("CPF", "senha", "4567"):
        assert pedaco not in audio_id


def test_mesmo_texto_gera_o_mesmo_codigo(client, voz):
    assert preparar(client, "Olá") == preparar(client, "  Olá  ")
    assert preparar(client, "Olá") != preparar(client, "Tchau")


def test_segundo_pedido_vem_do_cache(client, voz):
    audio_id = preparar(client, "Olá")
    client.get(f"/falar/{audio_id}")
    resposta = client.get(f"/falar/{audio_id}")
    assert resposta.content == b"parte1-parte2"
    assert voz.instancias == 1


def test_codigo_desconhecido_da_404(client, voz):
    assert client.get("/falar/" + "a" * 32).status_code == 404


def test_codigo_em_formato_invalido_da_404(client, voz):
    assert client.get("/falar/nao-e-um-codigo").status_code == 404


def test_endereco_antigo_com_texto_nao_existe_mais(client, voz):
    assert client.get("/falar", params={"text": "Olá"}).status_code in (404, 405)


def test_usa_voz_reserva_quando_a_principal_falha(client, voz, monkeypatch):
    voz.falhar = True
    monkeypatch.setattr(main, "_gtts_bytes", lambda texto: b"audio-gtts")
    resposta = client.get(f"/falar/{preparar(client, 'Olá')}")
    assert resposta.status_code == 200
    assert resposta.content == b"audio-gtts"


def test_erro_500_quando_as_duas_vozes_falham(client, voz, monkeypatch):
    voz.falhar = True

    def gtts_quebrado(texto):
        raise RuntimeError("sem internet")

    monkeypatch.setattr(main, "_gtts_bytes", gtts_quebrado)
    resposta = client.get(f"/falar/{preparar(client, 'Olá')}")
    assert resposta.status_code == 500


@pytest.mark.parametrize("texto", ["", "a" * 1501])
def test_texto_invalido_ao_preparar(client, voz, texto):
    assert client.post("/falar/preparar", json={"text": texto}).status_code == 422


def test_texto_so_com_espacos(client, voz):
    assert client.post("/falar/preparar", json={"text": "    "}).status_code == 400


def test_cache_descarta_os_mais_antigos(monkeypatch):
    monkeypatch.setattr(main, "AUDIO_CACHE_MAX", 2)
    main._cache_audio("a", b"1")
    main._cache_audio("b", b"2")
    main._cache_audio("c", b"3")
    assert list(main.AUDIO_CACHE) == ["b", "c"]


def test_textos_preparados_tem_limite(client, voz, monkeypatch):
    monkeypatch.setattr(main, "PENDING_TTS_MAX", 3)
    for i in range(5):
        preparar(client, f"frase {i}", headers={"X-Forwarded-For": f"10.1.0.{i}"})
    assert len(main.PENDING_TTS) == 3


def test_limite_de_pedidos_de_voz(client, voz):
    limite = main.RATE_LIMITS["falar"][0][0]
    cabecalho = {"X-Forwarded-For": "200.2.2.2"}
    ids = [preparar(client, f"frase {i}") for i in range(limite + 1)]
    codigos = [client.get(f"/falar/{i}", headers=cabecalho).status_code for i in ids]
    assert codigos[-1] == 429


def test_audio_do_cache_nao_conta_no_limite(client, voz):
    cabecalho = {"X-Forwarded-For": "200.3.3.3"}
    audio_id = preparar(client, "mesma frase")
    limite = main.RATE_LIMITS["falar"][0][0]
    codigos = [client.get(f"/falar/{audio_id}", headers=cabecalho).status_code for _ in range(limite + 5)]
    assert set(codigos) == {200}


def test_limite_de_preparar(client, voz):
    limite = main.RATE_LIMITS["preparar"][0][0]
    cabecalho = {"X-Forwarded-For": "200.4.4.4"}
    codigos = [
        client.post("/falar/preparar", json={"text": f"t{i}"}, headers=cabecalho).status_code
        for i in range(limite + 1)
    ]
    assert codigos[-1] == 429


def test_registro_de_acesso_esconde_o_que_vem_depois_do_ponto_de_interrogacao():
    filtro = main._SemQueryNoLog()
    registro = logging.LogRecord(
        "uvicorn.access", logging.INFO, __file__, 1,
        '%s - "%s %s HTTP/%s" %d',
        ("1.2.3.4:5", "GET", "/falar?text=Meu%20CPF%20123", "1.1", 200),
        None,
    )
    assert filtro.filter(registro)
    mensagem = registro.getMessage()
    assert "CPF" not in mensagem
    assert "/falar?[oculto]" in mensagem


def test_voz_masculina_para_as_ligacoes_do_simulador(client, voz):
    padrao = preparar(client, "Alô")
    resposta = client.post("/falar/preparar", json={"text": "Alô", "voz": "masculina"})
    assert resposta.status_code == 200
    masculina = resposta.json()["id"]
    assert masculina != padrao  # mesmo texto, voz diferente: áudios diferentes
    client.get(f"/falar/{padrao}")
    client.get(f"/falar/{masculina}")
    assert voz.vozes == ["pt-BR-FranciscaNeural", "pt-BR-AntonioNeural"]


def test_voz_desconhecida_e_recusada(client, voz):
    assert client.post("/falar/preparar", json={"text": "Alô", "voz": "robô"}).status_code == 422
