"""Cálculos de Gestión del Valor Ganado (EVM) — portados de views/planificador.py.

Incluye los dos modos del original:
  - modo estándar: PV/EV/AC por período a partir de BAC y porcentajes acumulados
  - modo por actividad: PV/EV por actividad a partir de presupuestos y avances
"""

from __future__ import annotations

import math
from typing import Any


def _r(x: float, n: int = 2) -> float:
    """Redondeo seguro (None -> 0.0)."""
    if x is None:
        return 0.0
    return round(float(x), n)


def _safe_div(a: float, b: float) -> float:
    return a / b if b != 0 else 0.0


# ===========================================================================
# MÉTRICAS EVM compartidas
# ===========================================================================

def calcular_metricas_evm(bac: float, pv: float, ev: float, ac: float) -> dict[str, Any]:
    """Calcula SV, CV, SPI, CPI y las proyecciones EAC/ETC/VAC/TCPI.

    Fórmulas exactas del original:
        SV = EV - PV ; CV = EV - AC
        SPI = EV / PV (0 si PV = 0) ; CPI = EV / AC (0 si AC = 0)
        EAC = AC + (BAC - EV) / CPI (0 si CPI = 0)
        ETC = EAC - AC ; VAC = BAC - EAC
        TCPI = (BAC - EV) / (BAC - AC) (0 si denominador = 0)
    """
    sv = ev - pv
    cv = ev - ac
    spi = _safe_div(ev, pv)
    cpi = _safe_div(ev, ac)
    eac = ac + _safe_div(bac - ev, cpi) if cpi > 0 else 0.0
    etc = eac - ac
    vac = bac - eac
    tcpi = _safe_div(bac - ev, bac - ac)
    return {
        "BAC": _r(bac), "PV": _r(pv), "EV": _r(ev), "AC": _r(ac),
        "SV": _r(sv), "CV": _r(cv),
        "SPI": _r(spi, 3), "CPI": _r(cpi, 3),
        "EAC": _r(eac), "ETC": _r(etc), "VAC": _r(vac), "TCPI": _r(tcpi, 3),
    }


def interpretar_evm(m: dict[str, Any]) -> dict[str, str]:
    """Interpretaciones de estado (umbrales >1 / <1 / ==1 del original)."""
    spi, cpi = m["SPI"], m["CPI"]
    info: dict[str, str] = {}

    if spi > 1:
        info["spi_txt"] = "Adelantado respecto al cronograma."
    elif spi < 1:
        info["spi_txt"] = "Retrasado respecto al cronograma."
    else:
        info["spi_txt"] = "En plan respecto al cronograma."

    if cpi > 1:
        info["cpi_txt"] = "Por debajo del presupuesto (buena eficiencia)."
    elif cpi < 1:
        info["cpi_txt"] = "Por encima del presupuesto (baja eficiencia)."
    else:
        info["cpi_txt"] = "Coste igual al valor ganado."

    sv, cv, vac = m["SV"], m["CV"], m["VAC"]
    info["sv_txt"] = "Adelantado (EV > PV)." if sv > 0 else ("Retrasado (EV < PV)." if sv < 0 else "Exactamente en plan.")
    info["cv_txt"] = "Ahorro respecto al presupuesto." if cv > 0 else ("Sobrecoste respecto al presupuesto." if cv < 0 else "Coste igual al valor ganado.")
    info["vac_txt"] = (
        "Se espera terminar por debajo del presupuesto." if vac > 0
        else ("Se espera terminar por encima del presupuesto." if vac < 0 else "Se espera terminar exactamente en presupuesto.")
    )

    tcpi = m["TCPI"]
    if tcpi > cpi:
        info["tcpi_txt"] = "Necesita mejorar el rendimiento para cumplir BAC."
    elif tcpi < cpi:
        info["tcpi_txt"] = "Con este rendimiento, terminará por debajo de BAC."
    else:
        info["tcpi_txt"] = "Rendimiento actual exactamente suficiente para cumplir BAC."

    # Resumen ejecutivo (del "Resumen Interactivo del Proyecto")
    if cpi > 1 and spi > 1:
        info["resumen"] = "✅ Proyecto adelantado y con ahorro estimado respecto al presupuesto."
    elif cpi > 1 and spi < 1:
        info["resumen"] = "ℹ️ Proyecto con ahorro estimado, pero retrasado respecto al cronograma."
    elif cpi < 1 and spi > 1:
        info["resumen"] = "⚠️ Proyecto adelantado, pero con sobrecoste estimado."
    elif cpi < 1 and spi < 1:
        info["resumen"] = "❌ Proyecto retrasado y con sobrecoste estimado. Requiere acción correctiva."
    else:
        info["resumen"] = "Proyecto en equilibrio respecto a plan, pero con rendimiento cercano a 1."
    return info


# ===========================================================================
# MODO EVM ESTÁNDAR (por período)
# ===========================================================================

def calcular_evm_estandar(bac: float, periodos: list[dict[str, Any]]) -> dict[str, Any]:
    """PV/EV/AC por período.

    Cada período: {"periodo": int, "plan_pct": float, "real_pct": float, "ac": float}
    Los porcentajes son acumulados (0-100). AC se introduce directamente.
    """
    filas = []
    for p in periodos:
        plan = float(p.get("plan_pct", 0) or 0)
        real = float(p.get("real_pct", 0) or 0)
        ac = float(p.get("ac", 0) or 0)
        pv = float(bac) * plan / 100.0
        ev = float(bac) * real / 100.0
        sv = ev - pv
        cv = ev - ac
        spi = _safe_div(ev, pv)
        cpi = _safe_div(ev, ac)
        filas.append({
            "Periodo": int(p.get("periodo", 0)),
            "Plan %": _r(plan), "Real %": _r(real),
            "PV": _r(pv), "EV": _r(ev), "AC": _r(ac),
            "SV": _r(sv), "CV": _r(cv),
            "SPI": _r(spi, 3), "CPI": _r(cpi, 3),
        })

    if filas:
        last = filas[-1]
        m = calcular_metricas_evm(bac, last["PV"], last["EV"], last["AC"])
    else:
        m = calcular_metricas_evm(bac, 0, 0, 0)

    m["filas"] = filas
    m["interpretacion"] = interpretar_evm(m)
    return m


# ===========================================================================
# MODO EVM POR ACTIVIDAD
# ===========================================================================

def calcular_evm_actividad(
    bac: float, ac: float,
    actividades: list[dict[str, Any]],
    plan_por_actividad: dict[str, float] | None = None,
) -> dict[str, Any]:
    """PV/EV por actividad.

    Cada actividad: {"actividad": str, "presupuesto_pct": float, "real_pct": float}
    plan_por_actividad: {actividad: % completado según plan al punto de control}
    """
    plan_por_actividad = plan_por_actividad or {}
    filas = []
    pv_total = 0.0
    ev_total = 0.0
    for a in actividades:
        nombre = str(a.get("actividad", ""))
        pct = float(a.get("presupuesto_pct", 0) or 0)
        real = float(a.get("real_pct", 0) or 0)
        coste_plan = float(bac) * pct / 100.0
        plan_pct = float(plan_por_actividad.get(nombre, 0) or 0)
        pv = coste_plan * plan_pct / 100.0
        ev = coste_plan * real / 100.0
        pv_total += pv
        ev_total += ev
        filas.append({
            "Actividad": nombre,
            "Coste Planificado": _r(coste_plan),
            "Plan al control %": _r(plan_pct),
            "PV": _r(pv), "EV": _r(ev),
            "Real %": _r(real),
        })

    m = calcular_metricas_evm(bac, pv_total, ev_total, float(ac))
    m["filas"] = filas
    m["PV"] = _r(pv_total)
    m["EV"] = _r(ev_total)
    m["AC"] = _r(ac)
    # Recalcular proyecciones con los totales no redondeados
    m.update(calcular_metricas_evm(bac, pv_total, ev_total, float(ac)))
    m["filas"] = filas
    m["diff_ac_pv"] = _r(float(ac) - pv_total)

    # Conclusiones (umbrales <1 / >=1 del original)
    spi, cpi = m["SPI"], m["CPI"]
    if spi < 1 and cpi < 1:
        estado = "retrasado y con sobrecoste"
    elif spi < 1 and cpi >= 1:
        estado = "retrasado pero con ahorro estimado"
    elif spi >= 1 and cpi < 1:
        estado = "adelantado pero con sobrecoste estimado"
    else:
        estado = "adelantado y con ahorro estimado"

    if cpi >= 1 and spi >= 1:
        realismo = "Con estos resultados, terminar dentro del presupuesto original es realista si se mantiene la eficiencia actual."
    else:
        realismo = "Terminal dentro del presupuesto original es poco realista sin cambios sustanciales: investigar causas, medidas correctoras, revisar coste pendiente o plantear una revisión del presupuesto o del alcance."

    eac = m["EAC"]
    m["conclusion"] = (
        f"Proyecto {estado} (SPI = {spi:.4f}, CPI = {cpi:.4f}). "
        f"Si nada cambia, el coste final estimado es {eac:,.2f} €, "
        f"{abs(eac - bac):,.2f} € {'por encima' if eac > bac else 'por debajo'} del BAC. "
        + realismo
    )

    factor_tcpi = _safe_div(m["TCPI"], cpi)
    m["factor_tcpi"] = _r(factor_tcpi, 2)
    m["interpretacion"] = interpretar_evm(m)
    return m
