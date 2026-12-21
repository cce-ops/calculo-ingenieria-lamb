"""Pruebas del Validador Financiero y de Costes (números de referencia).

Los valores esperados son los que fija `verificar.sh` a partir de los
documentos de la asignatura.
"""

from app.tools import finanzas as calc


def test_phd_tarifa_referencia():
    r = calc.calcular_phd_tarifa(
        S=30000, ss_pct=31.57, ocd=1200, h=1700,
        alfa=1.25, delta=1.4, m=9, tis=24, iva=21,
    )
    assert r["phd"] == 23.92, r
    assert r["pht"] == 71.76, r
    assert r["tarifa_sin_iva"] == 79.77, r
    assert r["tarifa_con_iva"] == 96.52, r


def test_punto_equilibrio_referencia():
    r = calc.calcular_punto_equilibrio(cf=120000, p=5000, cv=2000, bo=60000)
    assert r["pe"] == 40.0, r


def test_prestamo_referencia():
    r = calc.calcular_prestamo(c0=100000, tin=6.5, m=12, anos=5)
    assert round(r["cuota"], 2) == 1956.61, r
    # El cuadro de amortización debe cerrar: la deuda final es 0.
    filas = r["amortizacion"]
    assert len(filas) == 61, len(filas)  # fila 0 + 60 mensualidades
    assert filas[-1]["Deuda pendiente Rr (€)"] == 0.0, filas[-1]
    assert r["total"]["Periodo r"] == "TOTAL"
    assert round(r["total"]["Cuota a (€)"], 2) == round(60 * 1956.61, 2)
    assert "tae" in r


def test_financiacion_referencia():
    r = calc.calcular_financiacion(
        c0=18000, tin=7, n_anios=6, tmar=10, flujo_anual=5000, anios_op=6,
    )
    assert r["van_sin"] == 3776.3, r
    assert "van_con" in r and "recomendacion" in r


def test_restaurante_referencia():
    r = calc.calcular_restaurante({
        "S": 30000, "ss_pct": 31.57, "ocd": 1000, "h": 1760, "h_prod": 1200,
        "trabajadores": 15, "indirectos": 850000, "precio_adulto": 200,
        "precio_infantil": 100, "coste_adulto": 20, "coste_infantil": 15,
        "pct_adulto": 60, "pct_infantil": 40, "dias": 200, "inversion": 500000,
    })
    assert r["phd"] == 22.99, r
