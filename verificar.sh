#!/usr/bin/env bash
# Comprueba que los 5 endpoints del validador responden y calculan lo esperado.
# Uso: ./verificar.sh   (con la app arrancada en localhost:8080)

BASE="http://127.0.0.1:8080"
OK=0
FALLOS=0

check() {
  local ruta="$1"
  local clave="$2"
  local payload="$3"
  local esperado="$4"
  local actual
  actual=$(curl -s -X POST "$BASE/demo/$ruta/calcular" \
    -H "Content-Type: application/json" -d "$payload" \
    | python3 -c "import sys,json; print(json.load(sys.stdin).get('$clave',''))" 2>/dev/null)

  if [ "$actual" = "$esperado" ]; then
    printf '  OK   %-18s %s=%s\n' "$ruta" "$clave" "$actual"
    OK=$((OK+1))
  else
    printf '  FALLO %-18s esperado=%s actual=%s\n' "$ruta" "$esperado" "$actual"
    FALLOS=$((FALLOS+1))
  fi
}

echo "=== Healthz ==="
curl -s "$BASE/healthz" && echo ""

echo "=== Numeros de referencia de los documentos ==="
check phd-tarifa phd '{"S":30000,"ss_pct":31.57,"ocd":1200,"h":1700,"alfa":1.25,"delta":1.4,"m":9,"tis":24,"iva":21}' '23.92'
check punto-equilibrio pe '{"cf":120000,"p":5000,"cv":2000,"bo":60000}' '40.0'

# Prestamo: comprobamos la cuota redondeada
cuota=$(curl -s -X POST "$BASE/demo/prestamo/calcular" -H "Content-Type: application/json" \
  -d '{"c0":100000,"tin":6.5,"m":12,"anos":5}' \
  | python3 -c "import sys,json; print(round(json.load(sys.stdin)['cuota'],2))" 2>/dev/null)
if [ "$cuota" = "1956.61" ]; then
  printf '  OK   prestamo            cuota=%s\n' "$cuota"; OK=$((OK+1))
else
  printf '  FALLO prestamo            esperado=1956.61 actual=%s\n' "$cuota"; FALLOS=$((FALLOS+1))
fi

# Financiacion: VAN sin financiación
van=$(curl -s -X POST "$BASE/demo/financiacion/calcular" -H "Content-Type: application/json" \
  -d '{"c0":18000,"tin":7,"n_anios":6,"tmar":10,"flujo_anual":5000,"anios_op":6}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['van_sin'])" 2>/dev/null)
if [ "$van" = "3776.3" ]; then
  printf '  OK   financiacion        VAN sin=%s\n' "$van"; OK=$((OK+1))
else
  printf '  FALLO financiacion        esperado=3776.3 actual=%s\n' "$van"; FALLOS=$((FALLOS+1))
fi

# Restaurante: PHD
phd_rest=$(curl -s -X POST "$BASE/demo/restaurante/calcular" -H "Content-Type: application/json" \
  -d '{"S":30000,"ss_pct":31.57,"ocd":1000,"h":1760,"h_prod":1200,"trabajadores":15,"indirectos":850000,"precio_adulto":200,"precio_infantil":100,"coste_adulto":20,"coste_infantil":15,"pct_adulto":60,"pct_infantil":40,"dias":200,"inversion":500000}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['phd'])" 2>/dev/null)
if [ "$phd_rest" = "22.99" ]; then
  printf '  OK   restaurante          PHD=%s\n' "$phd_rest"; OK=$((OK+1))
else
  printf '  FALLO restaurante         esperado=22.99 actual=%s\n' "$phd_rest"; FALLOS=$((FALLOS+1))
fi

echo ""
if [ "$FALLOS" -eq 0 ]; then
  echo "TODO OK ($OK comprobaciones)"
else
  echo "$FALLOS fallos de $OK+$FALLOS comprobaciones"
fi
