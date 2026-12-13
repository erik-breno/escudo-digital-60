import base64
import json

import main
from conftest import RESPOSTA_PADRAO

IMAGEM_PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32).decode()


def test_health_check(client):
    resposta = client.get("/")
    assert resposta.status_code == 200
    assert resposta.json()["status"] == "online"


def test_analisa_texto(client, fake_models):
    resposta = client.post("/analisar", json={"text": "Clique no link e confirme sua senha"})
    assert resposta.status_code == 200
    dados = resposta.json()
    assert {k: dados[k] for k in RESPOSTA_PADRAO} == RESPOSTA_PADRAO
    assert dados["links_verificados"] == []
    assert dados["verificacao_extra"] is False
    assert len(fake_models.calls) == 1
    assert fake_models.calls[0]["model"] == "gemini-3.5-flash"


def test_texto_enviado_ao_gemini_sem_dados_pessoais(client, fake_models):
    client.post("/analisar", json={"text": "Meu CPF é 123.456.789-09, me ajuda"})
    enviado = " ".join(str(c) for c in fake_models.calls[0]["contents"])
    assert "123.456.789-09" not in enviado
    assert "[CPF_OCULTO]" in enviado


def test_instrucoes_vao_como_system_instruction(client, fake_models):
    client.post("/analisar", json={"text": "teste"})
    config = fake_models.calls[0]["config"]
    assert "Escudo Digital 60+" in config.system_instruction
    assert config.response_mime_type == "application/json"


def test_analisa_imagem_com_data_url(client, fake_models):
    resposta = client.post(
        "/analisar",
        json={"image_base64": f"data:image/png;base64,{IMAGEM_PNG}", "mime_type": "image/png"},
    )
    assert resposta.status_code == 200
    partes = fake_models.calls[0]["contents"]
    assert any(getattr(p, "inline_data", None) is not None for p in partes)


def test_aceita_resposta_em_texto_json(client, fake_models):
    # Se o SDK não preencher "parsed", o texto JSON ainda é aproveitado
    fake_models.responses = [json.dumps(RESPOSTA_PADRAO)]
    resposta = client.post("/analisar", json={"text": "teste"})
    assert resposta.status_code == 200
    assert resposta.json()["nivel_risco"] == "ALTO"


def test_usa_segundo_modelo_quando_o_primeiro_falha(client, fake_models):
    fake_models.responses = [RuntimeError("modelo indisponível"), dict(RESPOSTA_PADRAO)]
    resposta = client.post("/analisar", json={"text": "teste"})
    assert resposta.status_code == 200
    assert [c["model"] for c in fake_models.calls] == ["gemini-3.5-flash", "gemini-3.5-flash-lite"]


def test_erro_502_quando_todos_os_modelos_falham(client, fake_models):
    fake_models.responses = [RuntimeError("fora do ar")]
    resposta = client.post("/analisar", json={"text": "teste"})
    assert resposta.status_code == 502
    assert "fora do ar" in resposta.json()["detail"]


def test_timeout_do_modelo_passa_para_o_proximo(client, fake_models, monkeypatch):
    import asyncio

    monkeypatch.setattr(main, "MODEL_TIMEOUT_S", 0.05)
    lento = fake_models.generate_content

    async def as_vezes_lento(model, contents, config):
        if model == "gemini-3.5-flash":
            await asyncio.sleep(1)
        return await lento(model, contents, config)

    monkeypatch.setattr(fake_models, "generate_content", as_vezes_lento)
    resposta = client.post("/analisar", json={"text": "teste"})
    assert resposta.status_code == 200
    assert fake_models.calls[-1]["model"] == "gemini-3.5-flash-lite"


def test_pedido_vazio(client):
    resposta = client.post("/analisar", json={"text": "   "})
    assert resposta.status_code == 400


def test_imagem_base64_invalida(client):
    resposta = client.post("/analisar", json={"image_base64": "isso não é base64!!", "mime_type": "image/png"})
    assert resposta.status_code == 400


def test_formato_de_imagem_nao_permitido(client):
    resposta = client.post("/analisar", json={"image_base64": IMAGEM_PNG, "mime_type": "text/html"})
    assert resposta.status_code == 400
