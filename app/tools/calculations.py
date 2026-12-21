"""Lógica de cálculo pura de las tres herramientas de ingeniería.

Portada de `cce-ops/herramientas-ingenieria` (views/diseno_producto.py,
views/planificador.py, views/viabilidad.py). Aquí no hay Streamlit:
solo funciones que reciben datos y devuelven diccionarios/listas listas para
serializar a JSON y mostrar en el frontend.

Las funciones mantienen los mismos nombres y comportamiento que el original,
incluyendo las decisiones de diseño que los tests fijan (por ejemplo, AMFE
marca 🔴 solo cuando Severidad >= 9, aunque el texto de ayuda diga otra cosa).
"""

from __future__ import annotations

import datetime as _dt
import math
from typing import Any

import networkx as nx
import numpy as np
import numpy_financial as npf

try:
    from scipy import stats as _stats
except Exception:  # pragma: no cover
    _stats = None

# Días laborables lunes a viernes (sin festivos), como en el original.
try:
    from pandas.tseries.offsets import CustomBusinessDay as _CBD
    _DIAS_LABORABLES = _CBD(weekmask="Mon Tue Wed Thu Fri")
except Exception:  # pragma: no cover
    _DIAS_LABORABLES = None

_DIAS_ES = {"Mon": "lun", "Tue": "mar", "Wed": "mié", "Thu": "jue",
            "Fri": "vie", "Sat": "sáb", "Sun": "dom"}


def _fecha_laborable(inicio: _dt.date, valor: float) -> str:
    """Fecha = inicio + N días laborables; devuelve 'ddd dd/mm'."""
    if _DIAS_LABORABLES is None:
        f = inicio + _dt.timedelta(days=int(round(valor)))
        return f"{_DIAS_ES.get(f.strftime('%a'), '')} {f.strftime('%d/%m')}"
    f = inicio + int(round(valor)) * _DIAS_LABORABLES
    return f"{_DIAS_ES.get(f.strftime('%a'), '')} {f.strftime('%d/%m')}"


def _r(valor: float, n: int = 2) -> float:
    """Redondeo seguro (None -> 0.0)."""
    if valor is None:
        return 0.0
    return round(float(valor), n)


def _fmt_num(valor: float) -> str:
    valor = float(valor)
    if abs(valor - round(valor)) < 1e-9:
        return str(int(round(valor)))
    return f"{valor:.3f}".rstrip("0").rstrip(".")


def _normal_cdf(x: float) -> float:
    """Φ(x): CDF de la normal estándar."""
    if _stats is not None:
        return float(_stats.norm.cdf(x))
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

# ---------------------------------------------------------------------------
# Utilidades numéricas
# ---------------------------------------------------------------------------


def _round2(x: float | None) -> float | None:
    if x is None:
        return None
    return round(float(x), 2)


# ===========================================================================
# 1. VIABILIDAD (VAN, TIR, Payback)
# ===========================================================================

def calcular_viabilidad(inversion_inicial: float, tasa_descuento: float,
                        flujos: list[float]) -> dict[str, Any]:
    """Calcula VAN, TIR y Payback para una inversión y una serie de flujos.

    Parámetros
    ----------
    inversion_inicial : float
        Inversión en el periodo 0 (se trata como flujo negativo en t=0).
    tasa_descuento : float
        Tasa de descuento anual (ej. 0.05 para 5%).
    flujos : list[float]
        Flujos de caja netos por periodo (t=1..n).

    Devuelve
    --------
    dict con VAN, TIR, Payback y la tabla de flujos descontados.
    """
    # El flujo en t=0 es -inversion_inicial
    cash_flows = [-inversion_inicial] + list(flujos)

    # VAN
    van = npf.npv(tasa_descuento, cash_flows)

    # TIR — numpy_financial puede devolver nan si no hay cambio de signo
    try:
        tir = npf.irr(cash_flows)
        if tir is None or math.isnan(tir):
            tir = None
    except Exception:
        tir = None

    # Payback con interpolación lineal
    acumulado = 0.0
    payback = None
    for i, cf in enumerate(cash_flows):
        acumulado += cf
        if acumulado >= 0 and i > 0:
            prev = acumulado - cf
            # payback = (i-1) + (0 - prev) / (cf)
            payback = (i - 1) + (0.0 - prev) / cf if cf != 0 else float(i - 1)
            break

    # Tabla de flujos descontados para el frontend
    tabla = []
    acumulado_descontado = 0.0
    for i, cf in enumerate(cash_flows):
        dfactor = 1.0 / ((1.0 + tasa_descuento) ** i)
        dc = cf * dfactor
        acumulado_descontado += dc
        tabla.append({
            "periodo": i,
            "flujo": round(cf, 2),
            "factor_descuento": round(dfactor, 6),
            "flujo_descontado": round(dc, 2),
            "acumulado": round(acumulado_descontado, 2),
        })

    return {
        "inversion_inicial": round(inversion_inicial, 2),
        "tasa_descuento": round(tasa_descuento, 4),
        "van": _round2(van),
        "tir": _round2(tir * 100) if tir is not None else None,  # en %
        "payback": _round2(payback),
        "tabla": tabla,
    }


# ===========================================================================
# 2. PLANIFICADOR — MODO BÁSICO (PERT/CPM, AON)
# ===========================================================================

def _aon_to_aoa(grafo_aon, duraciones: dict) -> tuple:
    """Convierte un grafo AON (actividades como nodos) a AOA (PERT: actividades
    como aristas). Portado del repo original ``views/planificador.py``.

    - Todas las actividades sin predecesores parten del mismo suceso inicial (1).
    - Cada actividad termina en un suceso propio.
    - Si una actividad tiene varios predecesores, se enlaza al que termina más
      tarde y se añaden actividades ficticias desde los demás.
    - Si hay varias actividades finales, se unen con ficticias al suceso final.

    Devuelve (grafo_aoa, mapping). El grafo AOA tiene como nodos los sucesos y
    como aristas las actividades, con atributos ``act``, ``te`` (duración) y
    ``ficticia`` (bool).
    """
    orden = list(nx.topological_sort(grafo_aon))
    pos_orden = {act: i for i, act in enumerate(orden)}

    early = {}
    for act in orden:
        preds = list(grafo_aon.predecessors(act))
        early[act] = max(
            (early[p] + duraciones.get(p, 0) for p in preds), default=0.0
        )

    actividades = sorted(
        orden, key=lambda a: (early[a], duraciones.get(a, 0), pos_orden[a])
    )

    grafo_aoa = nx.DiGraph()
    suceso_inicial = 1
    siguiente_suceso = 2
    fin_actividad = {}

    for act in actividades:
        preds = list(grafo_aon.predecessors(act))
        if not preds:
            i = suceso_inicial
        elif len(preds) == 1:
            i = fin_actividad[preds[0]]
        else:
            dominante = max(
                preds,
                key=lambda p: (
                    fin_actividad[p],
                    early[p] + duraciones.get(p, 0),
                    duraciones.get(p, 0),
                ),
            )
            i = fin_actividad[dominante]

        j = siguiente_suceso
        siguiente_suceso += 1
        fin_actividad[act] = j
        grafo_aoa.add_edge(i, j, act=act, te=duraciones[act], dur=duraciones[act], ficticia=False)

        if len(preds) > 1:
            for p in preds:
                if p == dominante:
                    continue
                fi = fin_actividad[p]
                if fi != i and not grafo_aoa.has_edge(fi, i):
                    grafo_aoa.add_edge(
                        fi, i, act=f"Fict_{p}", te=0, dur=0, ficticia=True
                    )

    terminales = [a for a in orden if grafo_aon.out_degree(a) == 0]
    if len(terminales) > 1:
        final = max(
            terminales,
            key=lambda a: (early[a] + duraciones.get(a, 0), fin_actividad[a]),
        )
        nodo_final = fin_actividad[final]
        if any(fin_actividad[a] > nodo_final for a in terminales):
            nodo_final = siguiente_suceso
            siguiente_suceso += 1
            grafo_aoa.add_node(nodo_final)
            for a in terminales:
                fi = fin_actividad[a]
                if fi != nodo_final:
                    grafo_aoa.add_edge(fi, nodo_final, act=f"Fict_{a}", te=0, dur=0, ficticia=True)
        else:
            for a in terminales:
                if a == final:
                    continue
                fi = fin_actividad[a]
                if fi != nodo_final:
                    grafo_aoa.add_edge(fi, nodo_final, act=f"Fict_{a}", te=0, dur=0, ficticia=True)

    return grafo_aoa, {n: n for n in grafo_aoa.nodes()}


def calcular_planificador_basico(
    tareas: list[dict[str, Any]], fecha_inicio: _dt.date, usar_pert: bool = False
) -> dict[str, Any]:
    """Calcula el camino crítico (PERT/CPM, red AON) para una lista de tareas.

    Cada tarea es un dict con claves:
        id, nombre (o tarea), duracion, predecesores (lista o string separada por comas)
    Si usar_pert=True, se esperan las claves t_opt, t_prob, t_pes y se calcula:
        te = (to + 4*tm + tp) / 6 ; var = ((tp - to) / 6) ** 2

    Devuelve dict con duracion_total, tabla, Gantt, grafo AOA y todas las tablas
    adicionales (holgura, tiempos esperados, calendario, probabilidad).
    """
    # Construir grafo dirigido
    G = nx.DiGraph()
    duraciones = {}
    nombres = {}
    tiempos_pert = {}  # id -> {to, tm, tp, te, var}

    for t in tareas:
        tid = str(t.get("id") or t.get("tarea") or t.get("nombre"))
        nombre = str(t.get("nombre") or t.get("tarea") or tid)
        nombres[tid] = nombre
        if usar_pert:
            to = float(t.get("t_opt", 0) or 0)
            tm = float(t.get("t_prob", 0) or 0)
            tp = float(t.get("t_pes", 0) or 0)
            te = (to + 4 * tm + tp) / 6.0
            var = ((tp - to) / 6.0) ** 2
            duraciones[tid] = te
            tiempos_pert[tid] = {"to": to, "tm": tm, "tp": tp, "te": te, "var": var}
        else:
            dur = float(t.get("duracion", t.get("Duración", 0)) or 0)
            duraciones[tid] = dur
            tiempos_pert[tid] = {"to": dur, "tm": dur, "tp": dur, "te": dur, "var": 0.0}
        G.add_node(tid)

    for t in tareas:
        tid = str(t.get("id") or t.get("tarea") or t.get("nombre"))
        preds_raw = t.get("predecesores", t.get("Predecesores", ""))
        if isinstance(preds_raw, str):
            preds = [p.strip() for p in preds_raw.split(",") if p.strip()]
        elif isinstance(preds_raw, list):
            preds = [str(p) for p in preds_raw]
        else:
            preds = []
        for pid in preds:
            G.add_edge(pid, tid)

    # Detectar ciclos
    try:
        nx.find_cycle(G)
        ciclo = True
    except nx.NetworkXNoCycle:
        ciclo = False

    if ciclo:
        return {
            "error": "ciclo",
            "mensaje": "Se detectó un ciclo en las precedencias de las tareas. No se puede calcular el camino crítico.",
        }

    # Orden topológico
    orden = list(nx.topological_sort(G))

    # Pase adelante: ES, EF
    es = {}
    ef = {}
    for tid in orden:
        if not list(G.predecessors(tid)):
            es[tid] = 0.0
        else:
            es[tid] = max(ef[p] for p in G.predecessors(tid))
        ef[tid] = es[tid] + duraciones[tid]

    duracion_total = max(ef.values()) if ef else 0.0

    # Pase atrás: LF, LS
    lf = {}
    ls = {}
    for tid in reversed(orden):
        if not list(G.successors(tid)):
            lf[tid] = duracion_total
        else:
            lf[tid] = min(ls[s] for s in G.successors(tid))
        ls[tid] = lf[tid] - duraciones[tid]

    # Camino crítico (LS - ES = 0) y varianza del proyecto
    criticos = [n for n in orden if abs(ls[n] - es[n]) < 1e-5]
    var_proy = sum(tiempos_pert[n]["var"] for n in criticos)

    # Tabla
    tabla = []
    for tid in orden:
        holgura = ls[tid] - es[tid]
        critica = holgura == 0
        tabla.append({
            "id": tid,
            "actividad": nombres[tid],
            "duracion": duraciones[tid],
            "ES": es[tid],
            "EF": ef[tid],
            "LS": ls[tid],
            "LF": lf[tid],
            "holgura": holgura,
            "critica": critica,
            "CC": "Sí" if critica else "No",  # clave usada por los tests
        })

    # Datos de Gantt
    gantt = {
        "tareas": [r["actividad"] for r in tabla],
        "inicio": [r["ES"] for r in tabla],
        "fin": [r["EF"] for r in tabla],
        "critica": ["Sí" if r["critica"] else "No" for r in tabla],
    }

    # Fechas calendario
    fecha_inicio_dt = _dt.datetime.combine(fecha_inicio, _dt.time.min)
    for r in tabla:
        r["fecha_inicio"] = (fecha_inicio_dt + _dt.timedelta(days=r["ES"])).date().isoformat()
        r["fecha_fin"] = (fecha_inicio_dt + _dt.timedelta(days=r["EF"])).date().isoformat()

    # --- Grafo AOA para el diagrama PERT estilo apuntes/Streamlit ---
    grafo_aoa, _ = _aon_to_aoa(G.copy(), duraciones)
    nodos_aoa = list(nx.topological_sort(grafo_aoa))
    t_early = {n: 0.0 for n in nodos_aoa}
    for n in nodos_aoa:
        for p in grafo_aoa.predecessors(n):
            t_early[n] = max(t_early[n], t_early[p] + grafo_aoa[p][n].get("te", 0.0))
    t_last = {}
    for n in nodos_aoa:
        t_last[n] = t_early[n] if grafo_aoa.out_degree(n) == 0 else float("inf")
    for n in reversed(nodos_aoa):
        sucesores = list(grafo_aoa.successors(n))
        if sucesores:
            t_last[n] = min(t_last[s] - grafo_aoa[n][s].get("te", 0.0) for s in sucesores)

    aristas_aoa = []
    for u, v, datos in grafo_aoa.edges(data=True):
        act = datos.get("act", "")
        if act.startswith("Fict_"):
            act = act.split("_", 1)[1] + "'"  # Fict_D -> D'
        critica = (
            abs(t_early[u] + datos.get("te", 0.0) - t_early[v]) < 1e-5
            and abs(t_last[v] - t_early[v]) < 1e-5
        )
        aristas_aoa.append({
            "u": u, "v": v, "act": act,
            "dur": datos.get("te", 0.0),
            "ficticia": datos.get("ficticia", False),
            "critica": critica,
        })

    # --- Tabla de holgura AOA (estilo apuntes) ---
    tabla_holgura = []
    for a in aristas_aoa:
        u, v = a["u"], a["v"]
        dij = a["dur"]
        ti, tj = t_early[u], t_early[v]
        tis, tjs = t_last[u], t_last[v]
        htij = tjs - ti - dij
        tabla_holgura.append({
            "Actividad": f"{u}-{v}", "Nombre": a["act"], "dij": _r(dij),
            "ti": _r(ti), "tj": _r(tj), "t*i": _r(tis), "t*j": _r(tjs),
            "Hi": _r(tis - ti), "Hj": _r(tjs - tj), "HTij": _r(htij),
            "CC": "CC" if abs(htij) < 1e-5 else "-",
        })
    tabla_holgura.sort(key=lambda f: (f["ti"], f["Nombre"]))

    # --- Tiempos esperados y varianzas PERT ---
    tabla_pert = []
    for n in orden:
        tp = tiempos_pert[n]
        tabla_pert.append({
            "Actividad": n,
            "tm": tp["tm"], "to": tp["to"], "tp": tp["tp"],
            "te": tp["te"], "var": tp["var"],
        })
    sigma_proy = math.sqrt(var_proy) if var_proy > 0 else 0.0

    # --- Calendario de ejecución ---
    calendario = []
    for n in orden:
        calendario.append({
            "Actividad": n,
            "ES": f"{_fmt_num(es[n])} / {_fecha_laborable(fecha_inicio, es[n])}",
            "EF": f"{_fmt_num(ef[n])} / {_fecha_laborable(fecha_inicio, ef[n])}",
            "LS": f"{_fmt_num(ls[n])} / {_fecha_laborable(fecha_inicio, ls[n])}",
            "LF": f"{_fmt_num(lf[n])} / {_fecha_laborable(fecha_inicio, lf[n])}",
        })

    # --- Probabilidad de cumplimiento ---
    mu = duracion_total
    sigma_tabla = round(sigma_proy, 2) if sigma_proy > 0 else 0.0
    resumen_prob = []
    for clave, etiqueta in (("to", "Optimista to"), ("tm", "Más probable tm"), ("tp", "Pesimista tp")):
        fila = {"Duración (días)": etiqueta}
        total = 0.0
        for n in criticos:
            v = tiempos_pert[n][clave]
            fila[n] = _fmt_num(v)
            total += v
        fila["Proyecto"] = _fmt_num(total)
        resumen_prob.append(fila)
    fila_var = {"Duración (días)": "Varianza σ²"}
    for n in criticos:
        fila_var[n] = f"{tiempos_pert[n]['var']:.2f}"
    fila_var["Proyecto"] = f"{var_proy:.2f}"
    resumen_prob.append(fila_var)

    tabla_plazos = []
    base = int(round(mu))
    for plazo in range(base - 1, base + 5):
        if sigma_proy > 0:
            t_valor = (plazo - mu) / sigma_proy
            t_tabla = math.trunc(t_valor * 100) / 100
            prob = _normal_cdf(t_tabla)
        else:
            t_tabla = 0.0
            prob = 1.0 if plazo >= mu else 0.0
        tabla_plazos.append({
            "Plazo T*": plazo,
            "Fecha calendario": _fecha_laborable(fecha_inicio, plazo),
            "t = (T* - μ) / σ": f"{t_tabla:.2f}",
            "P(t < T*)": f"{prob * 100:.2f} %",
        })
    prob_dos_dias = (_normal_cdf(2 / sigma_tabla) * 100) if sigma_tabla > 0 else 100.0

    def consulta_plazo(plazo_objetivo: float) -> float:
        if sigma_proy > 0:
            t_obj = math.trunc(((plazo_objetivo - mu) / sigma_proy) * 100) / 100
            return _normal_cdf(t_obj) * 100
        return 100.0 if plazo_objetivo >= mu else 0.0

    return {
        "duracion_total": duracion_total,
        "fecha_fin_proyecto": _fecha_laborable(fecha_inicio, duracion_total),
        "tabla": tabla,
        "gantt": gantt,
        "aoa_nodos": nodos_aoa,
        "aoa_early": {str(n): t_early[n] for n in nodos_aoa},
        "aoa_last": {str(n): t_last[n] for n in nodos_aoa},
        "aoa_aristas": aristas_aoa,
        "tabla_holgura": tabla_holgura,
        "tabla_pert": tabla_pert,
        "calendario": calendario,
        "resumen_prob": resumen_prob,
        "tabla_plazos": tabla_plazos,
        "prob_dos_dias": round(prob_dos_dias, 2),
        "mu": mu, "varianza": var_proy, "sigma": sigma_proy,
        "sigma_tabla": sigma_tabla,
        "consulta_plazo_default": base + 1,
        "camino_critico": " – ".join(criticos),
        "usar_pert": usar_pert,
        "ciclo": False,
    }


# ===========================================================================
# 3. PLANIFICADOR — MODO AVANZADO (ZADERENKO)
# ===========================================================================

def calcular_zaderenko(
    actividades: list[dict[str, Any]],
    usar_pert: bool = False,
    fecha_inicio: _dt.date | None = None,
) -> dict[str, Any]:
    """Calcula el modo avanzado (sucesos i→j) con duración fija o PERT.

    Cada actividad es un dict con:
      - id, suceso_inicio, suceso_fin
      - duracion (modo fijo) o t_opt/t_prob/t_pes (modo PERT)

    En modo PERT se usa te = (to + 4·tm + tp) / 6 y σ² = ((tp − to)/6)².
    El resto de cálculos (Zaderenko, holguras, camino crítico y
    probabilidad) se realizan con el tiempo esperado te de cada actividad.
    """
    inicio = fecha_inicio or _dt.date.today()
    grafo = nx.DiGraph()
    for a in actividades:
        u = int(a["suceso_inicio"])
        v = int(a["suceso_fin"])
        act = str(a.get("id", "")).strip()
        if usar_pert:
            t_opt = float(a.get("t_opt", 0) or 0)
            t_prob = float(a.get("t_prob", 0) or 0)
            t_pes = float(a.get("t_pes", 0) or 0)
        else:
            dur = float(a.get("duracion", a.get("t_opt", 0)) or 0)
            t_opt = t_prob = t_pes = dur
        te = (t_opt + 4.0 * t_prob + t_pes) / 6.0
        var = ((t_pes - t_opt) / 6.0) ** 2
        grafo.add_edge(u, v, act=act, te=te, var=var,
                       to=t_opt, tm=t_prob, tp=t_pes)

    try:
        topo = list(nx.topological_sort(grafo))
    except nx.NetworkXUnfeasible:
        return {"error": True, "mensaje": "Error estructural: hay un bucle en el grafo."}

    if not topo:
        return {"error": True, "mensaje": "Añade al menos una actividad."}

    # Tiempos EARLY (t_i) y LAST (t*i) por suceso
    t_early = {n: 0.0 for n in topo}
    for n in topo:
        for p in grafo.predecessors(n):
            t_early[n] = max(t_early[n], t_early[p] + grafo[p][n]["te"])
    duracion_proy = max(t_early.values()) if t_early else 0.0

    t_last = {n: duracion_proy for n in topo}
    for n in reversed(topo):
        sucesores = list(grafo.successors(n))
        if sucesores:
            t_last[n] = min(t_last[s] - grafo[n][s]["te"] for s in sucesores)

    # Aristas + holguras + camino crítico
    aristas_aoa = []
    tabla_holgura = []
    filas_criticas = []
    var_proy = 0.0
    for u, v, datos in grafo.edges(data=True):
        te = float(datos["te"])
        holgura = t_last[v] - t_early[u] - te
        es_critica = abs(holgura) < 1e-5
        if es_critica:
            var_proy += float(datos["var"])
            filas_criticas.append((u, v, datos))
        aristas_aoa.append({
            "u": u, "v": v, "act": datos["act"], "dur": te,
            "ficticia": abs(te) < 1e-9, "critica": es_critica,
        })
        tabla_holgura.append({
            "Actividad": f"{u}-{v}",
            "Nombre": datos["act"],
            "dij": _r(te),
            "ti": _r(t_early[u]), "tj": _r(t_early[v]),
            "t*i": _r(t_last[u]), "t*j": _r(t_last[v]),
            "Hi": _r(t_last[u] - t_early[u]),
            "Hj": _r(t_last[v] - t_early[v]),
            "HTij": _r(holgura),
            "CC": "CC" if es_critica else "",
        })
    tabla_holgura.sort(key=lambda f: (f["ti"], f["Nombre"]))

    # Matriz de Zaderenko (homogénea, todo texto)
    nodos_ordenados = sorted(grafo.nodes())
    matriz = {
        str(n1): {str(n2): "" for n2 in nodos_ordenados}
        for n1 in nodos_ordenados
    }
    for u, v, datos in grafo.edges(data=True):
        matriz[str(u)][str(v)] = _fmt_num(datos["te"])

    # Tiempos esperados y varianzas por actividad
    tabla_pert = []
    for u, v, datos in grafo.edges(data=True):
        tabla_pert.append({
            "Actividad": datos["act"],
            "tm": datos["tm"], "to": datos["to"], "tp": datos["tp"],
            "te": datos["te"], "var": datos["var"],
        })

    camino = " – ".join(datos["act"] for _, _, datos in filas_criticas)
    mu = float(duracion_proy)
    sigma_proy = math.sqrt(var_proy) if var_proy > 0 else 0.0
    sigma_tabla = round(sigma_proy, 2) if sigma_proy > 0 else 0.0

    # Resumen PERT de actividades críticas
    resumen_prob = []
    for clave, etiqueta in (("to", "Optimista to"), ("tm", "Más probable tm"), ("tp", "Pesimista tp")):
        fila = {"Duración (días)": etiqueta}
        total = 0.0
        for _, _, datos in filas_criticas:
            valor = float(datos[clave])
            fila[datos["act"]] = _fmt_num(valor)
            total += valor
        fila["Proyecto"] = _fmt_num(total)
        resumen_prob.append(fila)
    fila_var = {"Duración (días)": "Varianza σ²"}
    for _, _, datos in filas_criticas:
        fila_var[datos["act"]] = f"{float(datos['var']):.2f}"
    fila_var["Proyecto"] = f"{var_proy:.2f}"
    resumen_prob.append(fila_var)

    # Tabla de plazos objetivo y probabilidad de cumplimiento
    tabla_plazos = []
    base = int(round(mu))
    for plazo in range(base - 1, base + 5):
        if sigma_proy > 0:
            t_valor = (plazo - mu) / sigma_proy
            t_tabla = math.trunc(t_valor * 100) / 100
            prob = _normal_cdf(t_tabla)
        else:
            t_tabla = 0.0
            prob = 1.0 if plazo >= mu else 0.0
        tabla_plazos.append({
            "Plazo T*": plazo,
            "Fecha calendario": _fecha_laborable(inicio, plazo),
            "t = (T* - μ) / σ": f"{t_tabla:.2f}",
            "P(t < T*)": f"{prob * 100:.2f} %",
        })
    prob_dos_dias = (_normal_cdf(2 / sigma_tabla) * 100) if sigma_tabla > 0 else 100.0

    return {
        "nodos": nodos_ordenados,
        "matriz": matriz,
        "t_i_estrella": {str(n): t_early[n] for n in nodos_ordenados},
        "t_j": {str(n): t_last[n] for n in nodos_ordenados},
        "duracion_proyecto": mu,
        "aoa_nodos": nodos_ordenados,
        "aoa_early": {str(n): t_early[n] for n in nodos_ordenados},
        "aoa_last": {str(n): t_last[n] for n in nodos_ordenados},
        "aoa_aristas": aristas_aoa,
        "tabla_holgura": tabla_holgura,
        "tabla_pert": tabla_pert,
        "camino_critico": camino,
        "tabla_plazos": tabla_plazos,
        "resumen_prob": resumen_prob,
        "mu": mu,
        "varianza": var_proy,
        "sigma": sigma_proy,
        "sigma_tabla": sigma_tabla,
        "consulta_plazo_default": base + 1,
        "prob_dos_dias": round(prob_dos_dias, 2),
        "usar_pert": usar_pert,
    }


# ===========================================================================
# 4. DISEÑO DE PRODUCTO — AMFE
# ===========================================================================

def calcular_amfe(filas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Calcula NPR = Severidad × Ocurrencia × Detección para cada fila.

    Cada fila es un dict con claves: componente, modo_fallo, severidad, ocurrencia, deteccion.
    Devuelve lista con NPR calculado y sugerencia con la lógica del original:
      - S >= 9                    -> "🔴 Acción Urgente (S alta)"
      - S < 9 y NPR >= 100        -> "🟠 Prioridad Media-Alta"
      - S < 9 y NPR < 50          -> "🟢 Riesgo Aceptable"
      - resto                     -> "🟡 Revisión Normal"
    """
    resultado = []
    for f in filas:
        s = float(f.get("severidad", f.get("S", 0)))
        o = float(f.get("ocurrencia", f.get("O", 0)))
        d = float(f.get("deteccion", f.get("D", 0)))
        npr = s * o * d

        if s >= 9:
            sugerencia = "🔴 Acción Urgente (S alta)"
        elif npr >= 100:
            sugerencia = "🟠 Prioridad Media-Alta"
        elif npr < 50:
            sugerencia = "🟢 Riesgo Aceptable"
        else:
            sugerencia = "🟡 Revisión Normal"

        resultado.append({
            **f,
            "npr": npr,
            "npr_calculado": npr,
            "sugerencia_sistema": sugerencia,
        })
    return resultado


# ===========================================================================
# 5. DISEÑO DE PRODUCTO — QFD (Casa de la Calidad)
# ===========================================================================

def calcular_qfd(requisitos: list[dict[str, Any]],
                 tecnicas: list[dict[str, Any]],
                 matriz_relacion: list[list[float]]) -> dict[str, Any]:
    """Calcula la Casa de la Calidad con la semántica del original Streamlit.

    requisitos: [{id, nombre, importancia}]
    tecnicas: [{id, nombre}]  (columnas CÓMO)
    matriz_relacion: filas = requisitos, cols = técnicas (valores 0, 1, 3 o 9).

    Por cada columna técnica (CÓMO):
      puntuación absoluta = suma(importancia_del_QUÉ × valor_de_relación)
    Después calcula el % de importancia relativa sobre el total y ordena de
    mayor a menor (Top-5 / ranking técnico). Avisa si algún valor de relación
    no pertenece a la escala 9-3-1-0.
    """
    importancias = [float(r.get("importancia", 0) or 0) for r in requisitos]
    nombres = [str(t.get("nombre", f"CÓMO {j + 1}")) for j, t in enumerate(tecnicas)]

    filas: list[dict[str, Any]] = []
    alertas: list[str] = []
    for j, nombre in enumerate(nombres):
        valores = []
        for i in range(len(requisitos)):
            if i < len(matriz_relacion) and j < len(matriz_relacion[i]):
                valores.append(float(matriz_relacion[i][j] or 0))
            else:
                valores.append(0.0)
        if not all(v in (0.0, 1.0, 3.0, 9.0) for v in valores):
            alertas.append(
                f"⚠️ Atención: En la columna 'CÓMO: {nombre}' se detectaron "
                "valores distintos a 0, 1, 3 o 9. La metodología exige usar "
                "esta escala específica."
            )
        absoluta = sum(imp * val for imp, val in zip(importancias, valores))
        filas.append({"tecnica": nombre, "puntuacion_absoluta": round(absoluta, 2)})

    total = sum(f["puntuacion_absoluta"] for f in filas)
    for f in filas:
        pct = (f["puntuacion_absoluta"] / total * 100) if total > 0 else 0.0
        f["porcentaje"] = f"{round(pct, 1)} %"

    filas.sort(key=lambda f: f["puntuacion_absoluta"], reverse=True)
    return {
        "filas": filas,
        "total": round(total, 2),
        "alertas": alertas,
    }


# ===========================================================================
# 6. DISEÑO DE PRODUCTO — PDS (Especificaciones de Diseño de Producto)
# ===========================================================================

def evaluar_pds(texto_entrada: str) -> dict[str, Any]:
    """Análisis heurístico de PDS cuando no hay IA disponible.

    Extrae requisitos funcionales y no funcionales de forma muy simple.
    Se mantiene como fallback si no se configura LAMB/IA.
    """
    lineas = [l.strip() for l in texto_entrada.splitlines() if l.strip()]
    requisitos = []
    for i, linea in enumerate(lineas):
        requisitos.append({
            "id": f"RF{i+1}",
            "descripcion": linea,
            "tipo": "Funcional" if any(p in linea.lower() for p in ["debe", "permite", "posibilita"]) else "No funcional",
        })
    return {
        "texto_entrada": texto_entrada,
        "requisitos": requisitos,
        "total": len(requisitos),
    }


# ===========================================================================
# 7. DISEÑO DE PRODUCTO — Ishikawa (Diagrama Causa-Efecto)
# ===========================================================================

def analizar_ishikawa(problema: str) -> dict[str, Any]:
    """Análisis de causa-efecto heurístico como fallback sin IA.

    Devuelve categorías típicas (Mano, Máquina, Material, Método, Medio, Medida)
    con posibles causas vacías para que el usuario las rellene.
    """
    categorias = ["Mano de obra", "Máquinas", "Materiales", "Métodos", "Medio ambiente", "Medidas"]
    return {
        "problema": problema,
        "categorias": [{"nombre": c, "causas": []} for c in categorias],
    }
