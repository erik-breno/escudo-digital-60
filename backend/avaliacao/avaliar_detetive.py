"""Mede a precisão do Detetive (etapa 6 do plano: "calibração da IA").

Passa cada mensagem de um conjunto já classificado (golpe ou não) pelo MESMO
caminho do app: máscara de dados pessoais -> Gemini -> regras do servidor.
Depois compara o nível de risco com a resposta certa e calcula acurácia,
sensibilidade, especificidade e precisão, com intervalo de confiança.

Uso (na pasta backend, com a GEMINI_API_KEY no backend/.env):

    python avaliacao/avaliar_detetive.py                 # conjunto inteiro
    python avaliacao/avaliar_detetive.py --limite 5      # teste rápido
    python avaliacao/avaliar_detetive.py --repeticoes 3  # mede a consistência

Roda no próprio computador, não no servidor do Render: não gasta o limite de
análises do app nem entra na contagem de uso do relatório. Cada mensagem é uma
consulta ao Gemini (atenção à cota da chave).

Os resultados ficam em avaliacao/resultados/<data-hora>/:
  relatorio.md    tabela para o relatório e os artigos
  resultados.csv  uma linha por mensagem (abre no Excel)
  resumo.json     os números, para comparar versões (ex.: antes e depois de mudar o prompt)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable, Optional

PASTA = Path(__file__).resolve().parent
BACKEND = PASTA.parent
CONJUNTO_PADRAO = PASTA / "mensagens.json"
NIVEIS = ("ALTO", "MEDIO", "BAIXO")
ORIGENS = ("exemplo-escrito", "real-anonimizado")

# Duas leituras do nível MÉDIO ("tenha cuidado"):
# - cautelosa (principal): MÉDIO conta como alerta, porque o app já manda desconfiar;
# - estrita: só ALTO conta como "é golpe".
REGRAS = {
    "cautelosa": {"ALTO", "MEDIO"},
    "estrita": {"ALTO"},
}


# ==========================================
# CONJUNTO DE MENSAGENS
# ==========================================
def carregar_conjunto(caminho: Path | str = CONJUNTO_PADRAO) -> list[dict]:
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    mensagens = dados["mensagens"] if isinstance(dados, dict) else dados
    ids = set()
    for i, m in enumerate(mensagens, 1):
        nome = f"mensagem {i} ({m.get('id', 'sem id')})"
        if not isinstance(m.get("id"), str) or not m["id"].strip():
            raise ValueError(f"{nome}: falta o 'id'")
        if m["id"] in ids:
            raise ValueError(f"{nome}: 'id' repetido")
        ids.add(m["id"])
        if not isinstance(m.get("golpe"), bool):
            raise ValueError(f"{nome}: 'golpe' deve ser true ou false (sem aspas)")
        if not isinstance(m.get("texto"), str) or not m["texto"].strip():
            raise ValueError(f"{nome}: 'texto' está vazio")
        if m.get("origem", "exemplo-escrito") not in ORIGENS:
            raise ValueError(f"{nome}: 'origem' deve ser um de {ORIGENS}")
    return mensagens


def normalizar_nivel(valor) -> Optional[str]:
    texto = unicodedata.normalize("NFKD", str(valor or "")).encode("ascii", "ignore").decode()
    texto = texto.strip().upper()
    return texto if texto in NIVEIS else None


# ==========================================
# AVALIAÇÃO
# ==========================================
def avaliar(
    mensagens: Iterable[dict],
    analisar: Callable[[str], dict],
    repeticoes: int = 1,
    pausa: float = 0.0,
    tentativas: int = 3,
    ao_progredir: Optional[Callable[[int, int, dict], None]] = None,
    dormir: Callable[[float], None] = time.sleep,
    espera_falha: float = 20.0,
) -> list[dict]:
    """Analisa cada mensagem e devolve uma linha por análise."""
    mensagens = list(mensagens)
    total = len(mensagens) * repeticoes
    linhas = []
    feito = 0
    for rep in range(1, repeticoes + 1):
        for m in mensagens:
            if feito and pausa:
                dormir(pausa)
            inicio = time.monotonic()
            resposta, erro = None, None
            for tentativa in range(1, tentativas + 1):
                try:
                    resposta = analisar(m["texto"])
                    erro = None
                    break
                except Exception as exc:  # falha do Gemini, cota, rede...
                    erro = f"{type(exc).__name__}: {exc}"[:300]
                    if tentativa < tentativas:
                        dormir(espera_falha * tentativa)  # Gemini sobrecarregado: espera mais a cada vez
            nivel = normalizar_nivel(resposta.get("nivel_risco")) if resposta else None
            if resposta and not nivel:
                erro = f"nível desconhecido: {resposta.get('nivel_risco')!r}"
            linha = {
                "id": m["id"],
                "categoria": m.get("categoria", ""),
                "origem": m.get("origem", "exemplo-escrito"),
                "golpe": m["golpe"],
                "repeticao": rep,
                "nivel": nivel,
                "verificacao_extra": bool(resposta and resposta.get("verificacao_extra")),
                "titulo": (resposta or {}).get("titulo_alerta", ""),
                "segundos": round(time.monotonic() - inicio, 2),
                "erro": erro,
            }
            linhas.append(linha)
            feito += 1
            if ao_progredir:
                ao_progredir(feito, total, linha)
    return linhas


def wilson(acertos: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalo de confiança de 95% de uma proporção (método de Wilson)."""
    if n == 0:
        return (0.0, 0.0)
    p = acertos / n
    base = 1 + z * z / n
    centro = (p + z * z / (2 * n)) / base
    margem = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / base
    return (max(0.0, centro - margem), min(1.0, centro + margem))


def _razao(a: int, b: int) -> Optional[float]:
    return a / b if b else None


def metricas(linhas: list[dict], regra: str = "cautelosa") -> dict:
    """Matriz de confusão e medidas. Análises que falharam ficam de fora (e são contadas)."""
    alerta = REGRAS[regra]
    validas = [l for l in linhas if l["nivel"]]
    vp = sum(1 for l in validas if l["golpe"] and l["nivel"] in alerta)
    fn = sum(1 for l in validas if l["golpe"] and l["nivel"] not in alerta)
    vn = sum(1 for l in validas if not l["golpe"] and l["nivel"] not in alerta)
    fp = sum(1 for l in validas if not l["golpe"] and l["nivel"] in alerta)
    n = len(validas)
    precisao = _razao(vp, vp + fp)
    sensibilidade = _razao(vp, vp + fn)
    f1 = (2 * precisao * sensibilidade / (precisao + sensibilidade)
          if precisao and sensibilidade else None)
    return {
        "regra": regra,
        "analises": n,
        "falhas": len(linhas) - n,
        "vp": vp, "fn": fn, "vn": vn, "fp": fp,
        "acuracia": _razao(vp + vn, n),
        "acuracia_ic95": wilson(vp + vn, n) if n else None,
        "sensibilidade": sensibilidade,   # dos golpes, quantos o Detetive pegou
        "especificidade": _razao(vn, vn + fp),  # das mensagens seguras, quantas não deram alarme
        "precisao": precisao,             # dos alarmes, quantos eram golpe de verdade
        "f1": f1,
    }


def matriz_por_nivel(linhas: list[dict]) -> dict:
    """Quantas mensagens de cada tipo receberam ALTO, MÉDIO e BAIXO."""
    tabela = {"golpe": Counter(), "seguro": Counter()}
    for l in linhas:
        if l["nivel"]:
            tabela["golpe" if l["golpe"] else "seguro"][l["nivel"]] += 1
    return {k: {n: v[n] for n in NIVEIS} for k, v in tabela.items()}


def por_categoria(linhas: list[dict], regra: str = "cautelosa") -> dict:
    alerta = REGRAS[regra]
    grupos = defaultdict(lambda: {"golpe": None, "analises": 0, "acertos": 0})
    for l in linhas:
        if not l["nivel"]:
            continue
        g = grupos[l["categoria"] or "(sem categoria)"]
        g["golpe"] = l["golpe"]
        g["analises"] += 1
        g["acertos"] += int((l["nivel"] in alerta) == l["golpe"])
    return dict(sorted(grupos.items(), key=lambda kv: (not kv[1]["golpe"], kv[0])))


def consistencia(linhas: list[dict]) -> Optional[float]:
    """Com repetições: em quantas mensagens o Detetive deu sempre o mesmo nível."""
    niveis = defaultdict(list)
    for l in linhas:
        niveis[l["id"]].append(l["nivel"])
    repetidas = [v for v in niveis.values() if len(v) > 1]
    if not repetidas:
        return None
    return sum(1 for v in repetidas if len(set(v)) == 1) / len(repetidas)


def erros_de_classificacao(linhas: list[dict], regra: str = "cautelosa") -> list[dict]:
    alerta = REGRAS[regra]
    return [l for l in linhas if l["nivel"] and (l["nivel"] in alerta) != l["golpe"]]


def resumir(linhas: list[dict], info: dict) -> dict:
    return {
        "info": info,
        "metricas": {regra: metricas(linhas, regra) for regra in REGRAS},
        "por_nivel": matriz_por_nivel(linhas),
        "por_categoria": por_categoria(linhas),
        "consistencia": consistencia(linhas),
        "verificacao_extra": sum(1 for l in linhas if l["verificacao_extra"]),
        "tempo_medio_s": round(sum(l["segundos"] for l in linhas) / len(linhas), 2) if linhas else None,
    }


# ==========================================
# RELATÓRIO
# ==========================================
def _pct(valor: Optional[float]) -> str:
    return "—" if valor is None else f"{valor * 100:.1f}%".replace(".", ",")


def relatorio_markdown(linhas: list[dict], resumo: dict) -> str:
    info = resumo["info"]
    m = resumo["metricas"]["cautelosa"]
    e = resumo["metricas"]["estrita"]
    golpes = sum(1 for l in linhas if l["golpe"] and l["repeticao"] == 1)
    seguras = sum(1 for l in linhas if not l["golpe"] and l["repeticao"] == 1)
    origens = Counter(l["origem"] for l in linhas if l["repeticao"] == 1)

    s = io.StringIO()
    s.write("# Precisão do Detetive de Golpes\n\n")
    s.write(f"- Data: {info['data']}\n")
    s.write(f"- Conjunto: `{info['conjunto']}` (versão `{info['conjunto_hash']}`): "
            f"{golpes} golpes e {seguras} mensagens seguras\n")
    s.write("- Origem das mensagens: " + ", ".join(f"{k}: {v}" for k, v in sorted(origens.items())) + "\n")
    s.write(f"- Instruções da IA (prompt): versão `{info['prompt_hash']}`, com {info.get('exemplos', 0)} exemplos; "
            f"modelos: {', '.join(info['modelos'])}\n")
    s.write(f"- Repetições: {info['repeticoes']}\n\n")

    if origens.get("exemplo-escrito") and not origens.get("real-anonimizado"):
        s.write("> ⚠️ Todas as mensagens foram escritas pela equipe. Para o artigo, inclua mensagens "
                "reais coletadas e anonimizadas: exemplos escritos costumam ser mais fáceis que os reais.\n\n")

    s.write("## Resultado principal (MÉDIO conta como alerta)\n\n")
    lo, hi = m["acuracia_ic95"] or (None, None)
    s.write("| Medida | Valor | O que significa |\n|---|---|---|\n")
    s.write(f"| Acurácia | {_pct(m['acuracia'])} (IC 95%: {_pct(lo)} a {_pct(hi)}) | acertos no total |\n")
    s.write(f"| Sensibilidade | {_pct(m['sensibilidade'])} | dos golpes, quantos o Detetive pegou |\n")
    s.write(f"| Especificidade | {_pct(m['especificidade'])} | das mensagens seguras, quantas não deram alarme |\n")
    s.write(f"| Precisão | {_pct(m['precisao'])} | dos alarmes, quantos eram golpe de verdade |\n")
    s.write(f"| F1 | {_pct(m['f1'])} | equilíbrio entre precisão e sensibilidade |\n\n")

    s.write("| | Deu alerta (ALTO/MÉDIO) | Disse seguro (BAIXO) |\n|---|---|---|\n")
    s.write(f"| Era golpe | {m['vp']} | {m['fn']} (golpe que passou) |\n")
    s.write(f"| Era seguro | {m['fp']} (alarme falso) | {m['vn']} |\n\n")

    s.write("## Leitura estrita (só ALTO conta como golpe)\n\n")
    s.write(f"Acurácia {_pct(e['acuracia'])} · sensibilidade {_pct(e['sensibilidade'])} · "
            f"especificidade {_pct(e['especificidade'])} · precisão {_pct(e['precisao'])}\n\n")

    s.write("## Níveis dados pelo Detetive\n\n| Era | ALTO | MÉDIO | BAIXO |\n|---|---|---|---|\n")
    for tipo, cont in resumo["por_nivel"].items():
        s.write(f"| {tipo} | {cont['ALTO']} | {cont['MEDIO']} | {cont['BAIXO']} |\n")
    s.write("\n")

    s.write("## Por categoria\n\n| Categoria | Tipo | Acertos |\n|---|---|---|\n")
    for cat, g in resumo["por_categoria"].items():
        s.write(f"| {cat} | {'golpe' if g['golpe'] else 'seguro'} | {g['acertos']} de {g['analises']} |\n")
    s.write("\n")

    s.write("## Outras informações\n\n")
    s.write(f"- Análises que falharam (fora da conta): {m['falhas']}\n")
    s.write(f"- Vezes em que as regras do servidor mudaram a resposta da IA: {resumo['verificacao_extra']}\n")
    s.write(f"- Tempo médio por análise: {str(resumo['tempo_medio_s']).replace('.', ',')} s\n")
    if resumo["consistencia"] is not None:
        s.write(f"- Consistência (mesmo nível em todas as repetições): {_pct(resumo['consistencia'])}\n")
    s.write("\n")

    erros = erros_de_classificacao(linhas)
    s.write("## Erros para revisar\n\n")
    if not erros:
        s.write("Nenhum erro de classificação.\n")
    else:
        s.write("| Mensagem | Era | Detetive disse | Título da resposta |\n|---|---|---|---|\n")
        for l in erros:
            titulo = l["titulo"].replace("|", "/")
            s.write(f"| {l['id']} | {'golpe' if l['golpe'] else 'seguro'} | {l['nivel']} | {titulo} |\n")
    falhas = [l for l in linhas if not l["nivel"]]
    if falhas:
        s.write("\n## Falhas\n\n")
        for l in falhas:
            s.write(f"- {l['id']}: {l['erro']}\n")
    return s.getvalue()


def resultados_csv(linhas: list[dict]) -> str:
    s = io.StringIO()
    campos = ["id", "categoria", "origem", "golpe", "repeticao", "nivel", "acertou",
              "verificacao_extra", "segundos", "titulo", "erro"]
    w = csv.DictWriter(s, fieldnames=campos, delimiter=";", lineterminator="\n")
    w.writeheader()
    for l in linhas:
        acertou = "" if not l["nivel"] else int((l["nivel"] in REGRAS["cautelosa"]) == l["golpe"])
        w.writerow({**{k: l.get(k) for k in campos}, "acertou": acertou,
                    "golpe": int(l["golpe"]), "verificacao_extra": int(l["verificacao_extra"]),
                    "segundos": str(l["segundos"]).replace(".", ","), "erro": l["erro"] or ""})
    return "﻿" + s.getvalue()


# ==========================================
# DETETIVE DE VERDADE (no próprio computador)
# ==========================================
def analisador_local(sem_exemplos: bool = False):
    """Usa o mesmo código do /analisar, sem gravar estatísticas nem respostas de oficina.

    sem_exemplos=True tira os exemplos das instruções da IA, para comparar as duas versões.
    """
    os.environ["STATS_FILE"] = ""
    os.environ["OFICINA_FILE"] = ""
    os.environ["SUPABASE_URL"] = ""
    os.environ["SUPABASE_SERVICE_KEY"] = ""
    if str(BACKEND) not in sys.path:
        sys.path.insert(0, str(BACKEND))
    import main  # noqa: E402  (carrega o backend/.env com a GEMINI_API_KEY)
    from fastapi.testclient import TestClient

    exemplos = [] if sem_exemplos else main.carregar_exemplos()
    main.SYSTEM_PROMPT = main.montar_prompt(exemplos)
    cliente = TestClient(main.app)

    def analisar(texto: str) -> dict:
        main.rate_limiter = main.RateLimiter()  # a avaliação não esbarra no limite do app
        resposta = cliente.post("/analisar", json={"text": texto})
        if resposta.status_code != 200:
            raise RuntimeError(f"HTTP {resposta.status_code}: {resposta.text[:200]}")
        return resposta.json()

    info = {
        "prompt_hash": hashlib.sha256(main.SYSTEM_PROMPT.encode("utf-8")).hexdigest()[:12],
        "modelos": list(main.MODELOS_IA),
        "exemplos": len(exemplos),
    }
    return analisar, info


def salvar(pasta: Path, linhas: list[dict], resumo: dict) -> str:
    pasta.mkdir(parents=True, exist_ok=True)
    texto = relatorio_markdown(linhas, resumo)
    (pasta / "relatorio.md").write_text(texto, encoding="utf-8")
    (pasta / "resultados.csv").write_text(resultados_csv(linhas), encoding="utf-8")
    (pasta / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    return texto


def main(argv: Optional[list[str]] = None, analisador=None) -> dict:
    p = argparse.ArgumentParser(description="Mede a precisão do Detetive de Golpes.")
    p.add_argument("--conjunto", default=str(CONJUNTO_PADRAO), help="arquivo JSON com as mensagens")
    p.add_argument("--repeticoes", type=int, default=1, help="quantas vezes analisar cada mensagem")
    p.add_argument("--pausa", type=float, default=6.0, help="segundos entre análises (cota do Gemini)")
    p.add_argument("--tentativas", type=int, default=3, help="tentativas por mensagem se o Gemini falhar")
    p.add_argument("--limite", type=int, default=0, help="usar só as N primeiras mensagens de cada tipo")
    p.add_argument("--saida", default="", help="pasta dos resultados")
    p.add_argument("--sem-exemplos", action="store_true",
                   help="tira os exemplos das instruções da IA (para comparar com e sem)")
    args = p.parse_args(argv)

    caminho = Path(args.conjunto)
    mensagens = carregar_conjunto(caminho)
    if args.limite:
        golpes = [m for m in mensagens if m["golpe"]][: args.limite]
        seguras = [m for m in mensagens if not m["golpe"]][: args.limite]
        mensagens = golpes + seguras

    analisar, info = analisador() if analisador else analisador_local(sem_exemplos=args.sem_exemplos)
    agora = datetime.now()
    info = {
        **info,
        "data": agora.strftime("%d/%m/%Y %H:%M"),
        "conjunto": caminho.name,
        "conjunto_hash": hashlib.sha256(caminho.read_bytes()).hexdigest()[:12],
        "mensagens": len(mensagens),
        "repeticoes": args.repeticoes,
    }

    def progresso(feito, total, linha):
        estado = linha["nivel"] or "FALHOU"
        certo = "" if not linha["nivel"] else (
            " ✓" if (linha["nivel"] in REGRAS["cautelosa"]) == linha["golpe"] else " ✗")
        print(f"[{feito}/{total}] {linha['id']}: {estado}{certo}", flush=True)

    linhas = avaliar(mensagens, analisar, repeticoes=args.repeticoes, pausa=args.pausa,
                     tentativas=args.tentativas, ao_progredir=progresso)
    resumo = resumir(linhas, info)
    pasta = Path(args.saida) if args.saida else PASTA / "resultados" / agora.strftime("%Y-%m-%d_%H%M")
    texto = salvar(pasta, linhas, resumo)
    print()
    print(texto)
    print(f"Resultados salvos em {pasta}")
    return resumo


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # emojis e acentos no terminal do Windows
    main()
