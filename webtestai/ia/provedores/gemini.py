"""
Provedor Gemini (Google). Movido de modules/ai_generator._call_gemini sem mudar o comportamento.

O plano chega aqui em JSON Schema padrão. Por padrão é convertido para o dialeto antigo do
Gemini ("type": "OBJECT", campo responseSchema), que é o formato validado nos sites reais.
Com GEMINI_SCHEMA=padrao no .env, vai como JSON Schema padrão (campo responseJsonSchema).
"""
import json
import time

import requests

from core import logger
from config.settings import GEMINI_API_KEY, AI_MODEL, AI_MAX_TOKENS, AI_TEMPERATURE, GEMINI_SCHEMA
from nucleo.contratos import PedidoIA, RespostaIA

NOME = "gemini"
GEMINI_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "{model}:generateContent?key={key}"
)


def disponivel() -> bool:
    return bool(GEMINI_API_KEY)


def descricao() -> str:
    return f"Modelo: {AI_MODEL} | temperatura {AI_TEMPERATURE}"


def para_dialeto_gemini(schema: dict) -> dict:
    """JSON Schema padrão -> dialeto antigo do Gemini (tipos em maiúsculas).
    Mantém properties, items, required, enum e description; o resto não é usado pelo plano."""
    out = {}
    for k, v in schema.items():
        if k == "type":
            out[k] = str(v).upper()
        elif k == "properties":
            out[k] = {nome: para_dialeto_gemini(sub) for nome, sub in v.items()}
        elif k == "items":
            out[k] = para_dialeto_gemini(v)
        elif k in ("required", "enum", "description"):
            out[k] = v
    return out


def _payload(pedido: PedidoIA) -> dict:
    config = {
        "maxOutputTokens":  AI_MAX_TOKENS,
        "temperature":      AI_TEMPERATURE,   # baixa = mesmo site, mesmo plano (antes: padrão alto = aleatório)
        "responseMimeType": "application/json",
    }
    if GEMINI_SCHEMA == "padrao":
        config["responseJsonSchema"] = pedido.schema
    else:
        config["responseSchema"] = para_dialeto_gemini(pedido.schema)   # força o formato do plano
    return {
        "system_instruction": {"parts": [{"text": pedido.instrucoes}]},
        "contents": [{"parts": [{"text": pedido.conteudo}]}],
        "generationConfig": config,
    }


def planejar(pedido: PedidoIA) -> RespostaIA:
    url = GEMINI_API_URL.format(model=AI_MODEL, key=GEMINI_API_KEY)
    payload = _payload(pedido)

    max_retries, retry_delay = 5, 2
    for attempt in range(1, max_retries + 1):
        try:
            with logger.console.status("[cyan]IA planejando cenários dentro do escopo...[/cyan]"):
                resp = requests.post(url, json=payload, timeout=180)
                resp.raise_for_status()
                data = resp.json()
            break
        except requests.exceptions.HTTPError as e:
            code = e.response.status_code
            if code in (429, 500, 503) and attempt < max_retries:
                wait = retry_delay * (2 ** (attempt - 1))
                logger.warning(f"Gemini respondeu {code}. Tentativa {attempt}/{max_retries}, aguardando {wait}s...")
                time.sleep(wait)
                continue
            logger.error(f"Erro HTTP {code}: {e.response.text[:300]}")
            if code == 404:
                logger.error(f"Modelo '{AI_MODEL}' não encontrado ou desligado pelo Google. "
                             "Troque AI_MODEL no config/.env (veja ai.google.dev/gemini-api/docs/models).")
            elif code in (400, 403):
                logger.error("Confira a GEMINI_API_KEY no config/.env (aistudio.google.com/app/apikey).")
            raise

    candidate = data["candidates"][0]
    if candidate.get("finishReason") == "MAX_TOKENS":
        logger.warning("Resposta truncada (MAX_TOKENS). Reduza max_cenarios ou aumente AI_MAX_TOKENS.")
    text = candidate["content"]["parts"][0]["text"]
    uso = data.get("usageMetadata") or {}
    return RespostaIA(plano=json.loads(text), provedor=NOME, modelo=AI_MODEL,
                      tokens_entrada=int(uso.get("promptTokenCount") or 0),
                      tokens_saida=int(uso.get("candidatesTokenCount") or 0))
