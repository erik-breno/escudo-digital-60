"""Conferência da configuração do banco de dados (Supabase), para a equipe.

Responde "está tudo pronto para a oficina?" e, se não estiver, diz em
português o que corrigir: endereço errado, chave pública no lugar da
secreta, tabelas não criadas, projeto pausado, nenhuma oficina cadastrada...

Nunca devolve a chave: só o tipo dela (secreta, pública) e o endereço do projeto.
"""

import base64
import binascii
import json
import re
from typing import List, Optional
from urllib.parse import urlparse

import httpx

TABELAS = ("uso_diario", "oficinas", "oficina_respostas", "oficina_sus")

# Endereço de projeto do Supabase: https://<ref>.supabase.co
_URL_DE_PROJETO = re.compile(r"^https://[a-z0-9-]+\.supabase\.co$")

SCHEMA = "backend/supabase/schema.sql"
DICA_PAUSADO = (
    "No plano gratuito, o Supabase pausa o projeto depois de uns 7 dias sem uso: "
    "abra o painel do Supabase e, se aparecer \"Project paused\", clique em Restore project."
)


def normalizar_url(url: str) -> str:
    """Aceita o endereço com barra no fim ou com /rest/v1 (erros comuns ao copiar)."""
    url = (url or "").strip().rstrip("/")
    if url.endswith("/rest/v1"):
        url = url[: -len("/rest/v1")]
    return url.rstrip("/")


def tipo_da_chave(chave: str) -> str:
    """'secreta', 'publica' ou 'desconhecida'. Lê só o papel (role) das chaves antigas."""
    chave = (chave or "").strip()
    if chave.startswith("sb_secret_"):
        return "secreta"
    if chave.startswith("sb_publishable_"):
        return "publica"
    partes = chave.split(".")
    if len(partes) == 3:  # chave antiga (JWT): o papel fica no meio, em base64
        try:
            meio = partes[1] + "=" * (-len(partes[1]) % 4)
            papel = json.loads(base64.urlsafe_b64decode(meio)).get("role")
        except (binascii.Error, ValueError, AttributeError):
            papel = None
        if papel == "service_role":
            return "secreta"
        if papel == "anon":
            return "publica"
    return "desconhecida"


def _item(id_: str, situacao: str, titulo: str, detalhe: str = "") -> dict:
    return {"id": id_, "situacao": situacao, "titulo": titulo, "detalhe": detalhe}


def explicar_erro(erro: Exception, alvo: str) -> str:
    """Transforma o erro do Supabase numa instrução para a equipe."""
    if isinstance(erro, httpx.HTTPStatusError):
        status = erro.response.status_code
        try:
            corpo = erro.response.json()
            codigo = str(corpo.get("code", "")) if isinstance(corpo, dict) else ""
        except ValueError:
            codigo = ""
        if codigo in ("PGRST202", "PGRST205", "42P01", "42883") or status == 404:
            return f"{alvo} não existe no banco. Rode o arquivo {SCHEMA} inteiro no SQL Editor do Supabase."
        if codigo in ("PGRST204", "42703"):
            return f"{alvo} está desatualizada. Rode o {SCHEMA} de novo (ele não apaga os dados)."
        if status in (401, 403) or codigo == "42501":
            return (
                "O Supabase recusou a chave. Confira se SUPABASE_SERVICE_KEY é a chave SECRETA "
                "(sb_secret_... ou service_role), copiada inteira, sem espaços."
            )
        if status >= 500:
            return f"O Supabase não respondeu direito (erro {status}). {DICA_PAUSADO}"
        return f"O Supabase respondeu com erro {status} ao acessar {alvo}."
    if isinstance(erro, httpx.TimeoutException):
        return f"O Supabase demorou demais para responder. {DICA_PAUSADO}"
    if isinstance(erro, httpx.RequestError):
        return (
            "Não consegui conectar ao endereço do Supabase. Confira SUPABASE_URL: deve ser o "
            "Project URL, no formato https://abcdefgh.supabase.co. " + DICA_PAUSADO
        )
    return f"Erro inesperado ao acessar {alvo} ({type(erro).__name__})."


def _conferir_configuracao(url: str, chave: str) -> List[dict]:
    itens = []
    if "supabase.com" in url:
        itens.append(_item("endereco", "erro", "Endereço do projeto",
                           "SUPABASE_URL parece ser o endereço do painel do site. Use o Project URL, "
                           "no formato https://abcdefgh.supabase.co."))
    elif not url.startswith("https://"):
        itens.append(_item("endereco", "erro", "Endereço do projeto",
                           "SUPABASE_URL deve começar com https://."))
    elif not _URL_DE_PROJETO.match(url):
        itens.append(_item("endereco", "aviso", "Endereço do projeto",
                           f"{urlparse(url).netloc} não tem o formato comum (abcdefgh.supabase.co). "
                           "Se as próximas conferências passarem, está tudo bem."))
    else:
        itens.append(_item("endereco", "ok", "Endereço do projeto", urlparse(url).netloc))

    tipo = tipo_da_chave(chave)
    if tipo == "secreta":
        itens.append(_item("chave", "ok", "Chave do Supabase", "É a chave secreta, como deve ser."))
    elif tipo == "publica":
        itens.append(_item("chave", "erro", "Chave do Supabase",
                           "SUPABASE_SERVICE_KEY é a chave PÚBLICA (publishable ou anon). "
                           "Troque pela chave SECRETA (sb_secret_... ou service_role), em "
                           "Project Settings → API Keys."))
    else:
        itens.append(_item("chave", "aviso", "Chave do Supabase",
                           "Não reconheci o tipo da chave. A certa começa com sb_secret_ "
                           "(ou é a service_role, nas contas antigas)."))
    return itens


async def diagnosticar(
    *,
    url: str,
    chave: str,
    cliente,
    estatisticas,
    material_ok: bool,
    codigos_locais: Optional[List[str]] = None,
) -> dict:
    """Confere a configuração. cliente: ClienteSupabase ou None (sem Supabase)."""
    itens: List[dict] = []
    oficinas: List[str] = []

    if cliente is None:
        faltam = [nome for nome, valor in (("SUPABASE_URL", url), ("SUPABASE_SERVICE_KEY", chave)) if not valor]
        itens.append(_item(
            "configuracao", "erro", "Supabase não configurado",
            f"Falta {' e '.join(faltam) or 'o Supabase'} no Render (Environment). Sem o banco, a contagem "
            "de uso é apagada a cada nova publicação e o Modo Oficina só aceita os códigos de CODIGOS_OFICINA.",
        ))
        oficinas = sorted(c for c in (codigos_locais or []) if c)
    else:
        url = normalizar_url(url)
        itens.extend(_conferir_configuracao(url, chave))

        sem_conexao = False
        tabelas_ok = []
        for tabela in TABELAS:
            try:
                await cliente.amostra(tabela)
                tabelas_ok.append(tabela)
            except Exception as e:  # noqa: BLE001 - qualquer falha vira instrução
                itens.append(_item(f"tabela_{tabela}", "erro", f"Tabela {tabela}", explicar_erro(e, f"A tabela {tabela}")))
                if not isinstance(e, httpx.HTTPStatusError):
                    sem_conexao = True  # sem conexão: as próximas falhariam igual
                    break
        if len(tabelas_ok) == len(TABELAS):
            itens.append(_item("tabelas", "ok", "Tabelas criadas", ", ".join(TABELAS)))

        if not sem_conexao:
            try:
                await cliente.rpc("registrar_uso", {"itens": []})  # lista vazia: não grava nada
                itens.append(_item("gravacao", "ok", "Permissão para gravar", "O servidor consegue gravar no banco."))
            except Exception as e:  # noqa: BLE001
                itens.append(_item("gravacao", "erro", "Permissão para gravar", explicar_erro(e, "A função registrar_uso")))

            if "oficinas" in tabelas_ok:
                try:
                    linhas = await cliente.selecionar("oficinas", {"ativa": "is.true"})
                    oficinas = sorted(str(l.get("codigo", "")) for l in linhas)
                except Exception:  # noqa: BLE001 - a tabela respondeu há pouco; não repete o aviso
                    oficinas = []

        erro_envio = getattr(estatisticas, "ultimo_erro", None)
        pendentes = sum(getattr(estatisticas, "pendentes", {}).values())
        if erro_envio:
            itens.append(_item("contagem", "erro", "Envio da contagem de uso",
                               f"O último envio falhou; {pendentes} contagens esperam para ir ao banco "
                               "(o servidor tenta de novo a cada 30 segundos)."))
        else:
            itens.append(_item("contagem", "ok", "Envio da contagem de uso",
                               "Em dia." if not pendentes else f"{pendentes} contagens vão no próximo envio (a cada 30 segundos)."))

    if oficinas:
        itens.append(_item("oficinas", "ok", "Oficinas ativas", ", ".join(oficinas)))
    else:
        itens.append(_item("oficinas", "aviso", "Oficinas ativas",
                           "Nenhuma oficina ativa. Cadastre o código antes da oficina (veja o guia da equipe)."))

    itens.append(_item("material", "ok" if material_ok else "erro", "Perguntas do teste",
                       "dados/oficina.json carregado." if material_ok
                       else "O servidor não encontrou dados/oficina.json: o Modo Oficina fica desligado."))

    return {
        "banco": "supabase" if cliente is not None else "arquivo",
        "pronto": all(i["situacao"] != "erro" for i in itens),
        "oficinas_ativas": oficinas,
        "verificacoes": itens,
    }
