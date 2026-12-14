import os
import sys
from types import SimpleNamespace

import pytest

# O main.py exige a chave ao ser importado; nos testes o Gemini é simulado.
os.environ.setdefault("GEMINI_API_KEY", "chave-de-teste")
# Nos testes a contagem de uso fica só na memória (não grava arquivo)
os.environ["STATS_FILE"] = ""
os.environ["OFICINA_FILE"] = ""
# Vazias (e não apagadas): o load_dotenv não troca variáveis que já existem,
# então um backend/.env com a chave real nunca é usado nos testes
os.environ["SUPABASE_URL"] = ""
os.environ["SUPABASE_SERVICE_KEY"] = ""
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import main  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

APP_ORIGIN = "https://erik-breno.github.io"

RESPOSTA_PADRAO = {
    "nivel_risco": "ALTO",
    "titulo_alerta": "Golpe do falso banco",
    "sinais_alerta": ["Link suspeito", "Pedido de senha"],
    "acao_recomendada": "Não clique no link e ligue para o seu banco.",
    "texto_para_audio": "Cuidado, essa mensagem é golpe.",
}


class FakeModels:
    """Substitui client.aio.models: registra as chamadas e devolve respostas programadas."""

    def __init__(self):
        self.calls = []
        # Cada item: dict (resposta válida), str (texto JSON cru) ou Exception
        self.responses = [dict(RESPOSTA_PADRAO)]

    async def generate_content(self, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        item = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(item, Exception):
            raise item
        if isinstance(item, str):
            return SimpleNamespace(parsed=None, text=item)
        return SimpleNamespace(parsed=main.ModelAnalysis(**{"links_encontrados": [], **item}), text="")


@pytest.fixture
def fake_models(monkeypatch):
    fake = FakeModels()
    monkeypatch.setattr(main, "client", SimpleNamespace(aio=SimpleNamespace(models=fake)))
    return fake


@pytest.fixture(autouse=True)
def sem_safe_browsing(monkeypatch):
    # Nunca consulta o Google de verdade nos testes
    monkeypatch.delenv("SAFE_BROWSING_API_KEY", raising=False)


@pytest.fixture(autouse=True)
def estado_limpo(monkeypatch):
    # Cada teste começa sem histórico de limite de pedidos e sem cache de áudio
    monkeypatch.setattr(main, "rate_limiter", main.RateLimiter())
    monkeypatch.setattr(main, "estatisticas", main.estat.Estatisticas(None))
    monkeypatch.setattr(main, "repo_oficina", main.ofc.OficinaLocal(None, ["TESTE-1"]))
    monkeypatch.delenv("STATS_TOKEN", raising=False)
    main.AUDIO_CACHE.clear()
    yield
    main.AUDIO_CACHE.clear()


@pytest.fixture
def client(fake_models):
    return TestClient(main.app)
