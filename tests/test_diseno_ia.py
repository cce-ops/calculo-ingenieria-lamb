"""Pruebas de la evaluación IA/local de PDS e Ishikawa y del proxy de IA."""

import json

from fastapi.testclient import TestClient


def _client():
    from app.main import app
    return TestClient(app)


def test_pds_local_detecta_ambiguedad_y_propone_correccion():
    with _client() as c:
        r = c.post("/demo/diseno/calcular", json={
            "sub": "pds",
            "texto": "La estructura debe ser resistente y fácil de usar",
        })
    assert r.status_code == 200
    data = r.json()
    assert data["origen"] == "local"
    assert data["correcto"] is False
    assert "resistente" in data["evaluacion"]
    assert "La estructura deberá" in data["correccion"]
    assert "[valor]" in data["correccion"]
    assert len(data["sugerencias"]) >= 2
    # Se conserva el desglose heredado de requisitos
    assert data["total"] == 1


def test_pds_local_acepta_especificacion_medible():
    with _client() as c:
        r = c.post("/demo/diseno/calcular", json={
            "sub": "pds",
            "texto": (
                "La estructura soportará una carga vertical de al menos 2,0 kN "
                "sin deformación permanente, verificable mediante ensayo según UNE-EN 1993."
            ),
        })
    data = r.json()
    assert data["correcto"] is True
    assert "2,0 kN" in data["evaluacion"]
    assert "UNE-EN 1993" in data["evaluacion"]
    assert data["correccion"]


def test_ishikawa_local_usa_categoria_y_corrige_juicio_de_valor():
    with _client() as c:
        r = c.post("/demo/diseno/calcular", json={
            "sub": "ishikawa",
            "problema": "El operario es un desastre",
            "categoria": "Mano de obra",
        })
    data = r.json()
    assert data["origen"] == "local"
    assert data["categoria"] == "Mano de obra"
    assert data["correcto"] is False
    assert "desastre" in data["evaluacion"]
    assert data["correccion"].startswith("El operario de [puesto]")
    assert data["sugerencias"]


def test_ishikawa_local_acepta_hecho_observable_y_conserva_categoria():
    with _client() as c:
        r = c.post("/demo/diseno/calcular", json={
            "sub": "ishikawa",
            "problema": "el par de apriete no se verifica en la línea 2",
            "categoria": "Métodos",
        })
    data = r.json()
    assert data["categoria"] == "Métodos"
    assert data["correcto"] is True
    assert data["correccion"].startswith("El par de apriete")


def test_ishikawa_pagina_tiene_pistas_por_categoria():
    with _client() as c:
        page = c.get("/demo/diseno")
    assert page.status_code == 200
    for categoria in ("Materiales", "Métodos", "Maquinaria", "Mano de obra", "Medio ambiente", "Medición"):
        assert f'value="{categoria}"' in page.text
    assert 'id="ishikawa-pista"' in page.text
    assert "actualizarCategoriaIshikawa" in page.text


def test_planificador_pert_valores_distintos_dan_probabilidades_variadas():
    with _client() as c:
        r = c.post("/demo/planificador/calcular", json={
            "modo": "avanzado",
            "usar_pert": True,
            "fecha_inicio": "2026-01-01",
            "actividades": [
                {"id": "A", "suceso_inicio": 1, "suceso_fin": 2, "t_opt": 1, "t_prob": 2, "t_pes": 4},
                {"id": "B", "suceso_inicio": 1, "suceso_fin": 3, "t_opt": 2, "t_prob": 4, "t_pes": 8},
                {"id": "C", "suceso_inicio": 2, "suceso_fin": 4, "t_opt": 3, "t_prob": 5, "t_pes": 9},
                {"id": "D", "suceso_inicio": 2, "suceso_fin": 5, "t_opt": 6, "t_prob": 10, "t_pes": 18},
                {"id": "B'", "suceso_inicio": 3, "suceso_fin": 5, "t_opt": 0, "t_prob": 0, "t_pes": 0},
                {"id": "C'", "suceso_inicio": 4, "suceso_fin": 5, "t_opt": 0, "t_prob": 0, "t_pes": 0},
            ],
        })
    assert r.status_code == 200
    data = r.json()
    assert data["varianza"] == 4.25
    probs = [f["P(t < T*)"] for f in data["tabla_plazos"]]
    assert probs[0] == "34.46 %"
    assert len(set(probs)) >= 5
    assert any("%" in p and p not in ("0.00 %", "100.00 %") for p in probs)


def test_normalizar_respuesta_gemini_json_estructurado():
    from app.routers.api import _normalizar_ia_respuesta

    contenido = {
        "correcto": False,
        "evaluacion": "Usa un adjetivo subjetivo.",
        "correccion": "La pieza deberá medir 20 mm como máximo.",
        "sugerencias": ["Sustituye «pequeña» por una cota."],
    }
    respuesta = {
        "candidates": [{
            "content": {"parts": [{"text": "```json\n" + json.dumps(contenido, ensure_ascii=False) + "\n```"}]}
        }]
    }
    out = _normalizar_ia_respuesta(respuesta)
    assert out["datos"]["correcto"] is False
    assert out["datos"]["correccion"].startswith("La pieza")
    assert out["feedbackIA"] == "Usa un adjetivo subjetivo."
    assert "La pieza" in out["texto"]


def test_api_analizar_envia_prompt_y_parsea_gemini(monkeypatch):
    from app import settings_store
    from app.routers import api as api_mod

    ajustes = {
        "ia_base_url": "https://ia.ejemplo.edu/v1",
        "ia_api_key": "clave-prueba",
        "ia_model": "gemini-prueba",
    }
    capturado = {}

    class FakeResponse:
        status_code = 200
        text = "ok"

        def json(self):
            contenido = {
                "correcto": True,
                "evaluacion": "Es medible.",
                "correccion": "La tinta tendrá una viscosidad de 18 s como máximo.",
                "sugerencias": ["Indica el método de medida."],
            }
            return {"candidates": [{"content": {"parts": [{"text": json.dumps(contenido, ensure_ascii=False)}]}}]}

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, json=None):
            capturado["url"] = url
            capturado["payload"] = json
            return FakeResponse()

    monkeypatch.setattr(api_mod.settings_store, "get", lambda key: ajustes.get(key))
    monkeypatch.setattr(api_mod.httpx, "AsyncClient", FakeAsyncClient)

    with _client() as c:
        r = c.post("/api/analizar", json={"tarea": "diseno_pds", "prompt": "Evalúa esta frase"})

    assert r.status_code == 200
    data = r.json()
    assert data["datos"]["correcto"] is True
    assert data["datos"]["correccion"].startswith("La tinta")
    assert captured_url_ok(capturado["url"], ajustes)
    assert capturado["payload"]["contents"][0]["parts"][0]["text"] == "Evalúa esta frase"


def captured_url_ok(url, ajustes):
    return (
        url == ajustes["ia_base_url"] + "/models/" + ajustes["ia_model"] + ":generateContent?key=" + ajustes["ia_api_key"]
    )


def test_admin_guarda_ajustes_ia_y_mantiene_secreto_blank(monkeypatch):
    from app import settings_store

    store = {}
    monkeypatch.setattr(settings_store, "get", lambda key: store.get(key))
    monkeypatch.setattr(settings_store, "set_value", lambda key, value: store.__setitem__(key, value))

    with _client() as c:
        login = c.post("/admin/login", data={"username": "admin", "password": "admin123"}, follow_redirects=False)
        assert login.status_code == 303
        r = c.post("/admin/settings", data={
            "lamb_api_base": "https://lamb.ejemplo.edu",
            "lamb_api_key": "lamb-key",
            "lti_consumer_key": "lti-key",
            "lti_secret": "lti-secret",
            "ia_base_url": "https://ia.ejemplo.edu/v1",
            "ia_api_key": "ia-key",
            "ia_model": "gemini-2.5",
        }, follow_redirects=False)
        assert r.status_code == 303
        assert store["ia_base_url"] == "https://ia.ejemplo.edu/v1"
        assert store["ia_api_key"] == "ia-key"
        assert store["ia_model"] == "gemini-2.5"

        # Un campo secreto vacío no borra el valor ya guardado.
        c.post("/admin/settings", data={"ia_model": "gemini-2.5-pro", "ia_api_key": ""})
        assert store["ia_api_key"] == "ia-key"
        assert store["ia_model"] == "gemini-2.5-pro"

        page = c.get("/admin")
        assert page.status_code == 200
        assert "gemini-2.5-pro" in page.text


def test_ia_es_opcional_para_considerar_herramienta_configurada(monkeypatch):
    from app import settings_store

    store = {
        "lamb_api_base": "https://lamb.ejemplo.edu",
        "lamb_api_key": "k",
        "lti_consumer_key": "c",
        "lti_secret": "s",
    }
    monkeypatch.setattr(settings_store, "get", lambda key: store.get(key))
    assert settings_store.is_configured() is True
    view = settings_store.public_view()
    assert view["ia_base_url_set"] is False
    assert view["ia_model_set"] is False
    assert view["lamb_api_base_set"] is True
    assert view["lamb_api_base"] == "https://lamb.ejemplo.edu"
