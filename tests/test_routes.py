"""Pruebas de rutas y selector de calculo-ingenieria-lamb (demo y LTI)."""


def _client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def _session(is_instructor: bool = True) -> str:
    from app import db, sessions

    db.init_db()
    uid = db.upsert_user(
        "u-test", "ctx-test", "profe" if is_instructor else "alumno",
        "Persona Test", "test@example.com",
    )
    return sessions.create_session(uid, "rl-test", "ctx-test", is_instructor)


def test_demo_selector_y_volver():
    with _client() as c:
        sel = c.get("/demo")
        assert sel.status_code == 200
        for path in (
            "viabilidad", "planificador", "diseno", "phd-tarifa",
            "prestamo", "punto-equilibrio", "financiacion", "restaurante",
        ):
            assert f'href="/demo/{path}?session=demo"' in sel.text
            page = c.get(f"/demo/{path}")
            assert page.status_code == 200, path
            assert 'href="/demo?session=demo"' in page.text


def test_lti_selector_y_paginas_con_sesion():
    token = _session(True)
    with _client() as c:
        sel = c.get(f"/tools?session={token}")
        assert sel.status_code == 200
        for path in ("viabilidad", "planificador", "diseno", "restaurante"):
            assert f'href="/tools/{path}?session={token}"' in sel.text
            page = c.get(f"/tools/{path}?session={token}")
            assert page.status_code == 200, path
            assert f'/tools?session={token}' in page.text


def test_demo_calculos_principales():
    with _client() as c:
        phd = c.post("/demo/phd-tarifa/calcular", json={
            "S": 30000, "ss_pct": 31.57, "ocd": 1200, "h": 1700,
            "alfa": 1.25, "delta": 1.4, "m": 9, "tis": 24, "iva": 21,
        })
        assert phd.status_code == 200
        assert phd.json()["phd"] == 23.92

        viab = c.post("/demo/viabilidad/calcular", json={
            "inversion_inicial": 50000, "tasa_descuento": 5,
            "flujos": [12000, 12000, 12000],
        })
        assert viab.status_code == 200
        assert -17322 < viab.json()["van"] < -17320

        qfd = c.post("/demo/diseno/calcular", json={
            "sub": "qfd",
            "requisitos": [{"id": 1, "nombre": "Req1", "importancia": 5},
                           {"id": 2, "nombre": "Req2", "importancia": 8}],
            "tecnicas": [{"id": 1, "nombre": "T1"}, {"id": 2, "nombre": "T2"}],
            "matriz": [[9, 0], [0, 9]],
        })
        assert qfd.status_code == 200
        assert qfd.json()["total"] == 117


def test_lti_calculo_restaurante():
    token = _session(False)
    with _client() as c:
        r = c.post(f"/tools/restaurante/calcular?session={token}", json={
            "S": 30000, "ss_pct": 31.57, "ocd": 1000, "h": 1760, "h_prod": 1200,
            "trabajadores": 15, "indirectos": 850000, "precio_adulto": 200,
            "precio_infantil": 100, "coste_adulto": 20, "coste_infantil": 15,
            "pct_adulto": 60, "pct_infantil": 40, "dias": 200, "inversion": 500000,
        })
        assert r.status_code == 200
        assert r.json()["phd"] == 22.99
