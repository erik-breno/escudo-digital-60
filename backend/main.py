import os
import re
import io
import json
import base64
import asyncio
from collections import OrderedDict
import edge_tts
from starlette.concurrency import run_in_threadpool
from gtts import gTTS
from typing import Optional, List
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("A variável GEMINI_API_KEY não foi encontrada no ambiente.")

client = genai.Client(api_key=GEMINI_API_KEY)

app = FastAPI(
    title="Escudo Digital 60+ API",
    description="Backend multimodal com proteção LGPD e voz neural instantânea para inclusão digital de idosos.",
    version="2.5.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def sanitize_pii(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b", "[CPF_OCULTO]", text)
    text = re.sub(r"\b(?:\+?55\s?)?(?:\(?\d{2}\)?\s?)?(?:9\d{4}|\d{4})-?\d{4}\b", "[TELEFONE_OCULTO]", text)
    text = re.sub(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", "[EMAIL_OCULTO]", text)
    text = re.sub(r"\b\d{13,19}\b", "[NUMERO_CONTA_OCULTO]", text)
    return text


class AnalyzeRequest(BaseModel):
    text: Optional[str] = ""
    image_base64: Optional[str] = None
    mime_type: Optional[str] = "image/jpeg"


class AnalyzeResponse(BaseModel):
    nivel_risco: str
    titulo_alerta: str
    sinais_alerta: List[str]
    acao_recomendada: str
    texto_para_audio: str


SYSTEM_PROMPT = """
Você é o assistente de segurança digital do projeto 'Escudo Digital 60+' (PET-IEG / UFOPA, Santarém - Pará).
Sua missão é analisar mensagens de texto ou capturas de tela (prints) de WhatsApp, SMS ou e-mail para ajudar pessoas idosas (60+) a identificarem golpes virtuais com clareza, acolhimento e linguagem simples.

REGRAS IMPORTANTES DE CALIBRAÇÃO:
1. Diferencie golpes reais de comunicações legítimas:
   - Se a imagem mostrar um perfil comercial oficial com selo de verificação azul/verde (como GovBR, Caixa, Banco do Brasil, INSS) apenas informando datas ou serviços sem pedir senha, código SMS ou Pix imediato, classifique como risco "BAIXO" (seguro/informativo), orientando sempre a conferir se eventuais sites terminam em '.gov.br' ou abrir o app oficial diretamente.
   - Classifique como "ALTO" quando houver pedido urgente de Pix/dinheiro para parente ou terceiro, links suspeitos que imitam bancos/governo (phishing), solicitação de senha/código de verificação, instalação de aplicativos externos ou cobrança de taxa para liberar prêmio/benefício.
   - Classifique como "MEDIO" quando a mensagem for ambígua, de remetente desconhecido ou contiver ofertas exageradas sem pedido direto de dinheiro.
2. Linguagem acessível:
   - Use frases curtas, diretas e sem jargões técnicos em inglês.
   - O campo 'texto_para_audio' deve ser um resumo fluido, natural e acolhedor para ser lido em voz alta para um idoso.

Responda EXCLUSIVAMENTE em JSON válido seguindo exatamente esta estrutura:
{
  "nivel_risco": "ALTO" | "MEDIO" | "BAIXO",
  "titulo_alerta": "Título curto e claro do resultado",
  "sinais_alerta": ["Ponto 1 observado na mensagem", "Ponto 2 observado"],
  "acao_recomendada": "Orientação prática do que o idoso deve fazer agora",
  "texto_para_audio": "Texto completo e natural para leitura em voz alta"
}
"""


@app.get("/")
def health_check():
    return {"status": "online", "service": "Escudo Digital 60+ API"}


@app.post("/analisar", response_model=AnalyzeResponse)
async def analisar_mensagem(req: AnalyzeRequest):
    clean_text = sanitize_pii(req.text or "")
    has_image = bool(req.image_base64)

    if not clean_text.strip() and not has_image:
        raise HTTPException(status_code=400, detail="Envie um texto ou uma imagem para análise.")

    contents = []

    if clean_text.strip():
        contents.append(f"Texto informado pelo usuário:\n\"\"\"{clean_text}\"\"\"")

    if has_image:
        try:
            b64_data = req.image_base64
            if "," in b64_data:
                b64_data = b64_data.split(",", 1)[1]
            image_bytes = base64.b64decode(b64_data)
            contents.append(
                types.Part.from_bytes(
                    data=image_bytes,
                    mime_type=req.mime_type or "image/jpeg"
                )
            )
            contents.append("Analise também todo o conteúdo visual, remetente, selos de verificação, links e textos presentes nesta captura de tela.")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Erro ao processar imagem enviada: {str(e)}")

    candidate_models = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]
    last_error = None

    config_kwargs = dict(
        system_instruction=SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=AnalyzeResponse,
        temperature=0.2,
    )
    # Raciocínio curto: a tarefa é de classificação, não precisa de "pensamento" longo
    if "thinking_level" in types.ThinkingConfig.model_fields:
        config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="low")
    config = types.GenerateContentConfig(**config_kwargs)

    for model_name in candidate_models:
        try:
            # Cliente assíncrono: não bloqueia o servidor enquanto espera o Gemini
            response = await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=config,
                ),
                timeout=MODEL_TIMEOUT_S,
            )
            if response.parsed is not None:
                return response.parsed
            parsed = json.loads(response.text.strip())
            return AnalyzeResponse(**parsed)
        except Exception as e:
            last_error = e
            continue

    raise HTTPException(status_code=502, detail=f"Falha ao consultar modelos de IA: {str(last_error)}")


MODEL_TIMEOUT_S = 30
AUDIO_CACHE_MAX = 200
AUDIO_CACHE: "OrderedDict[str, bytes]" = OrderedDict()
AUDIO_HEADERS = {"Cache-Control": "public, max-age=86400"}


def _cache_audio(key: str, data: bytes) -> None:
    AUDIO_CACHE[key] = data
    AUDIO_CACHE.move_to_end(key)
    while len(AUDIO_CACHE) > AUDIO_CACHE_MAX:
        AUDIO_CACHE.popitem(last=False)


def _gtts_bytes(texto: str) -> bytes:
    buf = io.BytesIO()
    gTTS(text=texto, lang="pt", tld="com.br", slow=False).write_to_fp(buf)
    return buf.getvalue()


@app.get("/falar")
async def gerar_audio_stream(text: str = Query(..., min_length=1, max_length=1500)):
    texto_limpo = text.strip()

    cached = AUDIO_CACHE.get(texto_limpo)
    if cached is not None:
        AUDIO_CACHE.move_to_end(texto_limpo)
        return StreamingResponse(io.BytesIO(cached), media_type="audio/mpeg", headers=AUDIO_HEADERS)

    # 1ª Tentativa: Voz Neural Francisca (Microsoft Edge Neural), enviada em streaming:
    # o navegador começa a tocar assim que chega o primeiro pedaço de áudio.
    try:
        communicate = edge_tts.Communicate(texto_limpo, voice="pt-BR-FranciscaNeural", rate="-4%")
        stream = communicate.stream()

        first_chunk = None
        async for chunk in stream:
            if chunk["type"] == "audio":
                first_chunk = chunk["data"]
                break

        if first_chunk:
            async def audio_gen():
                parts = [first_chunk]
                yield first_chunk
                async for chunk in stream:
                    if chunk["type"] == "audio":
                        parts.append(chunk["data"])
                        yield chunk["data"]
                _cache_audio(texto_limpo, b"".join(parts))

            return StreamingResponse(audio_gen(), media_type="audio/mpeg", headers=AUDIO_HEADERS)
    except Exception:
        pass

    # 2ª Tentativa (Fallback no servidor): Google TTS Brasil, em thread para não travar o servidor
    try:
        audio_bytes = await run_in_threadpool(_gtts_bytes, texto_limpo)
        _cache_audio(texto_limpo, audio_bytes)
        return StreamingResponse(io.BytesIO(audio_bytes), media_type="audio/mpeg", headers=AUDIO_HEADERS)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao gerar áudio: {str(e)}")