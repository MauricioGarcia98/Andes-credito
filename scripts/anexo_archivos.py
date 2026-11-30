"""Genera docs/tutorial/anexo-a-archivos.md: qué hace cada archivo del repo (desde su encabezado) y quién lo usa."""
import ast, re, subprocess, pathlib
ROOT = pathlib.Path(".")
files = subprocess.run(["git","ls-files"],capture_output=True,text=True).stdout.split()
keep = [f for f in files if not f.startswith("docs/") and not re.search(r"\.(png|svg|lock|excalidraw)$|__init__\.py$|lvdash\.json$|macro_real\.json$|package\.json$", f)
        and (re.search(r"\.(py|sql|ya?ml|tf|sh|js|toml)$", f) or f.endswith(("Makefile","Dockerfile")))]
keep = [f for f in keep if "free_edition" not in f]
src_all = {f: pathlib.Path(f).read_text(errors="ignore") for f in files if not f.startswith("docs/") and re.search(r"\.(py|sql|ya?ml|tf|sh|js|toml)$|Makefile",f)}

MANUAL = {
 "pyproject.toml": "Definición del paquete `andes-credito` (código en src/andes_credito) y dependencias por extra: dev (tests, Spark local, ruff), generators (simulador) y api (FastAPI). `uv build --wheel` genera el wheel que usan los jobs de Databricks.",
 ".github/workflows/ci.yml": "CI en cada PR y push a main: lint, dashboard generado = commiteado, tests (Spark local + Postgres real), búsqueda de secretos, build del wheel, `terraform validate` y `bundle validate`.",
 ".github/workflows/deploy.yml": "Deploy del bundle: dev automático al mergear a main; prod manual con aprobación (environment con reviewers). Después aplica vistas/permisos y despliega y evalúa Genie.",
 ".github/workflows/plataforma.yml": "Levanta o borra TODA la plataforma (Neon + Azure con Terraform + Databricks) con un botón o cambiando infra/estado.yml (GitOps). Acciones: up, capturas, portal, diagnostico, down. Login a Azure por OIDC, sin secretos.",
 "source_apis/Dockerfile": "Imagen de la API de la empresa (python:3.12-slim + uvicorn). La construye y sube al registro de Azure `infra/terraform/tf.sh` en la segunda pasada.",
 "source_apis/app/settings.py": "Configuración de la API por variables de entorno: DSN del core, secreto de webhooks y de tokens, clientes OAuth, API keys del buró, conexión de Event Hubs.",
 "infra/terraform/variables.tf": "Variables de Terraform: prefijo de nombres, región, DSN de Neon (sensible), imagen de la API (vacía en la primera pasada), mail del presupuesto.",
 "src/genie/cobranzas.yml": "Genie Agent de Cobranzas como código: tablas de priorización, promesas y pagos por banco; instrucciones (prioridad, promesas, débitos rechazados), preguntas de ejemplo y benchmarks.",
 "src/genie/dataops.yml": "Genie Agent de DataOps como código: controles de calidad, conciliación, tickets y frescura; instrucciones para diagnosticar fallas con causa probable y siguiente paso.",
 "resources/andes_credito.pipeline.yml": "Recurso del bundle: el pipeline medallón (serverless, triggered, Photon), carpeta de transformaciones y la configuración que lee el SQL (catálogo, landing, Event Hubs).",
 "resources/dashboard_alerts.yml": "Recurso del bundle: el dashboard AI/BI del directorio y 3 alertas SQL (pagos sin actualizar, costo del buró, salto de mora).",
 "resources/jobs.yml": "Recurso del bundle: los 3 jobs (horario, bootstrap, reproceso del snapshot) con sus tareas, dependencias, reintentos por tarea (0 en el buró), schedule y avisos.",
 "tests/conftest.py": "Fixtures compartidas de pytest: sesión de Spark local, conexión a Postgres de prueba (TEST_PG_DSN) y datos chicos de ejemplo.",
 "tests/test_escenario_y_macro.py": "Tests del escenario sellado (sello SHA-256, revelado que verifica el sello) y del multiplicador macro (rezago, suavizado, límites).",
 "tests/test_http_clients.py": "Tests de los clientes HTTP: backoff con Retry-After, tope de intentos, OAuth que se renueva, cursor, detección del cambio de paginación, presupuesto del buró.",
 "tests/test_model.py": "Tests del modelo del simulador: cronograma francés (cuotas = capital + intereses), determinismo con la misma semilla, rangos de montos y plazos.",
 "tests/test_rules.py": "Tests de las reglas de negocio: buckets de mora, días de atraso, mora por saldo vs. por cantidad y prohibición de float en montos.",
 "tests/test_sqlfile.py": "Tests del renderizador de SQL versionado: reemplazo de ${variables} y separación de sentencias.",
}

def header(f, t):
    if f in MANUAL:
        return MANUAL[f]
    if f.endswith(".py"):
        try:
            d = ast.get_docstring(ast.parse(t))
            if d: return d.strip()
        except Exception: pass
    lines = []
    for ln in t.splitlines():
        s = ln.strip()
        if not s and not lines: continue
        if s.startswith(("#!",)): continue
        if s.startswith(("#","--","//")):
            c = re.sub(r"^(#+|--+|//+)\s?","",s).strip("= ")
            if c: lines.append(c)
            continue
        if s.startswith('"""') : break
        break
    return "\n".join(lines)

def usado_por(f):
    stem = pathlib.Path(f).stem
    pats = {stem, f, pathlib.Path(f).name}
    mod = f.replace("/",".").removesuffix(".py").removeprefix("src.")
    pats.add(mod)
    out = []
    for g, t in src_all.items():
        if g == f: continue
        if any(p and (p in t) for p in (pathlib.Path(f).name, mod if f.endswith(".py") else "@@")):
            out.append(g)
    return sorted(set(out))[:6]

GROUPS = [
 ("Raíz y entorno", lambda f: "/" not in f or f.startswith(".devcontainer")),
 ("CI/CD (.github/workflows)", lambda f: f.startswith(".github/")),
 ("Simulador de la empresa (generators/)", lambda f: f.startswith("generators/")),
 ("API de la empresa (source_apis/)", lambda f: f.startswith("source_apis/")),
 ("Infraestructura (infra/)", lambda f: f.startswith("infra/")),
 ("Librería de ingesta (src/andes_credito/)", lambda f: f.startswith("src/andes_credito/")),
 ("Tareas de los jobs (src/jobs/)", lambda f: f.startswith("src/jobs/")),
 ("Pipeline medallón (src/pipelines/)", lambda f: f.startswith("src/pipelines/")),
 ("SQL versionado (src/sql/)", lambda f: f.startswith("src/sql/")),
 ("Genie como código (src/genie/)", lambda f: f.startswith("src/genie/")),
 ("Bundle de Databricks (resources/)", lambda f: f.startswith("resources/")),
 ("Scripts (scripts/)", lambda f: f.startswith("scripts/")),
 ("Tests (tests/)", lambda f: f.startswith("tests/")),
]
out = ["# Anexo A · Qué hace cada archivo del repo\n",
"Referencia completa: **cada archivo de código, SQL, YAML, Terraform y scripts** del proyecto, agrupado por carpeta.",
"Para cada uno: **qué hace** (tomado del encabezado que documenta el propio archivo), **líneas** (para dimensionar)",
"y **quién lo usa** (otros archivos que lo referencian). Para el *por qué* de las decisiones, ver los capítulos del",
"tutorial y [decisiones-tecnicas.md](../decisiones-tecnicas.md); para el recorrido línea por línea de los archivos",
"clave, el [Anexo B](anexo-b-recorrido-codigo.md).\n",
"> Este anexo se genera con `python scripts/anexo_archivos.py` a partir de los encabezados de cada archivo:",
"> si agregás un archivo, documentá su propósito en las primeras líneas y regenerá el anexo.\n"]
done=set()
for title, pred in GROUPS:
    fs=[f for f in keep if pred(f) and f not in done]
    if not fs: continue
    out.append(f"\n## {title}\n")
    for f in fs:
        done.add(f)
        t = pathlib.Path(f).read_text(errors="ignore")
        h = header(f,t) or "(sin encabezado: ver el código)"
        users = usado_por(f)
        out.append(f"### [`{f}`](../../{f.replace(' ','%20')})  ·  {len(t.splitlines())} líneas\n")
        out.append("\n".join("> "+l if l else ">" for l in h.splitlines()))
        if users:
            out.append("\n**Lo usan:** " + ", ".join(f"`{u}`" for u in users))
        out.append("")
pathlib.Path("docs/tutorial/anexo-a-archivos.md").write_text("\n".join(out)+"\n")
print(len(done), "archivos")
