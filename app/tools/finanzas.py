"""Cálculos del Validador Financiero y de Costes de Ingeniería.

Portado íntegro de cce-ops/validador-ingenieria (views/*.py) a funciones puras
sin Streamlit. Incluye TODAS las funciones de la web original:

1. PHD, PHT y Tarifa Final (con/sin IVA)      -> views/phd_tarifa.py
2. Préstamo francés, cuadro y TAE             -> views/prestamo_frances.py
3. Punto de equilibrio clásico y con beneficio-> views/punto_equilibrio.py
4. Financiación y VAN con préstamo            -> views/financiacion.py
5. Costes de ingeniería / restaurante (PHD, δ, α, PE, beneficio, IS, PR)
                                             -> views/restaurante.py

Tolerancia de autocertificación: ±0,01 € (importes) y ±0,01 pp (porcentajes).
"""

from __future__ import annotations

from typing import Any

TOL = 0.01


def _r(x: float, n: int = 2) -> float:
    return round(float(x), n)


def _safe_div(a: float, b: float) -> float | None:
    return a / b if b != 0 else None


# ===========================================================================
# 1. PHD / PHT / TARIFA FINAL  (views/phd_tarifa.py)
# ===========================================================================

def calcular_phd_tarifa(S: float, ss_pct: float, ocd: float, h: float,
                        alfa: float, delta: float, m: float, tis: float,
                        iva: float) -> dict[str, Any]:
    """PHD = (S + SS + OCD)/H ; PHT = (1+δ)·α·PHD ;
    TF sin IVA = PHT·[1 + m(1+tIS)] ; TF con IVA = TF·(1+IVA).

    Redondeos a céntimos en cada paso, como el ejemplo resuelto del documento.
    """
    ss = _r(S * ss_pct / 100)
    phd = _r((S + ss + ocd) / h)
    pht = _r((1 + delta) * alfa * phd)
    beneficio = _r(m / 100 * pht)
    is_ = _r(beneficio * tis / 100)
    tarifa_sin_iva = _r(pht + beneficio + is_)
    tarifa_con_iva = _r(tarifa_sin_iva * (1 + iva / 100))
    return {
        "ss": ss,
        "coste_directo_total": _r(S + ss + ocd),
        "phd": phd, "pht": pht,
        "beneficio": beneficio, "is": is_,
        "tarifa_sin_iva": tarifa_sin_iva,
        "tarifa_con_iva": tarifa_con_iva,
        "desglose": {
            "S": S, "ss": ss, "ocd": ocd, "h": h, "alfa": alfa,
            "delta": delta, "m": m, "tis": tis, "iva": iva,
        },
    }


def certificar_phd_tarifa(res: dict[str, Any], usuario: dict[str, float]) -> dict[str, Any]:
    """Comprueba los valores del alumno (PHD, PHT, TF, TF IVA) con tolerancia 0,01 €."""
    claves = [
        ("phd", "PHD"), ("pht", "PHT"),
        ("tarifa_sin_iva", "Tarifa sin IVA"), ("tarifa_con_iva", "Tarifa con IVA"),
    ]
    errores = []
    any_input = False
    for k, etiqueta in claves:
        v = float(usuario.get(k, 0) or 0)
        if v != 0:
            any_input = True
            esperado = res[k]
            if abs(v - esperado) > TOL:
                errores.append(f"{etiqueta}: esperada {esperado:,.2f} €/h, tú pusiste {v:,.2f} €/h")
    return _resultado_certificacion(any_input, errores)


# ===========================================================================
# 2. PRÉSTAMO FRANCÉS Y TAE  (views/prestamo_frances.py)
# ===========================================================================

def tipo_efectivo(tin: float, m: int) -> float:
    return tin / m


def tae(tin: float, m: int) -> float:
    return (1 + tin / m) ** m - 1


def cuota(c0: float, im: float, n: float) -> float:
    return c0 * im / (1 - (1 + im) ** -n)


def tabla_amortizacion(c0: float, im: float, n: int, a: float) -> list[dict[str, Any]]:
    """Cuadro completo: fila 0 + una fila por periodo + se corrige residuo al final."""
    filas = []
    R = c0
    acum_cap = 0.0
    acum_int = 0.0
    for r in range(0, int(n) + 1):
        if r == 0:
            filas.append({
                "Periodo r": r, "Cuota a (€)": None, "Intereses Yr (€)": None,
                "Capital Ar (€)": None, "Deuda pendiente Rr (€)": _r(R),
                "Capital amortizado acumulado (€)": 0.0, "Intereses acumulados (€)": 0.0,
            })
            continue
        Y = R * im
        A = a - Y
        R = R - A
        acum_int += Y
        acum_cap += A
        if r == int(n):
            R = 0.0
        filas.append({
            "Periodo r": r, "Cuota a (€)": _r(a), "Intereses Yr (€)": _r(Y),
            "Capital Ar (€)": _r(A), "Deuda pendiente Rr (€)": _r(max(R, 0.0)),
            "Capital amortizado acumulado (€)": _r(acum_cap),
            "Intereses acumulados (€)": _r(acum_int),
        })
    return filas


def fila_total_amortizacion(filas: list[dict[str, Any]]) -> dict[str, Any]:
    """Fila TOTAL (suma de cuotas, intereses y capital; deuda 0)."""
    return {
        "Periodo r": "TOTAL",
        "Cuota a (€)": _r(sum(f["Cuota a (€)"] for f in filas if f["Cuota a (€)"] is not None)),
        "Intereses Yr (€)": _r(sum(f["Intereses Yr (€)"] for f in filas if f["Intereses Yr (€)"] is not None)),
        "Capital Ar (€)": _r(sum(f["Capital Ar (€)"] for f in filas if f["Capital Ar (€)"] is not None)),
        "Deuda pendiente Rr (€)": 0.0,
        "Capital amortizado acumulado (€)": _r(sum(f["Capital amortizado acumulado (€)"] for f in filas)),
        "Intereses acumulados (€)": _r(sum(f["Intereses acumulados (€)"] for f in filas)),
    }


def calcular_prestamo(c0: float, tin: float, m: int, anos: float) -> dict[str, Any]:
    n = anos * m
    im = tipo_efectivo(tin / 100, m)
    tae_val = tae(tin / 100, m)
    a_val = cuota(c0, im, n)
    total_pagado = a_val * n
    filas = tabla_amortizacion(c0, im, int(round(n)), a_val)
    return {
        "im": im, "tae": tae_val, "cuota": a_val, "n": int(n),
        "total_pagado": _r(total_pagado),
        "intereses_totales": _r(total_pagado - c0),
        "amortizacion": filas,
        "total": fila_total_amortizacion(filas),
        "capitalizacion": m,
        "desglose": {"c0": c0, "tin": tin, "m": m, "anos": anos},
    }


def certificar_prestamo(res: dict[str, Any], usuario: dict[str, float]) -> dict[str, Any]:
    errores = []
    any_input = False
    a_u = float(usuario.get("cuota", 0) or 0)
    tae_u = float(usuario.get("tae", 0) or 0)
    if a_u != 0:
        any_input = True
        if abs(a_u - res["cuota"]) > TOL:
            errores.append(f"Cuota: esperada {res['cuota']:,.2f} €, tú pusiste {a_u:,.2f} €")
    if tae_u != 0:
        any_input = True
        esperada = res["tae"] * 100
        if abs(tae_u - esperada) > TOL:
            errores.append(f"TAE: esperada {esperada:.2f} %, tú pusiste {tae_u:.2f} %")
    return _resultado_certificacion(any_input, errores)


# ===========================================================================
# 3. PUNTO DE EQUILIBRIO  (views/punto_equilibrio.py)
# ===========================================================================

def calcular_punto_equilibrio(cf: float, p: float, cv: float, bo: float) -> dict[str, Any]:
    mu = p - cv
    pe = _safe_div(cf, mu)
    pe_objetivo = _safe_div(cf + bo, mu)
    return {
        "mu": mu, "pe": pe, "pe_objetivo": pe_objetivo,
        "ingresos_pe": _r(pe * p) if pe is not None else None,
        "costes_variables_pe": _r(pe * cv) if pe is not None else None,
        "ingresos_pe_objetivo": _r(pe_objetivo * p) if pe_objetivo is not None else None,
        "no_alcanzable": mu <= 0,
        "desglose": {"cf": cf, "p": p, "cv": cv, "bo": bo},
    }


def certificar_punto_equilibrio(res: dict[str, Any], usuario: dict[str, float]) -> dict[str, Any]:
    pe_u = float(usuario.get("pe", 0) or 0)
    if pe_u == 0:
        return _resultado_certificacion(False, [])
    pe = res["pe"]
    if pe is None:
        return _resultado_certificacion(True, ["No se puede alcanzar el punto de equilibrio (margen nulo o negativo)."])
    if abs(pe_u - pe) <= TOL:
        return {"ok": True, "errores": [], "mensaje": f"Ejercicio correcto. El punto de equilibrio es {pe:,.2f} unidades/año, coincidiendo con tu valor."}
    return {"ok": False, "errores": [f"Diferencia: el punto de equilibrio correcto es {pe:,.2f} unidades/año, y tú pusiste {pe_u:,.2f}."], "mensaje": None}


# ===========================================================================
# 4. FINANCIACIÓN Y VAN CON PRÉSTAMO  (views/financiacion.py)
# ===========================================================================

def calcular_financiacion(c0: float, tin: float, n_anios: int, tmar: float,
                          flujo_anual: float, anios_op: int) -> dict[str, Any]:
    im = tin / 100
    a = c0 * im / (1 - (1 + im) ** -n_anios) if im > 0 else c0 / n_anios
    amort = tabla_amortizacion(c0, im, n_anios, a)

    flujo_neto_con = flujo_anual - a
    tasa = tmar / 100
    flujos_sin = [-c0] + [flujo_anual] * anios_op
    van_sin = sum(f / ((1 + tasa) ** t) for t, f in enumerate(flujos_sin))
    flujos_con = [0] + [flujo_neto_con] * anios_op
    van_con = sum(f / ((1 + tasa) ** t) for t, f in enumerate(flujos_con))
    diferencia = van_con - van_sin

    tir_proyecto = 0.1688  # aproximado del ejercicio anterior (constante del original)
    if tir_proyecto > im:
        conclusion = (
            f"La TIR del proyecto (~{tir_proyecto*100:.2f}%) es mayor que el coste del préstamo ({im*100:.0f}%). "
            "Teóricamente es rentable usar apalancamiento. Sin embargo, el VAN con préstamo "
            f"es menor que al contado. En este caso concreto, **es mejor pagarlo al contado**."
        )
    else:
        conclusion = (
            f"La TIR (~{tir_proyecto*100:.2f}%) es menor que el coste del préstamo ({im*100:.0f}%). Conviene pagarlo al contado."
        )

    return {
        "cuota": _r(a),
        "amortizacion": amort,
        "total": fila_total_amortizacion(amort),
        "flujo_neto_con": _r(flujo_neto_con),
        "van_sin": _r(van_sin), "van_con": _r(van_con),
        "diferencia": _r(diferencia),
        "tir_proyecto": tir_proyecto, "coste_prestamo": im, "tmar": tasa,
        "mejor": ("préstamo" if diferencia > 0 else "contado" if diferencia < 0 else "indiferente"),
        "conclusion": conclusion,
        "recomendacion": (
            f"Para este proyecto (TIR ≈ {tir_proyecto*100:.0f}%, financiación al {tin:.0f}%): "
            "la recomendación práctica es **evaluar siempre el VAN con y sin financiación**, no solo la TIR."
        ),
        "desglose": {"c0": c0, "tin": tin, "n": n_anios, "tmar": tmar,
                     "flujo_anual": flujo_anual, "anios_op": anios_op},
    }


# ===========================================================================
# 5. COSTES DE INGENIERÍA — RESTAURANTE  (views/restaurante.py)
# ===========================================================================

def calcular_restaurante(d: dict[str, float]) -> dict[str, Any]:
    S, ss_pct, ocd, h, h_prod = d["S"], d["ss_pct"], d["ocd"], d["h"], d["h_prod"]
    trabajadores, indirectos = d["trabajadores"], d["indirectos"]
    pa, pi, ca, ci = d["precio_adulto"], d["precio_infantil"], d["coste_adulto"], d["coste_infantil"]
    pct_a, pct_i, dias, inversion = d["pct_adulto"], d["pct_infantil"], d["dias"], d["inversion"]

    ss_eur = S * ss_pct / 100
    coste_directo = S + ss_eur + ocd
    phd = coste_directo / h
    coste_directo_total = coste_directo * trabajadores
    delta = _safe_div(indirectos, coste_directo_total) or 0.0
    alfa = h / h_prod if h_prod > 0 else 1.0
    pht = (1 + delta) * alfa * phd

    margen_adulto = pa - ca
    margen_infantil = pi - ci
    margen_medio = margen_adulto * pct_a / 100 + margen_infantil * pct_i / 100
    cf_diario = (coste_directo_total + indirectos) / dias
    pe_diario = _safe_div(cf_diario, margen_medio) or 0.0
    menus_adulto_pe = pe_diario * pct_a / 100
    menus_infantil_pe = pe_diario * pct_i / 100

    plazas_totales = 80 * 4  # 80 mesas × 4 plazas (constante del ejercicio)
    menus_adulto_max = plazas_totales * pct_a / 100
    menus_infantil_max = plazas_totales * pct_i / 100
    ingresos_max = menus_adulto_max * pa + menus_infantil_max * pi
    costes_var_max = menus_adulto_max * ca + menus_infantil_max * ci
    beneficio_max_diario = ingresos_max - costes_var_max - cf_diario
    beneficio_max_anual = beneficio_max_diario * dias

    tipo_is = 0.25
    impuesto_anual = beneficio_max_anual * tipo_is
    beneficio_neto = beneficio_max_anual - impuesto_anual
    pe_anual = pe_diario * dias
    pr_anual = _safe_div(inversion, beneficio_max_anual)

    return {
        "ss_eur": _r(ss_eur), "coste_directo": _r(coste_directo),
        "phd": _r(phd), "coste_directo_total": _r(coste_directo_total),
        "delta": _r(delta, 4), "alfa": _r(alfa, 4), "pht": _r(pht),
        "margen_adulto": _r(margen_adulto), "margen_infantil": _r(margen_infantil),
        "margen_medio": _r(margen_medio), "cf_diario": _r(cf_diario),
        "pe_diario": _r(pe_diario),
        "menus_adulto_pe": _r(menus_adulto_pe, 0), "menus_infantil_pe": _r(menus_infantil_pe, 0),
        "plazas_totales": plazas_totales,
        "menus_adulto_max": _r(menus_adulto_max, 0), "menus_infantil_max": _r(menus_infantil_max, 0),
        "ingresos_max_diario": _r(ingresos_max), "costes_var_max_diario": _r(costes_var_max),
        "beneficio_max_diario": _r(beneficio_max_diario),
        "beneficio_max_anual": _r(beneficio_max_anual),
        "impuesto_anual": _r(impuesto_anual), "beneficio_neto": _r(beneficio_neto),
        "pe_anual": _r(pe_anual, 0),
        "pr_anual": _r(pr_anual, 1) if pr_anual is not None else None,
        "desglose": d,
    }


# ===========================================================================
# Helper común de autocertificación
# ===========================================================================

def _resultado_certificacion(any_input: bool, errores: list[str]) -> dict[str, Any]:
    if any_input and not errores:
        return {
            "ok": True, "errores": [],
            "mensaje": "Ejercicio correcto. Todos los valores que introdujiste coinciden con el cálculo de la app. Tu ejercicio está bien resuelto.",
        }
    if any_input and errores:
        return {"ok": False, "errores": errores, "mensaje": "Hay diferencias en tu ejercicio:"}
    return {"ok": None, "errores": [], "mensaje": "Introduce al menos un valor para certificarlo."}
