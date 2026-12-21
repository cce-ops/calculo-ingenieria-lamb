# Cálculo e Ingeniería (LAMB) — bloque 1 de la consolidación

Herramienta única que agrupa las calculadoras de ingeniería para la asignatura
**Projectes d'Enginyeria** sobre la plantilla
[`lamb-tool-template`](https://github.com/Lamb-Project/lamb-tool-template)
(**Python 3.12 + FastAPI + Jinja2 + SQLite + LTI 1.1**) para poder integrarse
como actividad en Atenea/Moodle.

Consolida en un solo repositorio y una sola app:

- `cce-ops/herramientas-ingenieria-lamb` (proyectos y diseño de producto)
- `cce-ops/validador-ingenieria-lamb` (validador financiero y de costes)

Los repositorios originales de Streamlit y las migraciones individuales se
mantienen intactos como archivo.

## Herramientas incluidas (8)

### 📐 Proyectos y diseño

| Herramienta | Ruta | Qué hace | ¿IA? |
|-------------|------|----------|------|
| **Viabilidad** | `/tools/viabilidad` | VAN, TIR, Payback a partir de inversión y flujos de caja | No |
| **Planificador** | `/tools/planificador` | PERT/CPM, camino crítico, Gantt, matriz de Zaderenko y EVM (estándar y por actividad) | No |
| **Diseño de Producto** | `/tools/diseno` | PDS, AMFE (NPR), Ishikawa y QFD (casa de la calidad) | PDS/Ishikawa usan `/api/analizar` si el administrador configura la IA; si no, orientación local con corrección y sugerencias |

### 💶 Validación financiera y de costes

| Herramienta | Ruta | Qué hace | ¿IA? |
|-------------|------|----------|------|
| **PHD y Tarifa Final** | `/tools/phd-tarifa` | PHD, PHT, tarifa con/sin IVA y autocertificación | No |
| **Préstamo Francés y TAE** | `/tools/prestamo` | Cuota, cuadro de amortización, TAE y autocertificación | No |
| **Punto de Equilibrio** | `/tools/punto-equilibrio` | PE clásico y con beneficio objetivo | No |
| **Financiación y VAN** | `/tools/financiacion` | Comparar al contado vs préstamo, ΔVAN y recomendación | No |
| **Costes / Restaurante** | `/tools/restaurante` | PHD, δ, α, PE diario, beneficio máximo, IS 25 % y PR | No |

Además se conserva el **chat** de estudiante con LAMB y el panel de
profesorado (roster, notas y passback al LMS).

## Estructura del repositorio

```
.
├── app/
│   ├── main.py              # ensambla FastAPI y monta routers
│   ├── config.py            # boot config (env obligatorios)
│   ├── db.py                # SQLite: usuarios, sesiones, notas, mensajes, actividades
│   ├── settings_store.py    # config en tiempo de ejecución (BD, editada en /admin)
│   ├── sessions.py          # sesiones LTI + sesiones de administración
│   ├── lamb_client.py       # cliente a la API OpenAI-compatible de LAMB
│   ├── lti/
│   │   ├── validation.py    # validación OAuth 1.0a de lanzamientos entrantes
│   │   └── outcomes.py      # replaceResult (envío de notas al LMS)
│   ├── routers/
│   │   ├── lti_launch.py    # puerta de entrada LTI
│   │   ├── chat.py          # chat estudiante ↔ LAMB
│   │   ├── instructor.py    # setup, dashboard, set/send grades
│   │   ├── admin.py         # consola de administración (/admin)
│   │   ├── api.py           # proxy /api/analizar (IA centralizada)
│   │   └── tools.py         # las 8 herramientas (páginas /tools y cálculo)
│   ├── tools/
│   │   ├── calculations.py  # viabilidad, planificador, Zaderenko, PDS/AMFE/Ishikawa/QFD
│   │   ├── evm.py           # gestión del valor ganado (EVM)
│   │   └── finanzas.py      # PHD/tarifa, préstamo/TAE, PE, financiación/VAN, restaurante
│   ├── static/              # CSS + JS de cada herramienta, chat y utilidades
│   └── templates/           # Jinja2 (selector, 8 herramientas, nav, chat, panel, admin…)
├── tests/
│   ├── test_basic.py        # healthz + cálculos de proyectos/diseño
│   └── test_validador.py    # números de referencia del validador
├── verificar.sh             # comprobación rápida por HTTP de los 5 endpoints demo
├── data/                    # SQLite (volumen en Docker)
├── Dockerfile
├── docker-compose.yaml
├── requirements.txt
├── requirements-dev.txt
├── .env.example
└── LICENSE (GPL-3.0)
```

## Puesta en marcha local

### Con Docker (recomendado)

```bash
git clone https://github.com/cce-ops/calculo-ingenieria-lamb.git
cd calculo-ingenieria-lamb
cp .env.example .env
# Edita .env y rellena ADMIN_USERNAME, ADMIN_PASSWORD, PUBLIC_BASE_URL
docker compose up --build
```

La herramienta queda en `http://localhost:8080`.

### Sin Docker

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edita .env y rellena los obligatorios
uvicorn app.main:app --port 8080
```

## Pruebas y demos sin LMS

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

Páginas demo (solo desarrollo local; en producción LTI se usan las rutas
`/tools/...` y se adjunta `?session=` en las llamadas JS):

- Selector demo: `/demo`
- Proyectos y diseño: `/demo/viabilidad`, `/demo/planificador`, `/demo/diseno`
- Validador: `/demo/phd-tarifa`, `/demo/prestamo`, `/demo/punto-equilibrio`,
  `/demo/financiacion`, `/demo/restaurante`

Con la app arrancada en el puerto 8080: `./verificar.sh` comprueba por HTTP
los cinco endpoints del validador con los números de referencia.

## Registro en Atenea / Moodle

1. Arranca la herramienta y abre `/admin` (credenciales de `.env`).
2. Rellena:
   - **URL base de LAMB** y **clave de API** (proporcionadas por el equipo LAMB de la UPC).
   - **Consumer key LTI** y **secreto compartido** (el mismo par que pondrás en el LMS).
   - Opcionalmente, los campos de **IA** (`ia_base_url`, `ia_api_key`, `ia_model`) para que PDS e Ishikawa usen el proxy `/api/analizar`. Si no se configuran, esas herramientas ofrecen una orientación local con corrección propuesta y sugerencias.
3. La página te muestra la **URL de lanzamiento LTI** (`PUBLIC_BASE_URL/lti/launch`).
4. En Atenea/Moodle, crea una actividad **Herramienta externa (LTI)** con esa URL, el consumer key y el secreto.
5. Cuando un estudiante o profesor lance la actividad, se crea su sesión y se le dirige a las herramientas (estudiante) o al setup/dashboard (profesor).

Para probar el flujo LTI sin Atenea se puede usar el simulador oficial
[`lamb-lti-test-tool`](https://github.com/Lamb-Project/lamb-lti-test-tool)
siguiendo `docs/testing-with-lti-test-tool.md` de `lamb-tool-template`.

## Consolidación (qué cambia respecto a las dos herramientas previas)

- Un único selector `/tools` con los dos grupos (proyectos/diseño y validador).
  Para pruebas locales existe `/demo` con el mismo selector y enlaces a las
  páginas demo; las páginas incluyen el enlace «Volver a herramientas»
  apuntando a `/demo` o `/tools` según el modo.
- El JS de viabilidad, planificador, diseño y validador calcula la base de la
  API según la ruta (`/tools` en LTI, `/demo` en pruebas), añade
  `?session=<token>` en modo LTI (fallback seguro para iframes del LMS) y se
  añadieron los endpoints LTI de EVM (`/tools/evm/estandar` y
  `/tools/evm/actividad`), que antes solo existían en `/demo`.
- `app/tools/finanzas.py` contiene la lógica del validador; `calculations.py` y
  `evm.py` la de proyectos/diseño. Sin cambios en las fórmulas.
- Se eliminaron del repo los `__pycache__` que estaban versionados por error.

## Licencia

GPL-3.0 (misma que `lamb-tool-template`), para poder plegarse después al
ecosistema LAMB como extensión.
