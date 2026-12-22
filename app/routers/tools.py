"""Páginas y endpoints de cálculo de Cálculo e Ingeniería (LAMB).

Bloque 1 de la consolidación: reúne sobre la misma app y la misma sesión LTI
las herramientas de proyecto/diseño y el validador financiero y de costes.

Proyectos y diseño:
  - /tools/viabilidad    → VAN, TIR, Payback
  - /tools/planificador  → PERT/CPM, Zaderenko y EVM
  - /tools/diseno        → PDS, AMFE, Ishikawa, QFD

Validador financiero y de costes:
  - /tools/phd-tarifa        → PHD, PHT y Tarifa Final (con/sin IVA)
  - /tools/prestamo          → Préstamo francés, cuadro de amortización y TAE
  - /tools/punto-equilibrio  → Punto de equilibrio clásico y con beneficio
  - /tools/financiacion      → Financiación y VAN con préstamo
  - /tools/restaurante       → Costes de ingeniería / Restaurante

Rutas demo (solo para pruebas locales, sin LMS):
  - GET  /demo/viabilidad, /demo/planificador, /demo/diseno
  - GET  /demo/phd-tarifa, /demo/prestamo, /demo/punto-equilibrio,
         /demo/financiacion, /demo/restaurante
  - POST /demo/<herramienta>/calcular (+ /demo/evm/estandar y /demo/evm/actividad)
"""

import datetime as _dt

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from .. import sessions
from .. import db
from ..tools import calculations, evm as evm_calc
from ..tools import finanzas as fin_calc

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


def _ctx(request: Request) -> dict:
    session = sessions.resolve_session(request)
    return {
        "session_token": session["token"],
        "is_instructor": session["is_instructor"],
        "consumer_guid": session["consumer_guid"],
        "resource_link_id": session["resource_link_id"],
    }


def _ctx_demo() -> dict:
    return {
        "session_token": "demo",
        "is_instructor": True,
        "consumer_guid": "",
        "resource_link_id": "",
        "tab_visibility": {"pds": True, "amfe": True, "ishikawa": True, "qfd": True},
    }


def _visible_tools(ctx: dict) -> list[dict]:
    """Devuelve la lista de herramientas filtrada por visibilidad para el alumnado."""
    tools = db.bloque1_tool_list()
    visible = []
    for t in tools:
        vis = db.is_tool_visible_for_students(
            t["tool_id"], "", ctx["consumer_guid"], ctx["resource_link_id"]
        )
        if ctx["is_instructor"] or vis:
            t["visible_for_students"] = vis
            visible.append(t)
    return visible


def _check_tool_visible(request: Request, tool_id: str, tab_id: str = ""):
    """Si el usuario es alumno y la herramienta/pestaña no es visible, lanza 403."""
    ctx = _ctx(request)
    if ctx["is_instructor"]:
        return
    if not db.is_tool_visible_for_students(
        tool_id, tab_id, ctx["consumer_guid"], ctx["resource_link_id"]
    ):
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Esta herramienta está oculta para el alumnado.")


# ===========================================================================
# SELECTOR
# ===========================================================================

@router.get("/tools", response_class=HTMLResponse)
def tools_selector(request: Request):
    ctx = _ctx(request)
    ctx["tools"] = _visible_tools(ctx)
    return templates.TemplateResponse(request, "tools_selector.html", ctx)


@router.get("/demo", response_class=HTMLResponse)
def demo_selector(request: Request):
    ctx = _ctx_demo()
    ctx["tools"] = _visible_tools(ctx)
    return templates.TemplateResponse(request, "tools_selector.html", ctx)


# ===========================================================================
# VIABILIDAD
# ===========================================================================

@router.get("/demo/viabilidad", response_class=HTMLResponse)
def demo_viabilidad_page(request: Request):
    return templates.TemplateResponse(request, "viabilidad.html", _ctx_demo())


@router.post("/demo/viabilidad/calcular")
async def demo_viabilidad_calcular(request: Request):
    body = await request.json()
    inversion = float(body.get("inversion_inicial", 0))
    tasa = float(body.get("tasa_descuento", 0)) / 100.0
    flujos = body.get("flujos", [])
    return JSONResponse(calculations.calcular_viabilidad(inversion, tasa, flujos))


@router.get("/tools/viabilidad", response_class=HTMLResponse)
def viabilidad_page(request: Request):
    _check_tool_visible(request, "viabilidad")
    return templates.TemplateResponse(request, "viabilidad.html", _ctx(request))


@router.post("/tools/viabilidad/calcular")
async def viabilidad_calcular(request: Request):
    sessions.resolve_session(request)
    body = await request.json()
    inversion = float(body.get("inversion_inicial", 0))
    tasa = float(body.get("tasa_descuento", 0)) / 100.0
    flujos = body.get("flujos", [])
    return JSONResponse(calculations.calcular_viabilidad(inversion, tasa, flujos))


# ===========================================================================
# PLANIFICADOR (PERT/CPM, Zaderenko y EVM)
# ===========================================================================

def _planificador_resultado(body: dict):
    modo = body.get("modo", "basico")
    fecha_inicio = _dt.date.today()
    fecha_inicio_str = body.get("fecha_inicio")
    if fecha_inicio_str:
        try:
            fecha_inicio = _dt.date.fromisoformat(fecha_inicio_str)
        except ValueError:
            pass

    if modo == "avanzado":
        actividades = body.get("actividades", [])
        usar_pert = bool(body.get("usar_pert", False))
        return calculations.calcular_zaderenko(
            actividades, usar_pert=usar_pert, fecha_inicio=fecha_inicio
        )

    # Modo básico (con soporte PERT)
    tareas = body.get("tareas", [])
    usar_pert = bool(body.get("usar_pert", False))
    return calculations.calcular_planificador_basico(tareas, fecha_inicio, usar_pert=usar_pert)


@router.get("/demo/planificador", response_class=HTMLResponse)
def demo_planificador_page(request: Request):
    return templates.TemplateResponse(request, "planificador.html", _ctx_demo())


@router.post("/demo/planificador/calcular")
async def demo_planificador_calcular(request: Request):
    body = await request.json()
    return JSONResponse(_planificador_resultado(body))


@router.post("/demo/evm/estandar")
async def demo_evm_estandar(request: Request):
    body = await request.json()
    bac = float(body.get("bac", 0))
    periodos = body.get("periodos", [])
    return JSONResponse(evm_calc.calcular_evm_estandar(bac, periodos))


@router.post("/demo/evm/actividad")
async def demo_evm_actividad(request: Request):
    body = await request.json()
    bac = float(body.get("bac", 0))
    ac = float(body.get("ac", 0))
    actividades = body.get("actividades", [])
    plan = body.get("plan_por_actividad", {})
    return JSONResponse(evm_calc.calcular_evm_actividad(bac, ac, actividades, plan))


@router.get("/tools/planificador", response_class=HTMLResponse)
def planificador_page(request: Request):
    _check_tool_visible(request, "planificador")
    return templates.TemplateResponse(request, "planificador.html", _ctx(request))


@router.post("/tools/planificador/calcular")
async def planificador_calcular(request: Request):
    sessions.resolve_session(request)
    body = await request.json()
    return JSONResponse(_planificador_resultado(body))


@router.post("/tools/evm/estandar")
async def evm_estandar(request: Request):
    sessions.resolve_session(request)
    body = await request.json()
    bac = float(body.get("bac", 0))
    periodos = body.get("periodos", [])
    return JSONResponse(evm_calc.calcular_evm_estandar(bac, periodos))


@router.post("/tools/evm/actividad")
async def evm_actividad(request: Request):
    sessions.resolve_session(request)
    body = await request.json()
    bac = float(body.get("bac", 0))
    ac = float(body.get("ac", 0))
    actividades = body.get("actividades", [])
    plan = body.get("plan_por_actividad", {})
    return JSONResponse(evm_calc.calcular_evm_actividad(bac, ac, actividades, plan))


# ===========================================================================
# DISEÑO DE PRODUCTO (PDS, AMFE, Ishikawa, QFD)
# ===========================================================================

def _diseno_resultado(body: dict):
    sub = body.get("sub", "amfe")

    if sub == "amfe":
        filas = body.get("filas", [])
        return {"filas": calculations.calcular_amfe(filas)}

    if sub == "qfd":
        requisitos = body.get("requisitos", [])
        tecnicas = body.get("tecnicas", [])
        matriz = body.get("matriz", [])
        return calculations.calcular_qfd(requisitos, tecnicas, matriz)

    if sub == "pds":
        texto = body.get("texto", "")
        return calculations.evaluar_pds(texto)

    if sub == "ishikawa":
        problema = body.get("problema", "")
        categoria = body.get("categoria", "")
        return calculations.analizar_ishikawa(problema, categoria)

    return None


@router.get("/demo/diseno", response_class=HTMLResponse)
def demo_diseno_page(request: Request):
    return templates.TemplateResponse(request, "diseno.html", _ctx_demo())


@router.post("/demo/diseno/calcular")
async def demo_diseno_calcular(request: Request):
    body = await request.json()
    resultado = _diseno_resultado(body)
    if resultado is None:
        return JSONResponse({"error": "sub-herramienta desconocida"}, status_code=400)
    return JSONResponse(resultado)


@router.get("/tools/diseno", response_class=HTMLResponse)
def diseno_page(request: Request):
    _check_tool_visible(request, "diseno")
    ctx = _ctx(request)
    tab_visibility = {}
    for tab in ("pds", "amfe", "ishikawa", "qfd"):
        tab_visibility[tab] = db.is_tool_visible_for_students(
            "diseno", tab, ctx["consumer_guid"], ctx["resource_link_id"]
        )
    ctx["tab_visibility"] = tab_visibility
    return templates.TemplateResponse(request, "diseno.html", ctx)


@router.post("/tools/diseno/calcular")
async def diseno_calcular(request: Request):
    sessions.resolve_session(request)
    body = await request.json()
    resultado = _diseno_resultado(body)
    if resultado is None:
        return JSONResponse({"error": "sub-herramienta desconocida"}, status_code=400)
    return JSONResponse(resultado)


# ===========================================================================
# VALIDADOR FINANCIERO Y DE COSTES (5 herramientas)
# ===========================================================================

def _ctx_fin(request: Request, pagina: str, demo: bool = False) -> dict:
    if demo:
        ctx = _ctx_demo()
    else:
        ctx = _ctx(request)
    ctx["pagina"] = pagina
    return ctx


@router.get("/demo/phd-tarifa", response_class=HTMLResponse)
def demo_phd(request: Request):
    return templates.TemplateResponse(request, "phd_tarifa.html", _ctx_fin(request, "phd-tarifa", True))


@router.get("/demo/prestamo", response_class=HTMLResponse)
def demo_prestamo(request: Request):
    return templates.TemplateResponse(request, "prestamo.html", _ctx_fin(request, "prestamo", True))


@router.get("/demo/punto-equilibrio", response_class=HTMLResponse)
def demo_pe(request: Request):
    return templates.TemplateResponse(request, "punto_equilibrio.html", _ctx_fin(request, "punto-equilibrio", True))


@router.get("/demo/financiacion", response_class=HTMLResponse)
def demo_fin(request: Request):
    return templates.TemplateResponse(request, "financiacion.html", _ctx_fin(request, "financiacion", True))


@router.get("/demo/restaurante", response_class=HTMLResponse)
def demo_rest(request: Request):
    return templates.TemplateResponse(request, "restaurante.html", _ctx_fin(request, "restaurante", True))


@router.get("/tools/phd-tarifa", response_class=HTMLResponse)
def pagina_phd(request: Request):
    _check_tool_visible(request, "phd-tarifa")
    return templates.TemplateResponse(request, "phd_tarifa.html", _ctx_fin(request, "phd-tarifa"))


@router.get("/tools/prestamo", response_class=HTMLResponse)
def pagina_prestamo(request: Request):
    _check_tool_visible(request, "prestamo")
    return templates.TemplateResponse(request, "prestamo.html", _ctx_fin(request, "prestamo"))


@router.get("/tools/punto-equilibrio", response_class=HTMLResponse)
def pagina_pe(request: Request):
    _check_tool_visible(request, "punto-equilibrio")
    return templates.TemplateResponse(request, "punto_equilibrio.html", _ctx_fin(request, "punto-equilibrio"))


@router.get("/tools/financiacion", response_class=HTMLResponse)
def pagina_fin(request: Request):
    _check_tool_visible(request, "financiacion")
    return templates.TemplateResponse(request, "financiacion.html", _ctx_fin(request, "financiacion"))


@router.get("/tools/restaurante", response_class=HTMLResponse)
def pagina_rest(request: Request):
    _check_tool_visible(request, "restaurante")
    return templates.TemplateResponse(request, "restaurante.html", _ctx_fin(request, "restaurante"))


def _fin_phd(body: dict):
    return fin_calc.calcular_phd_tarifa(
        float(body.get("S", 0)), float(body.get("ss_pct", 0)), float(body.get("ocd", 0)),
        float(body.get("h", 1)) or 1, float(body.get("alfa", 1)), float(body.get("delta", 0)),
        float(body.get("m", 0)), float(body.get("tis", 0)), float(body.get("iva", 0)),
    )


def _fin_prestamo(body: dict):
    return fin_calc.calcular_prestamo(
        float(body.get("c0", 0)), float(body.get("tin", 0)),
        int(body.get("m", 12)), float(body.get("anos", 0)),
    )


def _fin_pe(body: dict):
    return fin_calc.calcular_punto_equilibrio(
        float(body.get("cf", 0)), float(body.get("p", 0)),
        float(body.get("cv", 0)), float(body.get("bo", 0)),
    )


def _fin_financiacion(body: dict):
    return fin_calc.calcular_financiacion(
        float(body.get("c0", 0)), float(body.get("tin", 0)), int(body.get("n_anios", 1)),
        float(body.get("tmar", 0)), float(body.get("flujo_anual", 0)), int(body.get("anios_op", 1)),
    )


# --------------------------- Cálculo demo -----------------------------------

@router.post("/demo/phd-tarifa/calcular")
async def demo_phd_calcular(request: Request):
    return JSONResponse(_fin_phd(await request.json()))


@router.post("/demo/prestamo/calcular")
async def demo_prestamo_calcular(request: Request):
    return JSONResponse(_fin_prestamo(await request.json()))


@router.post("/demo/punto-equilibrio/calcular")
async def demo_pe_calcular(request: Request):
    return JSONResponse(_fin_pe(await request.json()))


@router.post("/demo/financiacion/calcular")
async def demo_fin_calcular(request: Request):
    return JSONResponse(_fin_financiacion(await request.json()))


@router.post("/demo/restaurante/calcular")
async def demo_rest_calcular(request: Request):
    return JSONResponse(fin_calc.calcular_restaurante(await request.json()))


# --------------------------- Cálculo LTI ------------------------------------

@router.post("/tools/phd-tarifa/calcular")
async def phd_calcular(request: Request):
    sessions.resolve_session(request)
    return JSONResponse(_fin_phd(await request.json()))


@router.post("/tools/prestamo/calcular")
async def prestamo_calcular(request: Request):
    sessions.resolve_session(request)
    return JSONResponse(_fin_prestamo(await request.json()))


@router.post("/tools/punto-equilibrio/calcular")
async def pe_calcular(request: Request):
    sessions.resolve_session(request)
    return JSONResponse(_fin_pe(await request.json()))


@router.post("/tools/financiacion/calcular")
async def fin_calcular(request: Request):
    sessions.resolve_session(request)
    return JSONResponse(_fin_financiacion(await request.json()))


@router.post("/tools/restaurante/calcular")
async def rest_calcular(request: Request):
    sessions.resolve_session(request)
    return JSONResponse(fin_calc.calcular_restaurante(await request.json()))
