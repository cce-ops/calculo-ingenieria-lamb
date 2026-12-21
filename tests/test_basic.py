"""Pruebas básicas de calculo-ingenieria-lamb.

No requieren servidor levantado: usan TestClient para el healthz y llaman
directamente a las funciones puras de cálculo.
Se ejecutan con:  pytest tests/ -v
"""


def test_healthz():
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as client:
        resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_calculos_viabilidad():
    from app.tools.calculations import calcular_viabilidad
    r = calcular_viabilidad(50000, 0.05, [12000]*10)
    # VAN = -50000 + 12000 * 7.7217 ≈ 42660
    assert 42000 < r["van"] < 43000, r["van"]
    # TIR ≈ 20.6%
    assert 19 < r["tir"] < 22, r["tir"]
    # Payback ≈ 4.17 años
    assert 4 < r["payback"] < 4.3, r["payback"]


def test_calculos_planificador_basico():
    from app.tools.calculations import calcular_planificador_basico
    import datetime as dt
    tareas = [
        {"id": "A", "duracion": 3, "predecesores": ""},
        {"id": "B", "duracion": 4, "predecesores": "A"},
        {"id": "D", "duracion": 2, "predecesores": "B"},
        {"id": "F", "duracion": 3, "predecesores": "D"},
    ]
    r = calcular_planificador_basico(tareas, dt.date(2026, 1, 1))
    assert r["duracion_total"] == 12, r["duracion_total"]
    criticas = {f["id"] for f in r["tabla"] if f["critica"]}
    assert criticas == {"A", "B", "D", "F"}, criticas


def test_calculos_planificador_avanzado_pert():
    from app.tools.calculations import calcular_zaderenko
    import datetime as dt
    act = [
        {"id": "A", "suceso_inicio": 1, "suceso_fin": 2, "t_opt": 1, "t_prob": 2, "t_pes": 3},
        {"id": "B", "suceso_inicio": 2, "suceso_fin": 3, "t_opt": 2, "t_prob": 3, "t_pes": 4},
    ]
    r = calcular_zaderenko(act, usar_pert=True, fecha_inicio=dt.date(2026, 1, 1))
    assert r["duracion_proyecto"] == 5.0
    assert round(r["varianza"], 3) == 0.222
    assert r["camino_critico"] == "A – B"
    te = {f["Actividad"]: f["te"] for f in r["tabla_pert"]}
    assert te == {"A": 2.0, "B": 3.0}
    assert r["tabla_plazos"][0]["P(t < T*)"] == "1.70 %"


def test_calculos_planificador_avanzado_fijo():
    from app.tools.calculations import calcular_zaderenko
    import datetime as dt
    act = [
        {"id": "A", "suceso_inicio": 1, "suceso_fin": 2, "duracion": 1},
        {"id": "B", "suceso_inicio": 1, "suceso_fin": 3, "duracion": 2},
        {"id": "C", "suceso_inicio": 2, "suceso_fin": 4, "duracion": 3},
        {"id": "D", "suceso_inicio": 2, "suceso_fin": 5, "duracion": 6},
        {"id": "B'", "suceso_inicio": 3, "suceso_fin": 5, "duracion": 0},
        {"id": "C'", "suceso_inicio": 4, "suceso_fin": 5, "duracion": 0},
    ]
    r = calcular_zaderenko(act, usar_pert=False, fecha_inicio=dt.date(2026, 1, 1))
    assert r["duracion_proyecto"] == 7.0
    assert r["camino_critico"] == "A – D"
    assert r["varianza"] == 0.0


def test_calculos_amfe():
    from app.tools.calculations import calcular_amfe
    filas = [
        {"componente": "Bisagra", "modo_fallo": "Rotura", "severidad": 7, "ocurrencia": 4, "deteccion": 6},
        {"componente": "Tornillo", "modo_fallo": "Aflojamiento", "severidad": 8, "ocurrencia": 5, "deteccion": 6},
    ]
    r = calcular_amfe(filas)
    assert r[0]["npr"] == 7 * 4 * 6  # 168
    assert "Prioridad Media-Alta" in r[0]["sugerencia_sistema"]
    assert r[1]["npr"] == 8 * 5 * 6  # 240
    assert "Prioridad Media-Alta" in r[1]["sugerencia_sistema"]
    assert "Acción Urgente" not in r[1]["sugerencia_sistema"]  # S=8 < 9, no rojo


def test_calculos_qfd():
    from app.tools.calculations import calcular_qfd
    requisitos = [{"id": 1, "nombre": "Req1", "importancia": 5}, {"id": 2, "nombre": "Req2", "importancia": 8}]
    tecnicas = [{"id": 1, "nombre": "T1"}, {"id": 2, "nombre": "T2"}]
    matriz = [[9, 0], [0, 9]]
    r = calcular_qfd(requisitos, tecnicas, matriz)
    # Semántica del original: puntuación por columna técnica (CÓMO), ordenada desc.
    por_tecnica = {f["tecnica"]: f for f in r["filas"]}
    assert por_tecnica["T1"]["puntuacion_absoluta"] == 45
    assert por_tecnica["T2"]["puntuacion_absoluta"] == 72
    assert r["total"] == 117
    assert r["filas"][0]["tecnica"] == "T2"  # ranking descendente
    assert not r["alertas"]
