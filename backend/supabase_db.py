"""Acesso ao banco de dados do Supabase (PostgreSQL) pela API REST dele.

Usado para guardar, de forma permanente, a contagem de uso e os dados das
oficinas (no Render gratuito, arquivos são apagados a cada publicação).

Configuração (no Render, em Environment):
    SUPABASE_URL          ex.: https://abcdefgh.supabase.co
    SUPABASE_SERVICE_KEY  chave SECRETA do projeto (service_role ou sb_secret_...).
                          Nunca coloque essa chave no index.html nem no GitHub.

As tabelas são criadas com o arquivo backend/supabase/schema.sql.
"""

import logging
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger("escudo.supabase")

PAGINA = 1000  # o Supabase devolve no máximo 1000 linhas por pedido


class ClienteSupabase:
    def __init__(self, url: str, chave: str, transport: Optional[httpx.AsyncBaseTransport] = None):
        headers = {"apikey": chave, "Content-Type": "application/json"}
        # Chaves antigas (JWT) também vão no Authorization; as novas (sb_secret_...) só no apikey
        if not chave.startswith("sb_"):
            headers["Authorization"] = f"Bearer {chave}"
        # Aceita o endereço copiado com barra no fim ou com /rest/v1
        url = url.strip().rstrip("/").removesuffix("/rest/v1").rstrip("/")
        self._http = httpx.AsyncClient(
            base_url=url + "/rest/v1",
            headers=headers,
            timeout=10.0,
            transport=transport,
        )

    async def rpc(self, funcao: str, parametros: Dict[str, Any]) -> Any:
        r = await self._http.post(f"/rpc/{funcao}", json=parametros)
        r.raise_for_status()
        return r.json() if r.content else None

    async def inserir(self, tabela: str, linhas: List[dict], conflito: Optional[str] = None) -> None:
        """Insere linhas. Com 'conflito', repetições são ignoradas (vale a primeira)."""
        prefer = ["return=minimal"]
        params = {}
        if conflito:
            prefer.append("resolution=ignore-duplicates")
            params["on_conflict"] = conflito
        r = await self._http.post(f"/{tabela}", json=linhas, params=params, headers={"Prefer": ",".join(prefer)})
        r.raise_for_status()

    async def selecionar(
        self, tabela: str, filtros: Optional[Dict[str, str]] = None, ordem: Optional[str] = None
    ) -> List[dict]:
        """Busca todas as linhas (de 1000 em 1000). filtros: {"oficina": "eq.OF1"}."""
        linhas: List[dict] = []
        inicio = 0
        while True:
            params = {"select": "*", "limit": str(PAGINA), "offset": str(inicio), **(filtros or {})}
            if ordem:
                params["order"] = ordem
            r = await self._http.get(f"/{tabela}", params=params)
            r.raise_for_status()
            pagina = r.json()
            linhas.extend(pagina)
            if len(pagina) < PAGINA:
                return linhas
            inicio += PAGINA

    async def amostra(self, tabela: str) -> List[dict]:
        """Busca no máximo 1 linha: serve para conferir se a tabela existe e se a chave lê."""
        r = await self._http.get(f"/{tabela}", params={"select": "*", "limit": "1"})
        r.raise_for_status()
        return r.json()

    async def fechar(self) -> None:
        await self._http.aclose()
