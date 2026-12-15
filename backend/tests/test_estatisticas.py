import json

import main
import estatisticas as estat
from conftest import APP_ORIGIN, RESPOSTA_PADRAO

TOKEN = "senha-do-relatorio-123"


def _evento(client, evento, detalhe=None):
    corpo = {"evento": evento}
    if detalhe is not None:
        corpo["detalhe"] = detalhe
    return client.post("/evento", json=corpo, headers={"Origin": APP_ORIGIN})


def _total():
    return main.estatisticas.resumo()["total"]


# ---------------------------------------------------------------------------
# POST /evento
# ---------------------------------------------------------------------------

def test_evento_valido_e_contado(client):
    assert _evento(client, "app_aberto").status_code == 204
    assert _evento(client, "ligacao", "190").status_code == 204
    assert _evento(client, "ligacao", "190").status_code == 204
    assert _evento(client, "avaliacao", "errada_baixo").status_code == 204
    assert _total() == {"app_aberto": 1, "ligacao:190": 2, "avaliacao:errada_baixo": 1}


def test_evento_desconhecido_e_recusado(client):
    assert _evento(client, "qualquer_coisa").status_code == 400
    assert _evento(client, "ligacao", "99999999").status_code == 400  # detalhe fora da lista
    assert _evento(client, "app_aberto", "extra").status_code == 400  # evento sem detalhe
    assert _evento(client, "ligacao").status_code == 400              # detalhe obrigatório
    assert _total() == {}


def test_app_nao_pode_inflar_contagem_de_analises(client):
    # Os contadores de análise são só do servidor
    assert _evento(client, "analise", "alto").status_code == 400
    assert _total() == {}


def test_evento_com_texto_grande_e_recusado(client):
    assert _evento(client, "ligacao", "x" * 500).status_code == 422
    assert _total() == {}


def test_evento_tem_limite_por_ip(client):
    codigos = [_evento(client, "app_aberto").status_code for _ in range(61)]
    assert codigos[:60] == [204] * 60
    assert codigos[60] == 429


def test_cors_permite_evento_do_app(client):
    r = client.options(
        "/evento",
        headers={
            "Origin": APP_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == APP_ORIGIN


# ---------------------------------------------------------------------------
# Contagem automática das análises
# ---------------------------------------------------------------------------

def test_analise_e_contada_por_nivel_e_tipo(client, fake_models):
    r = client.post("/analisar", json={"text": "Oi, tudo bem?"}, headers={"Origin": APP_ORIGIN})
    assert r.status_code == 200
    total = _total()
    assert total["analise:alto"] == 1
    assert total["analise_tipo:texto"] == 1


def test_analise_elevada_pelo_servidor_e_contada(client, fake_models):
    fake_models.responses = [{**RESPOSTA_PADRAO, "nivel_risco": "BAIXO"}]
    r = client.post(
        "/analisar",
        json={"text": "Vovó, troquei de número. Faz um Pix urgente pra mim na chave 123.456.789-00"},
        headers={"Origin": APP_ORIGIN},
    )
    assert r.status_code == 200
    assert r.json()["verificacao_extra"] is True
    total = _total()
    assert total["analise_elevada"] == 1
    # Conta o nível FINAL (depois da verificação do servidor), não o da IA
    assert "analise:baixo" not in total
    assert total.get("analise:alto", 0) + total.get("analise:medio", 0) == 1


def test_analise_que_falha_e_contada(client, fake_models):
    fake_models.responses = [RuntimeError("fora do ar")]
    r = client.post("/analisar", json={"text": "Oi"}, headers={"Origin": APP_ORIGIN})
    assert r.status_code == 502
    assert _total() == {"analise_falhou": 1}


def test_contagem_nao_guarda_conteudo_da_mensagem(client, fake_models):
    client.post("/analisar", json={"text": "Mensagem secreta da Dona Maria"}, headers={"Origin": APP_ORIGIN})
    tudo = json.dumps(main.estatisticas.resumo(), ensure_ascii=False)
    assert "Maria" not in tudo
    assert "testclient" not in tudo  # nem o IP/nome do cliente


# ---------------------------------------------------------------------------
# GET /estatisticas (relatório da equipe)
# ---------------------------------------------------------------------------

def test_relatorio_escondido_sem_senha_configurada(client):
    assert client.get("/estatisticas").status_code == 404
    assert client.get("/estatisticas?token=").status_code == 404


def test_relatorio_exige_senha_certa(client, monkeypatch):
    monkeypatch.setenv("STATS_TOKEN", TOKEN)
    assert client.get("/estatisticas").status_code == 404
    assert client.get("/estatisticas?token=errada").status_code == 404
    assert client.get("/estatisticas", headers={"Authorization": "Bearer errada"}).status_code == 404


def test_relatorio_em_json(client, monkeypatch):
    monkeypatch.setenv("STATS_TOKEN", TOKEN)
    _evento(client, "emergencia_aberta")
    r = client.get("/estatisticas", headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    dados = r.json()
    assert dados["total"] == {"emergencia_aberta": 1}
    assert dados["desde"] == dados["ate"] == estat.Estatisticas.hoje()
    assert dados["por_dia"][dados["desde"]] == {"emergencia_aberta": 1}


def test_relatorio_em_csv_para_planilha(client, monkeypatch):
    monkeypatch.setenv("STATS_TOKEN", TOKEN)
    _evento(client, "ligacao", "procon")
    _evento(client, "app_aberto")
    r = client.get(f"/estatisticas?formato=csv&token={TOKEN}")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    linhas = r.content.decode("utf-8-sig").strip().splitlines()
    assert linhas[0] == "dia;app_aberto;ligacao:procon"
    assert linhas[1] == f"{estat.Estatisticas.hoje()};1;1"


# ---------------------------------------------------------------------------
# Gravação em arquivo
# ---------------------------------------------------------------------------

def test_contagem_sobrevive_a_reinicio(tmp_path):
    arquivo = str(tmp_path / "uso.json")
    e = estat.Estatisticas(arquivo)
    e.registrar("app_aberto")      # a primeira gravação é imediata
    e.registrar("ligacao", "145")  # esta espera o intervalo...
    e.gravar(forcar=True)          # ...ou o desligamento do servidor
    nova = estat.Estatisticas(arquivo)
    assert nova.resumo()["total"] == {"app_aberto": 1, "ligacao:145": 1}


def test_primeira_gravacao_em_maquina_recem_ligada(tmp_path, monkeypatch):
    # No Linux o relógio monotonic começa perto de zero quando a máquina liga
    # (aconteceu no GitHub Actions). A primeira gravação tem que ser imediata mesmo assim.
    monkeypatch.setattr(estat.time, "monotonic", lambda: 5.0)
    arquivo = tmp_path / "uso.json"
    e = estat.Estatisticas(str(arquivo))
    e.registrar("app_aberto")
    assert json.loads(arquivo.read_text(encoding="utf-8"))["por_dia"]


def test_arquivo_corrompido_nao_derruba_o_servidor(tmp_path):
    arquivo = tmp_path / "uso.json"
    arquivo.write_text("{isto não é json", encoding="utf-8")
    e = estat.Estatisticas(str(arquivo))
    assert e.resumo()["total"] == {}
    e.registrar("app_aberto")
    assert json.loads(arquivo.read_text(encoding="utf-8"))["por_dia"]


def test_guarda_no_maximo_400_dias(tmp_path):
    from collections import Counter
    e = estat.Estatisticas(str(tmp_path / "uso.json"))
    e.por_dia = {f"2020-01-01+{i:04d}": Counter({"app_aberto": 1}) for i in range(450)}
    e._alterado = True
    e.gravar(forcar=True)
    assert len(e.por_dia) == 400


def test_servidor_grava_tudo_ao_desligar(tmp_path, monkeypatch, fake_models):
    from fastapi.testclient import TestClient
    arquivo = tmp_path / "uso.json"
    monkeypatch.setattr(main, "estatisticas", estat.Estatisticas(str(arquivo)))
    with TestClient(main.app) as c:  # "with" liga e desliga o servidor de verdade
        for _ in range(3):
            _evento(c, "app_aberto")
    salvo = json.loads(arquivo.read_text(encoding="utf-8"))
    assert sum(d.get("app_aberto", 0) for d in salvo["por_dia"].values()) == 3



def test_eventos_do_link_e_do_certificado(client):
    assert _evento(client, "simulador_link", "tocou").status_code == 204
    assert _evento(client, "simulador_link", "nao_tocou").status_code == 204
    assert _evento(client, "certificado").status_code == 204
    assert _evento(client, "simulador_link", "talvez").status_code == 400
    assert _total() == {"simulador_link:tocou": 1, "simulador_link:nao_tocou": 1, "certificado": 1}


def test_eventos_da_instalacao(client):
    assert _evento(client, "instalacao", "tela").status_code == 204
    assert _evento(client, "instalacao", "instalado").status_code == 204
    assert _evento(client, "instalacao", "outro").status_code == 400
    assert _total() == {"instalacao:tela": 1, "instalacao:instalado": 1}


def test_eventos_da_tarja_no_print(client):
    assert _evento(client, "print_tarja", "com").status_code == 204
    assert _evento(client, "print_tarja", "sem").status_code == 204
    assert _evento(client, "print_tarja", "talvez").status_code == 400
    assert _total() == {"print_tarja:com": 1, "print_tarja:sem": 1}


def test_eventos_da_revisao_dos_errados(client):
    assert _evento(client, "simulador_revisao", "iniciada").status_code == 204
    assert _evento(client, "simulador_revisao", "concluida").status_code == 204
    assert _evento(client, "simulador_revisao", "talvez").status_code == 400
    assert _total() == {"simulador_revisao:iniciada": 1, "simulador_revisao:concluida": 1}


def test_resultado_compartilhado_com_print_e_cadastro(client):
    assert _evento(client, "resultado_compartilhado", "print").status_code == 204
    assert _evento(client, "resultado_compartilhado", "cadastrar_contato").status_code == 204
    assert _evento(client, "resultado_compartilhado", "email").status_code == 400
    assert _total() == {"resultado_compartilhado:print": 1, "resultado_compartilhado:cadastrar_contato": 1}


def test_eventos_do_golpe_da_semana(client):
    for detalhe in ("aberto", "treino", "entendido"):
        assert _evento(client, "golpe_semana", detalhe).status_code == 204
    assert _evento(client, "golpe_semana", "outro").status_code == 400
    assert _total() == {"golpe_semana:aberto": 1, "golpe_semana:treino": 1, "golpe_semana:entendido": 1}


def test_eventos_do_detetive_sem_internet(client):
    for detalhe in ("com_sinais", "sem_sinais", "so_print", "retomada"):
        assert _evento(client, "analise_offline", detalhe).status_code == 204
    assert _evento(client, "analise_offline", "texto").status_code == 400
    assert len(_total()) == 4


def test_eventos_do_aviso_de_versao_nova(client):
    assert _evento(client, "versao_nova", "aviso").status_code == 204
    assert _evento(client, "versao_nova", "atualizou").status_code == 204
    assert _evento(client, "versao_nova", "v28").status_code == 400
    assert _total() == {"versao_nova:aviso": 1, "versao_nova:atualizou": 1}


def test_cors_permite_o_painel_mandar_a_senha_no_cabecalho(client):
    for caminho in ("/estatisticas", "/oficina/relatorio"):
        r = client.options(caminho, headers={
            "Origin": APP_ORIGIN,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        })
        assert r.status_code == 200
        assert r.headers["access-control-allow-origin"] == APP_ORIGIN
        assert "authorization" in r.headers["access-control-allow-headers"].lower()


def test_cors_nao_libera_a_senha_para_outros_sites(client):
    r = client.options("/estatisticas", headers={
        "Origin": "https://site-de-golpe.example",
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization",
    })
    assert r.headers.get("access-control-allow-origin") != "https://site-de-golpe.example"
