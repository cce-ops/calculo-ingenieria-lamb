"""Endpoint proxy de análisis con IA.

El frontend envía los archivos (ya extraídos en el navegador) y este endpoint
los reenvía al servicio de IA de la universidad usando credenciales de servidor
configuradas por el administrador en /admin (ia_base_url, ia_api_key, ia_model).

NOTA: el formato de llamada y la URL dependen del proveedor de IA que la
universidad proporcione. A continuación se usa un esquema compatible con
Gemini como plantilla; habrá que adaptar la URL, los encabezados y el cuerpo
de la petición según lo que indique Servicios TI.
"""

import json
import re

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
import httpx

from .. import settings_store

router = APIRouter()


def _texto_desde_respuesta(data: dict) -> str:
    """Extrae el texto de una respuesta tipo Gemini, OpenAI-compatible o directa."""
    if not isinstance(data, dict):
        return ""
    textos: list[str] = []

    candidatos = data.get("candidates")
    if isinstance(candidatos, list):
        for candidato in candidatos:
            contenido = candidato.get("content") if isinstance(candidato, dict) else None
            partes = contenido.get("parts") if isinstance(contenido, dict) else None
            if isinstance(partes, list):
                for parte in partes:
                    if isinstance(parte, dict) and isinstance(parte.get("text"), str):
                        textos.append(parte["text"])

    if not textos:
        choices = data.get("choices")
        if isinstance(choices, list):
            for choice in choices:
                mensaje = choice.get("message") if isinstance(choice, dict) else None
                if isinstance(mensaje, dict) and isinstance(mensaje.get("content"), str):
                    textos.append(mensaje["content"])

    if textos:
        return "\n".join(textos).strip()

    for clave in ("texto", "text", "respuesta", "contenido"):
        valor = data.get(clave)
        if isinstance(valor, str) and valor.strip():
            return valor.strip()
    return ""


def _parsear_json_de_texto(texto: str) -> dict | None:
    """Intenta extraer un objeto JSON aunque venga envuelto en markdown."""
    limpio = (texto or "").strip()
    if not limpio:
        return None
    sin_cercas = re.sub(r"^```(?:json)?\s*", "", limpio, flags=re.IGNORECASE)
    sin_cercas = re.sub(r"\s*```$", "", sin_cercas)
    for candidato in (sin_cercas, limpio):
        try:
            obj = json.loads(candidato)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    inicio = limpio.find("{")
    fin = limpio.rfind("}")
    if inicio != -1 and fin > inicio:
        try:
            obj = json.loads(limpio[inicio:fin + 1])
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return None


def _normalizar_ia_respuesta(data: dict) -> dict:
    """Normaliza respuestas de IA heterogéneas.

    Devuelve las claves históricas (simulador, feedbackIA, erroresTypicos)
    y, además, `datos` (objeto JSON parseado si el modelo respondió en JSON)
    y `texto` (texto bruto). Así sirve tanto para el corrector de tareas como
    para PDS/Ishikawa u otras herramientas que pidan JSON estructurado.
    """
    obj = data if isinstance(data, dict) else {}
    texto = _texto_desde_respuesta(obj)
    datos: dict = {}
    if texto:
        parseado = _parsear_json_de_texto(texto)
        if isinstance(parseado, dict):
            datos = parseado
    if not datos:
        claves_estructuradas = {
            "feedbackIA", "simulador", "erroresTypicos",
            "correcto", "evaluacion", "correccion", "sugerencias",
        }
        if any(k in obj for k in claves_estructuradas):
            datos = obj

    feedback = datos.get("feedbackIA") or obj.get("feedbackIA") or ""
    if not feedback:
        if datos.get("evaluacion"):
            feedback = str(datos["evaluacion"])
        elif texto and not datos:
            feedback = texto
        elif texto and not any(k in datos for k in ("evaluacion", "correccion")):
            feedback = texto

    simulador = datos.get("simulador") or obj.get("simulador") or {}
    if not isinstance(simulador, dict):
        simulador = {}
    errores = datos.get("erroresTypicos") or obj.get("erroresTypicos") or []
    if not isinstance(errores, list):
        errores = []

    return {
        "simulador": simulador,
        "feedbackIA": str(feedback),
        "erroresTypicos": errores,
        "datos": datos,
        "texto": texto,
    }


@router.post("/api/analizar")
async def api_analizar(request: Request):
    ia_base = settings_store.get("ia_base_url")
    ia_key = settings_store.get("ia_api_key")
    ia_model = settings_store.get("ia_model")

    if not all([ia_base, ia_key, ia_model]):
        return JSONResponse(
            {"error": "Servicio de IA no configurado. Contacte con el administrador (/admin)."},
            status_code=500,
        )

    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "Cuerpo de petición inválido."}, status_code=400)

    tarea = body.get("tarea", "inventario")
    archivos = body.get("archivos", [])
    prompt = body.get("prompt", "")
    partes_extra = body.get("partes", [])

    partes = [{"text": prompt}]
    for p in partes_extra:
        if isinstance(p, dict):
            partes.append(p)

    url = f"{ia_base.rstrip('/')}/models/{ia_model}:generateContent?key={ia_key}"

    payload = {
        "contents": [{"parts": partes}],
        "generationConfig": {
            "temperature": 0.3,
            "maxOutputTokens": 1200,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(url, json=payload)
    except httpx.RequestError as e:
        return JSONResponse({"error": f"No se pudo contactar con el servicio de IA: {str(e)}"}, status_code=502)

    if resp.status_code >= 400:
        return JSONResponse(
            {"error": f"El servicio de IA respondió {resp.status_code}: {resp.text[:200]}"},
            status_code=502,
        )

    try:
        data = resp.json()
    except Exception:
        return JSONResponse({"error": "Respuesta inválida del servicio de IA."}, status_code=502)

    resultado = _normalizar_ia_respuesta(data)
    return JSONResponse(resultado)


@router.get("/api/healthz")
async def api_healthz():
    return JSONResponse({"status": "ok"})
