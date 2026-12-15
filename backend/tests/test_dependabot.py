"""Confere se o Dependabot cuida de todas as listas de bibliotecas do projeto.

Se alguém criar uma pasta nova com requirements.txt e esquecer de incluir em
.github/dependabot.yml, as bibliotecas dela nunca seriam atualizadas.
"""

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CONFIG = RAIZ / ".github" / "dependabot.yml"
IGNORAR = {".git", "node_modules", "__pycache__"}


def _pastas_com_requirements():
    pastas = set()
    for arquivo in RAIZ.rglob("requirements*.txt"):
        partes = arquivo.relative_to(RAIZ).parts
        if any(p in IGNORAR or p.startswith(("venv", ".venv")) for p in partes):
            continue
        pastas.add("/" + "/".join(partes[:-1]))
    return pastas


def _entradas():
    texto = CONFIG.read_text(encoding="utf-8")
    return re.findall(r'package-ecosystem:\s*([\w-]+)\s*\n\s*directory:\s*"([^"]+)"', texto)


def test_arquivo_existe_na_versao_2():
    texto = CONFIG.read_text(encoding="utf-8")
    assert re.search(r"^version:\s*2\s*$", texto, re.M)
    assert "\t" not in texto, "use espaços, não tab, no dependabot.yml"


def test_toda_pasta_com_requirements_esta_no_dependabot():
    cobertas = {pasta for eco, pasta in _entradas() if eco == "pip"}
    faltando = _pastas_com_requirements() - cobertas
    assert not faltando, f"inclua no .github/dependabot.yml (package-ecosystem: pip): {sorted(faltando)}"


def test_acoes_do_github_tambem_sao_atualizadas():
    assert ("github-actions", "/") in _entradas()


def test_cada_entrada_tem_horario():
    texto = CONFIG.read_text(encoding="utf-8")
    assert texto.count("package-ecosystem:") == texto.count("interval:")
