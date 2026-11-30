# Anexo A · Qué hace cada archivo del repo

Referencia completa: **cada archivo de código, SQL, YAML, Terraform y scripts** del proyecto, agrupado por carpeta.
Para cada uno: **qué hace** (tomado del encabezado que documenta el propio archivo), **líneas** (para dimensionar)
y **quién lo usa** (otros archivos que lo referencian). Para el *por qué* de las decisiones, ver los capítulos del
tutorial y [decisiones-tecnicas.md](../decisiones-tecnicas.md); para el recorrido línea por línea de los archivos
clave, el [Anexo B](anexo-b-recorrido-codigo.md).

> Este anexo se genera con `python scripts/anexo_archivos.py` a partir de los encabezados de cada archivo:
> si agregás un archivo, documentá su propósito en las primeras líneas y regenerá el anexo.


## Raíz y entorno

### [`Makefile`](../../Makefile)  ·  51 líneas

> Atajos. Cargá variables con: set -a; . ./.env; set +a

**Lo usan:** `scripts/anexo_archivos.py`

### [`databricks.yml`](../../databricks.yml)  ·  65 líneas

> Declarative Automation Bundle de AndesCrédito.
> databricks bundle validate -t dev
> databricks bundle deploy   -t dev
> databricks bundle run andes_credito_bootstrap -t dev   # primera vez

**Lo usan:** `infra/terraform/versions.tf`, `scripts/anexo_archivos.py`, `scripts/diagrams/build.py`, `tests/test_project_files.py`

### [`docker-compose.yml`](../../docker-compose.yml)  ·  25 líneas

> Entorno local completo: Postgres (hace de Neon) + API de la empresa.
> docker compose up -d && make seed && make live

**Lo usan:** `scripts/anexo_archivos.py`

### [`pyproject.toml`](../../pyproject.toml)  ·  36 líneas

> Definición del paquete `andes-credito` (código en src/andes_credito) y dependencias por extra: dev (tests, Spark local, ruff), generators (simulador) y api (FastAPI). `uv build --wheel` genera el wheel que usan los jobs de Databricks.

**Lo usan:** `scripts/anexo_archivos.py`


## CI/CD (.github/workflows)

### [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml)  ·  61 líneas

> CI en cada PR y push a main: lint, dashboard generado = commiteado, tests (Spark local + Postgres real), búsqueda de secretos, build del wheel, `terraform validate` y `bundle validate`.

**Lo usan:** `scripts/anexo_archivos.py`, `scripts/diagrams/build.py`

### [`.github/workflows/deploy.yml`](../../.github/workflows/deploy.yml)  ·  44 líneas

> Deploy del bundle: dev automático al mergear a main; prod manual con aprobación (environment con reviewers). Después aplica vistas/permisos y despliega y evalúa Genie.

**Lo usan:** `scripts/anexo_archivos.py`, `scripts/diagrams/build.py`

### [`.github/workflows/plataforma.yml`](../../.github/workflows/plataforma.yml)  ·  182 líneas

> Levanta o borra TODA la plataforma (Neon + Azure con Terraform + Databricks) con un botón o cambiando infra/estado.yml (GitOps). Acciones: up, capturas, portal, diagnostico, down. Login a Azure por OIDC, sin secretos.

**Lo usan:** `infra/estado.yml`, `infra/terraform/tf.sh`, `scripts/anexo_archivos.py`, `scripts/diagrams/build.py`


## Simulador de la empresa (generators/)

### [`generators/chaos/bonus_api_paginacion.py`](../../generators/chaos/bonus_api_paginacion.py)  ·  18 líneas

> Bonus — La API de cobranzas cambia la paginación (de cursor a page) sin avisar.
>
> El extractor lee la primera página, no encuentra ``next_cursor`` y termina "bien"
> con datos incompletos. El chequeo contra ``X-Total-Count`` lo convierte en un
> error explícito (IncompleteExtraction) y el watermark no avanza.
>
>     python -m generators.chaos.bonus_api_paginacion [--revert]

### [`generators/chaos/bonus_rate_limit_token.py`](../../generators/chaos/bonus_rate_limit_token.py)  ·  16 líneas

> Bonus — Rate limit agresivo (429) y token OAuth que vence a los 60 s.
>
> El cliente tiene que respetar Retry-After y renovar el token a mitad de la extracción.
>
>     python -m generators.chaos.bonus_rate_limit_token [--revert]

### [`generators/chaos/common.py`](../../generators/chaos/common.py)  ·  32 líneas

> Helpers de los scripts de caos.

**Lo usan:** `generators/chaos/bonus_api_paginacion.py`, `generators/chaos/bonus_rate_limit_token.py`, `generators/chaos/inc01_webhooks_duplicados.py`, `generators/chaos/inc02_reverso_tardio.py`, `generators/chaos/inc03_montos_double.py`, `generators/chaos/inc04_buro_timeouts.py`

### [`generators/chaos/inc01_webhooks_duplicados.py`](../../generators/chaos/inc01_webhooks_duplicados.py)  ·  31 líneas

> Incidente #1 — El procesador reenvía webhooks (entrega "al menos una vez").
>
> Sube la tasa de reenvío del 2 % al 40 % durante el próximo período del simulador.
> Con el código viejo (append + SUM de todos los 'approved') las cuotas quedan
> pagadas dos veces y la mora baja artificialmente.
>
>     python -m generators.chaos.inc01_webhooks_duplicados [--rate 0.4] [--revert]

### [`generators/chaos/inc02_reverso_tardio.py`](../../generators/chaos/inc02_reverso_tardio.py)  ·  50 líneas

> Incidente #2 — Pagos revertidos que llegan 3 días después.
>
> Toma N pagos aprobados hace ~3 días y emite su ``payment.reversed`` AHORA (con
> event_ts = aprobación + 3 días). Actualiza el core (la cuota vuelve a PENDIENTE).
> Si el snapshot no se recalcula hacia atrás, esos clientes figuran al día.
>
>     python -m generators.chaos.inc02_reverso_tardio [--n 60]

### [`generators/chaos/inc03_montos_double.py`](../../generators/chaos/inc03_montos_double.py)  ·  44 líneas

> Incidente #3 — Montos guardados como double.
>
> Demostración reproducible de por qué no se usa float para plata: suma los pagos
> del export histórico como float (así lo hacía la primera versión del pipeline,
> con schema inference → DOUBLE) y como Decimal, y compara contra el core.
>
>     python -m generators.chaos.inc03_montos_double

### [`generators/chaos/inc04_buro_timeouts.py`](../../generators/chaos/inc04_buro_timeouts.py)  ·  22 líneas

> Incidente #4 — El buró responde lento y se reintenta sin control.
>
> Hace que el 60 % de las consultas tarde 8 s (el cliente corta a los 5 s). El
> buró COBRA igual cada intento. Con reintentos agresivos (versión vieja: 5
> intentos + reintentos del job) el costo del día se triplica.
>
>     python -m generators.chaos.inc04_buro_timeouts [--rate 0.6] [--revert]

### [`generators/chaos/inc05_hard_delete.py`](../../generators/chaos/inc05_hard_delete.py)  ·  38 líneas

> Incidente #5 — El core borra (hard delete) préstamos anulados.
>
> Anula N préstamos recientes con DELETE (en cascada las cuotas). Sin el outbox
> de borrados, la extracción por updated_at nunca se entera y quedan "préstamos
> fantasma" en silver/gold. Con --no-outbox se simula el core viejo (sin trigger).
>
>     python -m generators.chaos.inc05_hard_delete [--n 15] [--no-outbox]

### [`generators/chaos/inc06_genie_mora.py`](../../generators/chaos/inc06_genie_mora.py)  ·  26 líneas

> Incidente #6 — Genie responde mal la mora.
>
> Despliega el Genie Agent de Riesgo en su versión "rota" (tabla cruda, sin metric
> view ni instrucciones) y abre el ticket del directorio. Para arreglarlo:
> ``python scripts/deploy_genie.py --agent riesgo`` (versión buena) y
> ``python scripts/genie_eval.py --agent riesgo`` para comprobarlo.
>
>     python -m generators.chaos.inc06_genie_mora --catalog andes_credito_dev --warehouse-id <id>

**Lo usan:** `scripts/diagrams/build.py`

### [`generators/config.py`](../../generators/config.py)  ·  27 líneas

> Configuración del simulador (variables de entorno, ver .env.example).

**Lo usan:** `generators/chaos/inc01_webhooks_duplicados.py`, `generators/chaos/inc02_reverso_tardio.py`, `generators/chaos/inc03_montos_double.py`, `generators/chaos/inc05_hard_delete.py`, `generators/live.py`, `generators/seed.py`

### [`generators/db.py`](../../generators/db.py)  ·  50 líneas

> Helpers de Postgres para el simulador.

**Lo usan:** `generators/chaos/inc01_webhooks_duplicados.py`, `generators/live.py`, `generators/seed.py`

### [`generators/escenario.py`](../../generators/escenario.py)  ·  185 líneas

> Escenarios del simulador: qué le pasó "por dentro" a AndesCrédito.
>
> Hay dos modos:
>
> - ``historia``: escenario fijo y documentado (política más laxa en jun-2026, falla del débito automático de
>   "Banco del Plata" en sep-2026). Sirve para los incidentes, los tests y para aprender.
> - ``ciego``: el simulador SORTEA en secreto entre 2 y 4 causas internas (cuáles, cuándo y con qué fuerza) a partir
>   de un catálogo, con una semilla aleatoria. El escenario queda **sellado**: se publica solo su hash SHA-256
>   (``docs/casos/escenario_sellado.json``) y el detalle se guarda en ``data/escenario_secreto.json`` (fuera del
>   repo). El análisis se hace sin mirarlo; al final se revela y se compara:
>
>       python -m generators.escenario revelar
>
> En ambos modos el riesgo de cada cliente además se mueve con la **economía real** (EMAE de su rubro y salario
> real, de INDEC), que nadie controla.
>
> Los eventos dejan rastro en los datos como en una empresa real (la política aparece como ``policy_version``, el
> banco como ``rejection_reason``, el fraude como un canal de originación…): lo ambiguo es **cuánto** explica cada
> uno de la suba de la mora, y si hay otros factores mezclados.

**Lo usan:** `generators/live.py`, `generators/model.py`, `generators/seed.py`, `scripts/casos/contrafactual.py`, `scripts/diagrams/build.py`, `tests/test_integration.py`

### [`generators/live.py`](../../generators/live.py)  ·  196 líneas

> Simulación en vivo: cada ``--interval`` segundos avanza la empresa hasta "ahora".
>
>     python -m generators.live --interval 300
>
> En cada tick:
> 1. Nuevas solicitudes y préstamos (según el ritmo mensual de originación).
> 2. Ejecuta el plan de pagos vencido: débitos rechazados, pagos aprobados y
>    reversos → eventos al procesador (webhook / Event Hubs / archivos) y
>    actualización del core.
> 3. Gestiones de cobranza sobre préstamos con cuotas vencidas.
> 4. Algunos clientes actualizan sus datos (para que el CDC tenga updates).

**Lo usan:** `.github/workflows/plataforma.yml`, `generators/chaos/inc01_webhooks_duplicados.py`, `generators/seed.py`

### [`generators/model.py`](../../generators/model.py)  ·  501 líneas

> Modelo de negocio simulado de AndesCrédito.
>
> Todo lo que pasa en la "empresa" sale de acá: solicitudes, aprobaciones, cronogramas, si una cuota se paga
> (y cuándo), rechazos de débito, reversos y gestiones de cobranza.
>
> ¿Qué hace subir la mora? Dos fuerzas que el análisis tiene que separar:
>
> 1. **La economía real** (no la controla nadie): el riesgo mensual de cada cliente se multiplica según la
>    actividad real de su rubro (EMAE sectorial de INDEC, interanual, suavizado 3 meses y con 2 meses de rezago) y el
>    salario real (salarios privados / IPC). Datos en ``generators/data/macro_real.json``.
> 2. **Lo que pasó adentro de la empresa** (``generators/escenario.py``): en modo ``historia`` es un escenario fijo
>    y documentado; en modo ``ciego`` se sortea en secreto y se revela al final del análisis.

**Lo usan:** `generators/chaos/inc02_reverso_tardio.py`, `generators/live.py`, `generators/seed.py`, `scripts/anexo_archivos.py`, `scripts/casos/contrafactual.py`, `tests/test_escenario_y_macro.py`

### [`generators/run_all.py`](../../generators/run_all.py)  ·  15 líneas

> Punto de entrada del simulador.
>
> python -m generators.run_all seed --reset        # historia desde 2025-08 hasta hoy
> python -m generators.run_all live --interval 300 # empresa "viva"

**Lo usan:** `Makefile`

### [`generators/seed.py`](../../generators/seed.py)  ·  143 líneas

> Carga histórica: simula AndesCrédito desde SIM_START_DATE hasta hoy.
>
>     python -m generators.seed --reset
>
> Escribe:
> - Postgres: core (clientes, solicitudes, préstamos, cuotas), cobranzas (gestiones)
>   y sim (plan de pagos futuro, que después ejecuta ``generators.live``).
> - Landing ``payments/backfill/``: el histórico de eventos del procesador de pagos
>   (el procesador lo entrega como export de archivos; lo nuevo llega por webhook).

**Lo usan:** `.github/workflows/plataforma.yml`

### [`generators/sinks.py`](../../generators/sinks.py)  ·  172 líneas

> Destinos de los eventos de pago y de los archivos de landing.
>
> - ``WebhookSink``: como en producción. El "procesador de pagos" llama al webhook
>   de nuestra API (firmado con HMAC) y la API publica en Event Hubs.
> - ``EventHubsSink``: publica directo en Event Hubs (atajo para pruebas).
> - ``FileSink``: escribe JSONL en landing (local o Volume). Lo usa el backfill
>   histórico y el modo Free Edition (sin Event Hubs).
>
> Entrega "al menos una vez": con ``duplicate_rate`` > 0 algunos eventos se
> reenvían idénticos (mismo ``event_id``), como hace cualquier procesador real.

**Lo usan:** `generators/chaos/inc02_reverso_tardio.py`, `generators/live.py`, `generators/seed.py`, `scripts/ticket.py`, `tests/test_integration.py`


## API de la empresa (source_apis/)

### [`source_apis/Dockerfile`](../../source_apis/Dockerfile)  ·  8 líneas

> Imagen de la API de la empresa (python:3.12-slim + uvicorn). La construye y sube al registro de Azure `infra/terraform/tf.sh` en la segunda pasada.

**Lo usan:** `docker-compose.yml`, `infra/terraform/main.tf`, `infra/terraform/tf.sh`, `scripts/anexo_archivos.py`

### [`source_apis/app/bureau_model.py`](../../source_apis/app/bureau_model.py)  ·  39 líneas

> Modelo determinístico del buró de crédito simulado.
>
> El informe de una persona depende solo de su DNI (hash), así el generador de
> datos y la API del buró coinciden sin compartir base de datos.

**Lo usan:** `generators/model.py`, `source_apis/app/main.py`, `tests/test_model.py`

### [`source_apis/app/chaos.py`](../../source_apis/app/chaos.py)  ·  49 líneas

> Perillas de caos de la API, guardadas en Postgres (sim.state) para que
> apliquen a todas las instancias de la API. Los scripts de
> ``generators/chaos`` las cambian con ``PUT /admin/chaos``.

**Lo usan:** `tests/test_integration.py`

### [`source_apis/app/events.py`](../../source_apis/app/events.py)  ·  41 líneas

> Publicación de eventos de pago en Event Hubs (o archivo local si no hay EH).

**Lo usan:** `source_apis/app/main.py`

### [`source_apis/app/main.py`](../../source_apis/app/main.py)  ·  256 líneas

> APIs de los sistemas de AndesCrédito (se despliega en Azure Container Apps).
>
> Tres "sistemas" en una sola app para mantener bajo el costo:
>
> - ``/oauth/token`` + ``/cobranzas/v1/gestiones``: sistema de cobranzas. OAuth2
>   client-credentials, paginación por cursor, rate limit (429 + Retry-After).
> - ``/buro/v1/informes/{dni}``: buró de crédito externo. API key, COBRA por
>   consulta (header ``X-Query-Cost``), a veces lento.
> - ``/webhooks/pagos``: recibe los webhooks del procesador de pagos (firma HMAC)
>   y los publica en Event Hubs. No deduplica a propósito: la idempotencia es
>   responsabilidad del lakehouse (incidente #1).
>
> Correr local:  uvicorn source_apis.app.main:app --reload

**Lo usan:** `Makefile`, `tests/test_integration.py`

### [`source_apis/app/settings.py`](../../source_apis/app/settings.py)  ·  29 líneas

> Configuración de la API por variables de entorno: DSN del core, secreto de webhooks y de tokens, clientes OAuth, API keys del buró, conexión de Event Hubs.

**Lo usan:** `scripts/anexo_archivos.py`, `source_apis/app/main.py`


## Infraestructura (infra/)

### [`infra/azure/bootstrap_github_oidc.sh`](../../infra/azure/bootstrap_github_oidc.sh)  ·  100 líneas

> Una sola vez, en Azure Cloud Shell (portal.azure.com → ícono >_ → Bash):
> curl -sL https://raw.githubusercontent.com/<OWNER>/<REPO>/main/infra/azure/bootstrap_github_oidc.sh \
> | bash -s -- <OWNER>/<REPO>
> Crea la identidad con la que GitHub Actions despliega en Azure SIN contraseñas (OIDC / federated credential):
> - App registration + service principal "gh-andes-credito"
> - Credencial federada: solo el environment "azure" de TU repo puede usarla
> - Roles en la suscripción: Contributor (crear recursos) y Role Based Access Control Administrator
> (dar a Databricks permiso sobre su storage)
> - Permiso de Microsoft Graph User.ReadWrite.All (crear y borrar el usuario temporal de las capturas)
> - Registra los resource providers que usa el proyecto
> Al final imprime 3 IDs. NO son secretos: van como *variables* del repo en GitHub.
> Para deshacerlo: bash bootstrap_github_oidc.sh <OWNER>/<REPO> --remove

**Lo usan:** `.github/workflows/plataforma.yml`, `scripts/anexo_archivos.py`, `scripts/diagrams/build.py`, `scripts/render/guia_visual.py`

### [`infra/estado.yml`](../../infra/estado.yml)  ·  8 líneas

> Estado deseado de la plataforma (GitOps). Cambiar este valor y hacer push dispara .github/workflows/plataforma.yml.
> up        levantar todo (Neon + Azure + Databricks) y sacar capturas
> capturas  solo volver a sacar capturas
> portal    solo las capturas del portal de Azure (rápido)
> diagnostico  imprimir los errores reales del job y del pipeline en Databricks
> down      borrar todo

**Lo usan:** `.github/workflows/plataforma.yml`, `scripts/anexo_archivos.py`, `scripts/diagrams/build.py`

### [`infra/neon/neon.py`](../../infra/neon/neon.py)  ·  81 líneas

> Crea, consulta o borra el proyecto Neon del core usando la API de Neon (idempotente).
>
>     NEON_API_KEY=... python infra/neon/neon.py up     # crea (o reusa) y escribe PG_DSN en $GITHUB_ENV / stdout
>     NEON_API_KEY=... python infra/neon/neon.py down   # borra el proyecto (y con él, todos los datos)
>
> Variables: NEON_PROJECT_NAME (default andes-credito), NEON_REGION (default aws-us-east-1: Virginia, la misma zona que eastus2 de Azure; Neon dejó de ofrecer regiones de Azure).
> En GitHub Actions la connection string se enmascara en los logs y se pasa a los pasos siguientes por $GITHUB_ENV.

**Lo usan:** `.github/workflows/plataforma.yml`, `infra/terraform/variables.tf`

### [`infra/postgres/01_schema.sql`](../../infra/postgres/01_schema.sql)  ·  171 líneas

> AndesCrédito — sistemas operacionales (Postgres en Neon)
> core      : core de préstamos (el sistema transaccional de la fintech)
> cobranzas : sistema de gestiones del call center (lo expone la API)
> buro      : base del buró de crédito simulado (lo expone la API del buró)
> sim       : estado interno del simulador (la plataforma de datos NO lo lee)
> Idempotente: se puede correr varias veces.

**Lo usan:** `generators/db.py`, `infra/postgres/neon_http_copy.py`, `scripts/anexo_archivos.py`

### [`infra/postgres/neon_http_copy.py`](../../infra/postgres/neon_http_copy.py)  ·  84 líneas

> Copia el core (Postgres local) a Neon usando la API SQL de Neon por HTTPS.
>
> Para entornos donde el puerto 5432 está bloqueado y solo sale HTTPS (sandboxes, redes corporativas).
> Aplica infra/postgres/01_schema.sql y copia cada tabla en lotes con json_populate_recordset.
>
>     PG_DSN=<origen> NEON_DSN=<destino> python infra/postgres/neon_http_copy.py

### [`infra/terraform/backend.tf`](../../infra/terraform/backend.tf)  ·  11 líneas

> Dónde guarda Terraform su estado: un blob en un storage de Azure.
> Los valores (resource group, cuenta, contenedor) se pasan en `terraform init -backend-config=...`
> porque dependen de la suscripción. Los crea el workflow antes del init (infra/terraform/state.sh).
> Por qué remoto y no un archivo local: cada corrida de GitHub Actions arranca en una máquina nueva; sin un
> estado compartido, Terraform no sabría qué creó la corrida anterior y no podría borrarlo con `down`.

**Lo usan:** `infra/terraform/versions.tf`, `scripts/anexo_archivos.py`

### [`infra/terraform/main.tf`](../../infra/terraform/main.tf)  ·  320 líneas

> Recursos de Azure. Todo vive en UN resource group: `terraform destroy` lo borra entero.
> El diagrama docs/arquitectura/img/12-plataforma-azure.png muestra cómo se conectan.

**Lo usan:** `scripts/anexo_archivos.py`

### [`infra/terraform/outputs.tf`](../../infra/terraform/outputs.tf)  ·  46 líneas

> Valores que necesitan los pasos siguientes (API, Databricks, capturas). Ninguno es secreto:
> los secretos quedan en Key Vault y se leen de ahí.

**Lo usan:** `scripts/anexo_archivos.py`

### [`infra/terraform/tf.sh`](../../infra/terraform/tf.sh)  ·  116 líneas

> Envoltorio de Terraform para AndesCrédito (lo usa .github/workflows/plataforma.yml; también sirve en local
> después de `az login`).
> bash infra/terraform/tf.sh apply     # crea el storage del estado si falta, init, plan y apply
> bash infra/terraform/tf.sh destroy   # destroy y después borra el storage del estado (no queda nada)
> bash infra/terraform/tf.sh plan      # solo muestra qué cambiaría
> Requiere PG_DSN (Neon) para apply/plan. Opcional: BUDGET_EMAIL.
> Las salidas (nombres de recursos, URLs; ningún secreto) se escriben en infra/azure/.outputs.env y,
> en GitHub Actions, en $GITHUB_ENV con los mismos nombres que usan los pasos siguientes.

**Lo usan:** `.github/workflows/plataforma.yml`, `infra/terraform/main.tf`, `infra/terraform/variables.tf`, `scripts/anexo_archivos.py`, `scripts/plataforma/databricks_azure.py`, `scripts/render/guia_visual.py`

### [`infra/terraform/variables.tf`](../../infra/terraform/variables.tf)  ·  41 líneas

> Variables de Terraform: prefijo de nombres, región, DSN de Neon (sensible), imagen de la API (vacía en la primera pasada), mail del presupuesto.

**Lo usan:** `scripts/anexo_archivos.py`

### [`infra/terraform/versions.tf`](../../infra/terraform/versions.tf)  ·  42 líneas

> Infraestructura de Azure de AndesCrédito con Terraform.
> Qué hace Terraform acá: describe en código TODOS los recursos de Azure (qué existen y cómo se configuran).
> `terraform apply` los crea o los ajusta hasta que coincidan con el código; `terraform destroy` borra
> exactamente lo que creó. El "estado" (qué creó y con qué ID) se guarda en un storage de Azure aparte
> (ver backend.tf), así cualquier corrida de GitHub Actions sabe qué hay.
> Lo que NO hace Terraform: lo de adentro de Databricks (jobs, pipeline, dashboard, Genie). Eso lo despliegan
> los Declarative Automation Bundles (databricks.yml), que son la herramienta nativa para eso.

**Lo usan:** `scripts/anexo_archivos.py`


## Librería de ingesta (src/andes_credito/)

### [`src/andes_credito/clients/bureau.py`](../../src/andes_credito/clients/bureau.py)  ·  104 líneas

> Cliente del buró de crédito (API externa que COBRA por consulta).
>
> Controles de costo (incidente #4):
> - Caché: no se consulta un DNI que ya tiene informe en los últimos ``ttl_days``.
> - Tope de intentos por DNI (``max_attempts``), sin reintentar timeouts en loop.
> - Presupuesto por corrida (``max_queries`` y ``max_cost``): si se alcanza, se corta.
> - Se registra el costo informado por la API en cada respuesta (``X-Query-Cost``).

**Lo usan:** `resources/jobs.yml`, `src/jobs/extract_bureau.py`, `tests/test_http_clients.py`

### [`src/andes_credito/clients/collections.py`](../../src/andes_credito/clients/collections.py)  ·  110 líneas

> Cliente de la API del sistema de cobranzas.
>
> - OAuth2 client-credentials, con renovación del token antes de que venza.
> - Paginación por cursor (``next_cursor``). Nunca asumir ``page=N``: cuando la API
>   cambió de paginación (ver runbook ``api-paginacion.md``) el job trajo una sola
>   página sin error. Por eso validamos contra ``X-Total-Count``.
> - 429 → backoff respetando ``Retry-After``.

**Lo usan:** `Makefile`, `resources/jobs.yml`, `src/jobs/extract_collections.py`, `tests/test_http_clients.py`, `tests/test_integration.py`

### [`src/andes_credito/extract/core.py`](../../src/andes_credito/extract/core.py)  ·  123 líneas

> Extracción incremental del core de préstamos (Postgres).
>
> Estrategia:
> - Por tabla, se leen las filas con ``updated_at > watermark - solapamiento``.
>   El solapamiento cubre transacciones que commitean tarde con un updated_at
>   anterior al watermark. Los duplicados que genera se resuelven en silver
>   (AUTO CDC por clave + secuencia).
> - Los borrados físicos (hard delete) no dejan rastro en ``updated_at``. El core
>   tiene un trigger que los registra en ``core.deleted_records`` (outbox), que
>   leemos por id incremental → eventos ``_op = 'DELETE'`` (incidente #5).
> - Cada corrida deja un archivo de control con conteos y sumas por tabla, que el
>   job de calidad compara contra silver (conciliación, incidentes #3 y #5).

**Lo usan:** `Makefile`, `resources/jobs.yml`, `src/jobs/extract_core.py`, `tests/test_integration.py`

### [`src/andes_credito/extract/public_data.py`](../../src/andes_credito/extract/public_data.py)  ·  132 líneas

> Datos públicos REALES de Argentina (INDEC vía datos.gob.ar y BCRA).
>
> Es la única fuente del proyecto que no está simulada: inflación, salarios, actividad económica por sector
> y tasas. Sirve para dos cosas:
>
> 1. En el lakehouse: ``silver.macro_mensual`` para cruzar la mora con la macro real (caso 8) y para que
>    Genie pueda responder "¿la mora sigue a la inflación?".
> 2. En el simulador: la actividad real de cada rubro (EMAE sectorial) y el salario real mueven el riesgo de
>    los clientes de ese rubro. Así una parte de la historia de mora la escribe la economía real, no yo.
>
> APIs públicas, sin credenciales:
> - https://apis.datos.gob.ar/series/api/series/?ids=...
> - https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/{id}?desde=...&hasta=...

**Lo usan:** `resources/jobs.yml`, `scripts/fetch_public_data.py`, `src/jobs/extract_public_data.py`, `tests/test_escenario_y_macro.py`

### [`src/andes_credito/http.py`](../../src/andes_credito/http.py)  ·  83 líneas

> Cliente HTTP con reintentos controlados.
>
> Lecciones de los incidentes #4 (buró: reintentos sin control = costo x3) y del
> 429 de la API de cobranzas: siempre timeout, backoff exponencial con jitter,
> respetar ``Retry-After`` y un tope duro de intentos.

**Lo usan:** `src/andes_credito/clients/bureau.py`, `src/andes_credito/clients/collections.py`, `src/andes_credito/extract/public_data.py`, `tests/test_http_clients.py`, `tests/test_integration.py`

### [`src/andes_credito/landing.py`](../../src/andes_credito/landing.py)  ·  98 líneas

> Escritura en la zona landing (Volume de Unity Catalog o carpeta local).
>
> En Databricks los Volumes se ven como un filesystem en ``/Volumes/...``, así que
> el mismo código escribe en local (tests, Codespaces) y en el workspace.
>
> Los montos se serializan como STRING (``"1234.50"``) para que nunca pasen por
> float en el camino (incidente #3).

**Lo usan:** `.github/workflows/plataforma.yml`, `generators/sinks.py`, `scripts/upload_landing.py`, `src/andes_credito/extract/core.py`, `src/jobs/extract_bureau.py`, `src/jobs/extract_collections.py`

### [`src/andes_credito/rules.py`](../../src/andes_credito/rules.py)  ·  90 líneas

> Reglas de negocio oficiales de AndesCrédito.
>
> Estas funciones son la "fuente de verdad" en Python de las mismas reglas que
> están en SQL (snapshot de cartera y Metric View de mora). Los tests de
> ``tests/test_rules.py`` y ``tests/test_snapshot_sql.py`` verifican que ambas
> implementaciones coinciden.

**Lo usan:** `scripts/anexo_archivos.py`, `src/sql/ops/functions.sql`, `src/sql/snapshot/portfolio_snapshot.sql`, `tests/test_sql_spark.py`

### [`src/andes_credito/runtime.py`](../../src/andes_credito/runtime.py)  ·  20 líneas

> Utilidades para que el mismo job corra en Databricks y en local.

**Lo usan:** `src/jobs/extract_bureau.py`, `src/jobs/extract_collections.py`, `src/jobs/extract_core.py`

### [`src/andes_credito/sqlfile.py`](../../src/andes_credito/sqlfile.py)  ·  95 líneas

> Ejecución de archivos .sql versionados con parámetros ``${nombre}``.
>
> Se usa para todo lo que no vive en el pipeline declarativo: snapshot de cartera,
> vistas gold, Metric View, funciones de Unity Catalog y gobierno (grants/máscaras).

**Lo usan:** `infra/postgres/neon_http_copy.py`, `scripts/anexo_archivos.py`


## Tareas de los jobs (src/jobs/)

### [`src/jobs/extract_bureau.py`](../../src/jobs/extract_bureau.py)  ·  77 líneas

> Job: informes del buró para clientes sin informe vigente → landing/bureau.
>
> Corre en Databricks (usa Spark para saber a quién consultar). Controla costo:
> caché de 180 días, tope de consultas y de pesos por corrida.

**Lo usan:** `resources/jobs.yml`

### [`src/jobs/extract_collections.py`](../../src/jobs/extract_collections.py)  ·  63 líneas

> Job: gestiones de cobranza (API REST con OAuth2 y cursor) → landing/collections.
>
> Secretos: andes-credito/cobranzas-client-id, cobranzas-client-secret, api-base-url

**Lo usan:** `Makefile`, `resources/jobs.yml`

### [`src/jobs/extract_core.py`](../../src/jobs/extract_core.py)  ·  23 líneas

> Job: extracción incremental del core (Postgres/Neon) → landing/core.
>
> Parámetros: --landing-root /Volumes/<catalogo>/raw/landing [--full]
> Secreto:    andes-credito/pg-core-dsn  (local: PG_DSN)

**Lo usan:** `Makefile`, `resources/jobs.yml`

### [`src/jobs/extract_public_data.py`](../../src/jobs/extract_public_data.py)  ·  22 líneas

> Job: series públicas REALES (INDEC + BCRA) → landing/public/series.
>
> Sin credenciales. Se trae desde 2023 para poder calcular variaciones interanuales.

**Lo usan:** `resources/jobs.yml`

### [`src/jobs/quality_checks.py`](../../src/jobs/quality_checks.py)  ·  164 líneas

> Job: controles de calidad después de cada corrida → ops.data_quality_results.
>
> Si algún control da FAIL, el job falla (y llega la notificación). Los WARN quedan
> registrados y el agente DataOps los ve con ``ops.controles_fallidos(horas)``.
>
> Controles:
> - conciliación core vs. silver (conteos y sumas en DECIMAL, tolerancia mínima)
> - conciliación de pagos: lo cobrado según el core vs. según los eventos
> - unicidad de payment_id en silver (idempotencia)
> - tasa de entregas duplicadas del procesador (informativo)
> - frescura de tablas clave contra su SLA (contratos de datos)
> - filas en _rescued_data (schema drift)
> - expectations del pipeline que fallaron (event log)
> - costo del buró del día vs. presupuesto
> - sanidad del snapshot (existe el día y la mora está en un rango creíble)

**Lo usan:** `resources/jobs.yml`, `scripts/render/databricks_evidence.py`

### [`src/jobs/run_sql.py`](../../src/jobs/run_sql.py)  ·  54 líneas

> Job: ejecuta archivos .sql versionados (con parámetros ${...}) en orden.
>
> run_sql.py --catalog andes_credito_dev --files sql/setup/00_ddl.sql sql/ops/functions.sql

**Lo usan:** `resources/jobs.yml`

### [`src/jobs/snapshot.py`](../../src/jobs/snapshot.py)  ·  58 líneas

> Job: snapshot diario de cartera (gold.portfolio_snapshot).
>
> Por defecto recalcula los últimos ``--lookback-days`` días (7): así los
> reversos que llegan tarde (incidente #2) corrigen los días afectados sin
> intervención manual. Para backfill: ``--start-date 2025-08-01``.
>
> Es idempotente: ``INSERT ... REPLACE WHERE snapshot_date BETWEEN ...``.
> Los backfills largos se procesan por mes para acotar el join fecha × cuota.

**Lo usan:** `resources/jobs.yml`


## Pipeline medallón (src/pipelines/)

### [`src/pipelines/transformations/bronze/apis.sql`](../../src/pipelines/transformations/bronze/apis.sql)  ·  63 líneas

> Bronze: lo que traen los jobs de APIs (cobranzas y buró) y los tickets.

**Lo usan:** `scripts/anexo_archivos.py`

### [`src/pipelines/transformations/bronze/core.sql`](../../src/pipelines/transformations/bronze/core.sql)  ·  80 líneas

> Bronze: cambios del core de préstamos (Postgres) que deja el job extract_core.
> Cada fila es un UPSERT o DELETE (_op). Esquema explícito = contrato
> (docs/contratos-de-datos/core.yml). Lo que no encaja va a _rescued_data.

**Lo usan:** `scripts/anexo_archivos.py`

### [`src/pipelines/transformations/bronze/payments.py`](../../src/pipelines/transformations/bronze/payments.py)  ·  88 líneas

> Bronze: eventos del procesador de pagos.
>
> Dos fuentes, una sola tabla (append flows, no UNION):
> - ``payments_files``: export histórico + modo Free Edition (Auto Loader sobre landing).
> - ``payments_eventhubs``: los webhooks en vivo que la API publica en Event Hubs,
>   leídos con el protocolo Kafka. Solo se define si ``payments_eventhubs_enabled``.
>
> Bronze guarda TODO tal cual llega, duplicados incluidos (sirven para medir la
> entrega "al menos una vez" del procesador). La idempotencia se resuelve en silver.

### [`src/pipelines/transformations/gold/gold.sql`](../../src/pipelines/transformations/gold/gold.sql)  ·  132 líneas

> Gold (dentro del pipeline): tablas de consumo que se recalculan en cada refresh.
> El snapshot diario de cartera y lo que depende de él (roll rates, cosechas,
> priorización) vive en src/sql y lo corre el job (ver README, "por qué el
> snapshot no es una materialized view").

**Lo usan:** `scripts/anexo_archivos.py`, `scripts/local_lakehouse.py`

### [`src/pipelines/transformations/silver/apis.sql`](../../src/pipelines/transformations/silver/apis.sql)  ·  38 líneas

> Silver: gestiones, buró y tickets.

**Lo usan:** `scripts/anexo_archivos.py`

### [`src/pipelines/transformations/silver/core.sql`](../../src/pipelines/transformations/silver/core.sql)  ·  74 líneas

> Silver: estado actual de cada entidad del core (SCD tipo 1) con AUTO CDC.
> AUTO CDC resuelve: duplicados del solapamiento del watermark, eventos fuera
> de orden (SEQUENCE BY) y borrados físicos (APPLY AS DELETE, incidente #5).

**Lo usan:** `scripts/anexo_archivos.py`

### [`src/pipelines/transformations/silver/macro.sql`](../../src/pipelines/transformations/silver/macro.sql)  ·  41 líneas

> Silver: macro real mensual (una fila por mes) con variaciones interanuales.
> Las series diarias del BCRA se promedian por mes. Cada descarga trae la historia completa: se queda la última.

**Lo usan:** `scripts/anexo_archivos.py`, `scripts/local_lakehouse.py`

### [`src/pipelines/transformations/silver/payments.sql`](../../src/pipelines/transformations/silver/payments.sql)  ·  47 líneas

> Silver: un registro por payment_id. IDEMPOTENTE por construcción.
> Incidente #1 (webhooks reenviados): antes se sumaban todos los eventos
> "approved" → cuotas pagadas dos veces y mora artificialmente baja. Ahora se
> agrupa por payment_id: llegue 1 o 5 veces el mismo evento, cuenta una vez.
> Incidente #2 (reverso tardío): el estado final considera payment.reversed,
> llegue cuando llegue. Como es una materialized view, un reverso que llega 3
> días después cambia el estado del pago en el próximo refresh, y el job de
> snapshot recalcula los días afectados.

**Lo usan:** `scripts/anexo_archivos.py`, `scripts/local_lakehouse.py`, `tests/test_sql_spark.py`

### [`src/pipelines/transformations/silver/promesas.py`](../../src/pipelines/transformations/silver/promesas.py)  ·  63 líneas

> Silver: promesas de pago extraídas del texto libre de las gestiones con ai_extract.
>
> Streaming → cada nota se procesa UNA vez (las AI Functions cuestan por llamada).
> Se deduplica por action_id dentro de un watermark porque bronze puede traer la
> misma gestión dos veces (solapamiento del watermark de la API).


## SQL versionado (src/sql/)

### [`src/sql/gold/casos.sql`](../../src/sql/gold/casos.sql)  ·  383 líneas

> Vistas de los CASOS de negocio (docs/casos/). Cada una responde una pregunta
> ambigua de un área, con la definición que se acordó explícita en el SQL.
> Corren en Databricks (job bootstrap) y en Spark local (scripts/casos/analizar.py).

**Lo usan:** `resources/jobs.yml`, `scripts/anexo_archivos.py`, `scripts/casos/analizar.py`

### [`src/sql/gold/views.sql`](../../src/sql/gold/views.sql)  ·  220 líneas

> Vistas gold sobre el snapshot de cartera + Metric View de mora oficial.
> Las corre el job (bootstrap y después de cada deploy). Idempotente.

**Lo usan:** `resources/jobs.yml`, `scripts/anexo_archivos.py`, `scripts/casos/analizar.py`, `tests/test_sqlfile.py`

### [`src/sql/governance/grants.sql`](../../src/sql/governance/grants.sql)  ·  31 líneas

> Permisos por grupo (los grupos se crean en la consola de cuenta).
> data_engineers      : todo
> riesgo_analistas    : gold + metric view
> cobranzas_gestores  : gold (ve teléfono/nombre por la máscara)
> directorio          : gold
> pii_readers         : ve PII sin enmascarar
> Silver tiene PII → solo data_engineers. Bronze y raw → solo data_engineers.

**Lo usan:** `resources/jobs.yml`, `scripts/anexo_archivos.py`

### [`src/sql/ops/functions.sql`](../../src/sql/ops/functions.sql)  ·  106 líneas

> Funciones de Unity Catalog. Son "herramientas" gobernadas:
> - prob_pago: regla de negocio de cobranzas (la usan vista y Genie).
> - DataOps: el Genie Agent "DataOps" las usa para diagnosticar fallas.

**Lo usan:** `resources/jobs.yml`, `scripts/anexo_archivos.py`, `src/jobs/run_sql.py`, `tests/test_sql_spark.py`

### [`src/sql/setup/00_ddl.sql`](../../src/sql/setup/00_ddl.sql)  ·  69 líneas

> Setup del catálogo ${catalog}: objetos que NO maneja el pipeline.
> Lo corre el job andes_credito_bootstrap (idempotente).
> Los esquemas raw/bronze/silver/gold/ops y el volume landing los crea el bundle.

**Lo usan:** `resources/jobs.yml`, `scripts/anexo_archivos.py`, `src/jobs/run_sql.py`

### [`src/sql/snapshot/portfolio_snapshot.sql`](../../src/sql/snapshot/portfolio_snapshot.sql)  ·  80 líneas

> Snapshot de cartera para cada día entre ${start_date} y ${end_date}.
> Estado "a la fecha de corte" = fin del día en Argentina. Se reconstruye desde
> los EVENTOS de pago (aprobado / revertido con su timestamp), no desde el estado
> actual del core: así un reverso que llega 3 días tarde corrige los días que
> afectó cuando se reprocesa la ventana (incidente #2).
> Reglas (iguales a src/andes_credito/rules.py, verificadas por tests):
> cuota pagada      : pagos aprobados y no revertidos al corte >= total de la cuota
> saldo de capital  : capital de las cuotas no pagadas
> dpd               : días desde el vencimiento impago más antiguo (0 si vence hoy o después)
> bucket            : AL_DIA, 1-30, 31-60, 61-90, 90+

**Lo usan:** `scripts/anexo_archivos.py`, `scripts/local_lakehouse.py`, `src/jobs/snapshot.py`, `tests/test_sql_spark.py`


## Genie como código (src/genie/)

### [`src/genie/cobranzas.yml`](../../src/genie/cobranzas.yml)  ·  70 líneas

> Genie Agent de Cobranzas como código: tablas de priorización, promesas y pagos por banco; instrucciones (prioridad, promesas, débitos rechazados), preguntas de ejemplo y benchmarks.

**Lo usan:** `scripts/anexo_archivos.py`

### [`src/genie/dataops.yml`](../../src/genie/dataops.yml)  ·  49 líneas

> Genie Agent de DataOps como código: controles de calidad, conciliación, tickets y frescura; instrucciones para diagnosticar fallas con causa probable y siguiente paso.

**Lo usan:** `scripts/anexo_archivos.py`

### [`src/genie/riesgo.yml`](../../src/genie/riesgo.yml)  ·  143 líneas

> Genie Agent "Riesgo" — analistas de riesgo y directorio.
> Se despliega con: python scripts/deploy_genie.py --agent riesgo --catalog <catalogo>
> {catalog} se reemplaza por el catálogo del entorno.

**Lo usan:** `scripts/anexo_archivos.py`


## Bundle de Databricks (resources/)

### [`resources/andes_credito.pipeline.yml`](../../resources/andes_credito.pipeline.yml)  ·  24 líneas

> Recurso del bundle: el pipeline medallón (serverless, triggered, Photon), carpeta de transformaciones y la configuración que lee el SQL (catálogo, landing, Event Hubs).

**Lo usan:** `scripts/anexo_archivos.py`

### [`resources/catalog.yml`](../../resources/catalog.yml)  ·  32 líneas

> Esquemas y volume. El catálogo se crea una vez a mano (lo hace scripts/plataforma/databricks_azure.py setup),
> porque en Azure necesita una managed location.

**Lo usan:** `scripts/anexo_archivos.py`

### [`resources/dashboard_alerts.yml`](../../resources/dashboard_alerts.yml)  ·  71 líneas

> Recurso del bundle: el dashboard AI/BI del directorio y 3 alertas SQL (pagos sin actualizar, costo del buró, salto de mora).

**Lo usan:** `scripts/anexo_archivos.py`

### [`resources/jobs.yml`](../../resources/jobs.yml)  ·  167 líneas

> Recurso del bundle: los 3 jobs (horario, bootstrap, reproceso del snapshot) con sus tareas, dependencias, reintentos por tarea (0 en el buró), schedule y avisos.

**Lo usan:** `scripts/anexo_archivos.py`, `scripts/diagrams/build.py`, `tests/test_project_files.py`


## Scripts (scripts/)

### [`scripts/anexo_archivos.py`](../../scripts/anexo_archivos.py)  ·  103 líneas

> Genera docs/tutorial/anexo-a-archivos.md: qué hace cada archivo del repo (desde su encabezado) y quién lo usa.

### [`scripts/build_dashboard.py`](../../scripts/build_dashboard.py)  ·  224 líneas

> Genera src/dashboards/directorio.lvdash.json (dashboard AI/BI de Directorio).
>
> Se genera con código para no escribir a mano el JSON (y para revisarlo en PRs).
> Las consultas usan nombres de tabla sin catálogo/esquema: el bundle los completa
> con dataset_catalog / dataset_schema según el entorno (dev / prod).
>
>     python scripts/build_dashboard.py

**Lo usan:** `.github/workflows/ci.yml`, `Makefile`

### [`scripts/casos/analizar.py`](../../scripts/casos/analizar.py)  ·  453 líneas

> Resuelve los 8 casos de negocio con Spark local sobre los datos simulados.
>
> 1. Arma el lakehouse local (scripts/local_lakehouse.py: silver, dim, snapshot a cada cierre, macro real).
> 2. Crea las vistas de src/sql/gold/views.sql (roll_rates, cosechas) y src/sql/gold/casos.sql.
> 3. Calcula cada caso y guarda resultados en docs/casos/resultados.json y gráficos en docs/casos/img/.
>
>     python scripts/casos/analizar.py

**Lo usan:** `src/sql/gold/casos.sql`

### [`scripts/casos/contrafactual.py`](../../scripts/casos/contrafactual.py)  ·  98 líneas

> Verdad de laboratorio: ¿cuánto aportó REALMENTE cada causa a la suba de la mora?
>
> Re-simula la empresa con la misma semilla sacando una causa por vez (o la economía real) y mide la mora oficial
> en los mismos cortes. Solo se puede hacer porque la empresa es simulada: en la vida real esto no existe, y por
> eso el análisis de los casos tiene que trabajar con evidencia indirecta. Sirve para calificar ese análisis.
>
>     python scripts/casos/contrafactual.py [--escala 0.5]

### [`scripts/casos/pegar_genie.py`](../../scripts/casos/pegar_genie.py)  ·  213 líneas

> Pega las respuestas reales de Genie (docs/casos/genie_respuestas/*.json) en cada caso de docs/casos/.
>
> Reemplaza la línea "Respuesta real de Genie: **pendiente** ..." (o una sección ya pegada, entre los
> marcadores <!-- genie:inicio --> y <!-- genie:fin -->) por la pregunta, lo que contestó Genie, el SQL que
> generó y la nota que le pusimos. Se puede correr las veces que haga falta.
>
>     python scripts/casos/pegar_genie.py

### [`scripts/dbx_watch_run.py`](../../scripts/dbx_watch_run.py)  ·  46 líneas

> Sigue una corrida de job de Databricks e imprime el estado de cada tarea hasta que termine.
>
> python scripts/dbx_watch_run.py <run_id> [--timeout 1800]

### [`scripts/deploy_genie.py`](../../scripts/deploy_genie.py)  ·  129 líneas

> Crea o actualiza los Genie Agents desde src/genie/*.yml (Genie como código).
>
>     python scripts/deploy_genie.py --catalog andes_credito_dev --warehouse-id <id> [--agent riesgo]
>     python scripts/deploy_genie.py ... --broken   # incidente #6: sin instrucciones ni metric view
>
> Idempotente: busca el agente por título y lo actualiza; si no existe, lo crea.
> Los IDs son determinísticos (hash del contenido), así el diff entre versiones es legible.
> Requiere DATABRICKS_HOST / DATABRICKS_TOKEN (o un perfil del CLI).

**Lo usan:** `.github/workflows/deploy.yml`, `.github/workflows/plataforma.yml`, `Makefile`, `generators/chaos/inc06_genie_mora.py`, `scripts/diagrams/build.py`, `scripts/genie_eval.py`

### [`scripts/diagrams/build.py`](../../scripts/diagrams/build.py)  ·  1017 líneas

> Construye todos los diagramas de docs/arquitectura.
>
> python scripts/diagrams/build.py && node scripts/render/render_excalidraw.js

**Lo usan:** `Makefile`, `scripts/render/render_excalidraw.js`

### [`scripts/diagrams/kit.py`](../../scripts/diagrams/kit.py)  ·  512 líneas

> Kit para dibujar diagramas Excalidraw desde Python.
>
> Genera elementos en formato "skeleton" de Excalidraw; ``scripts/render/render_excalidraw.js``
> los convierte con ``convertToExcalidrawElements`` (mide textos, centra etiquetas y une flechas),
> guarda el ``.excalidraw`` editable y exporta SVG + PNG.
>
> Incluye una biblioteca de íconos dibujados con primitivas (base de datos, nube, API, rayo,
> engranaje, escudo, robot, gráfico, documento, persona, banco, candado, etc.), así el diagrama
> se puede seguir editando en excalidraw.com sin depender de imágenes externas.

### [`scripts/fetch_public_data.py`](../../scripts/fetch_public_data.py)  ·  37 líneas

> Descarga las series públicas reales (INDEC + BCRA) y guarda un snapshot versionado para el simulador.
>
>     python scripts/fetch_public_data.py            # → generators/data/macro_real.json
>
> El snapshot se commitea: el simulador es reproducible y los tests no dependen de la red.
> En Databricks, el job extract_public_data trae las mismas series en vivo a landing/public/.

### [`scripts/genie_ask.py`](../../scripts/genie_ask.py)  ·  70 líneas

> Le hace preguntas a un Genie Agent y muestra la respuesta en texto, el SQL generado y las primeras filas.
>
> python scripts/genie_ask.py --catalog andes_credito_dev --agent riesgo "¿Por qué subió la mora?" ["otra"...]
> (--json guarda todo en docs/casos/genie_respuestas/<agente>.json)

**Lo usan:** `.github/workflows/plataforma.yml`, `scripts/casos/pegar_genie.py`

### [`scripts/genie_eval.py`](../../scripts/genie_eval.py)  ·  104 líneas

> Evalúa los Genie Agents contra sus preguntas de evaluación (benchmarks).
>
> Para cada benchmark de src/genie/<agente>.yml:
> 1. Ejecuta el SQL esperado en el warehouse → respuesta correcta.
> 2. Le hace la pregunta a Genie (Conversation API) → SQL generado y resultado.
> 3. Compara la primera celda (numérica con tolerancia 0,5 % relativa, texto exacto).
> Guarda todo en <catalogo>.ops.genie_eval_results y sale con código 1 si algo falla
> (sirve como test en CI antes de promover un cambio de instrucciones a prod).
>
>     python scripts/genie_eval.py --catalog andes_credito_dev --warehouse-id <id> --agent riesgo

**Lo usan:** `.github/workflows/deploy.yml`, `.github/workflows/plataforma.yml`, `Makefile`, `generators/chaos/inc06_genie_mora.py`, `scripts/diagrams/build.py`, `src/sql/setup/00_ddl.sql`

### [`scripts/local_lakehouse.py`](../../scripts/local_lakehouse.py)  ·  271 líneas

> Vista previa local del lakehouse: corre el SQL REAL del repo con Spark sobre los datos simulados.
>
> No reemplaza al pipeline de Databricks: sirve para validar la lógica (y la historia que cuentan
> los datos) antes de gastar un solo DBU. Lee lo mismo que leería bronze (landing/), arma silver
> con la misma semántica (último estado por clave, sin borrados), y ejecuta exactamente:
>
> - src/pipelines/transformations/silver/payments.sql   (pagos idempotentes)
> - src/pipelines/transformations/gold/gold.sql          (dim_prestamos)
> - src/sql/snapshot/portfolio_snapshot.sql              (snapshot a cada cierre de mes)
>
>     python scripts/local_lakehouse.py --landing data/landing --events data/eventhub_local

**Lo usan:** `Makefile`, `scripts/casos/analizar.py`

### [`scripts/plataforma/capturas.py`](../../scripts/plataforma/capturas.py)  ·  179 líneas

> Capturas de la plataforma desplegada en Azure → docs/capturas/azure/.
>
> 1. Interfaz web de Azure Databricks (Playwright logueado con el usuario temporal): jobs, corrida, grafo del pipeline,
>    dashboard publicado, catálogo y linaje, Genie respondiendo en vivo.
> 2. Evidencia desde la API (mismo generador que Free Edition): jobs, expectations, calidad, benchmarks de Genie.
> 3. Recursos de Azure del resource group (desde ARM: el portal de Azure exige MFA y no se puede automatizar).
>
> Requiere: DATABRICKS_HOST (+ azure-cli auth), DATABRICKS_WAREHOUSE_ID, CAP_USER/CAP_PASS (databricks_azure.py), RG.

**Lo usan:** `.github/workflows/plataforma.yml`, `scripts/render/databricks_ui.js`

### [`scripts/plataforma/databricks_azure.py`](../../scripts/plataforma/databricks_azure.py)  ·  309 líneas

> Prepara (o limpia) el workspace de Azure Databricks para AndesCrédito. Idempotente.
>
>     python scripts/plataforma/databricks_azure.py setup        # warehouse, storage, catálogo, secretos, grupos, usuario demo
>     python scripts/plataforma/databricks_azure.py demo-user    # (re)crea el usuario de capturas y deja la clave en $CAP_PASS
>     python scripts/plataforma/databricks_azure.py teardown     # borra el usuario de capturas de Entra ID
>
> Autenticación: DATABRICKS_HOST + DATABRICKS_AUTH_TYPE=azure-cli (la sesión de `az login` / OIDC de GitHub).
> Lee las salidas de Terraform (infra/terraform/tf.sh: STORAGE_ACCOUNT, ACCESS_CONNECTOR_ID, KEY_VAULT) del entorno.
>
> Por qué cada cosa:
> - Storage credential + external location: en Azure, Unity Catalog guarda las tablas en NUESTRO storage (ADLS Gen2)
>   y accede con la identidad del Access Connector, sin claves.
> - Secret scope respaldado por Databricks con los valores de Key Vault: un scope respaldado por Key Vault solo se puede
>   crear con un token de usuario, no con el service principal de CI. Key Vault sigue siendo la fuente de verdad.
> - Usuario de capturas: la interfaz web pide login; el service principal no puede loguearse. Se crea un usuario de
>   Entra ID con clave aleatoria que nunca sale del job, se usa para las capturas y se borra con `down`.

**Lo usan:** `.github/workflows/plataforma.yml`, `resources/catalog.yml`, `scripts/plataforma/capturas.py`

### [`scripts/plataforma/diagnostico.py`](../../scripts/plataforma/diagnostico.py)  ·  64 líneas

> Diagnóstico de la última corrida en Databricks: imprime en el log de GitHub los errores reales.
>
> Cuando una tarea de tipo pipeline falla, el job solo dice "mirá el pipeline". Este script va a buscar:
> - las tareas fallidas de la última corrida de cada job (con su mensaje de error y salida);
> - los eventos de nivel ERROR / WARN del pipeline (event log): ahí está el error de cada tabla.
>
>     python scripts/plataforma/diagnostico.py

**Lo usan:** `.github/workflows/plataforma.yml`

### [`scripts/render/databricks_evidence.py`](../../scripts/render/databricks_evidence.py)  ·  424 líneas

> Páginas de evidencia del despliegue en Databricks, armadas con datos reales de la API.
>
> No son capturas de la interfaz web (esa pide login con usuario y contraseña): son los mismos datos
> que muestra la UI, leídos con el SDK y con SQL sobre el workspace, y dibujados en HTML.
>
>     python scripts/render/databricks_evidence.py --refresh   # vuelve a leer la API
>     node scripts/render/screenshot.js docs/capturas/databricks/html/*.html
>
> Entradas (en data/, fuera del repo): evidence_jobs.json, evidence_sql.json, evidence_counts.json,
> evidence_eval.json. Salidas: docs/capturas/databricks/html/2X-*.html

**Lo usan:** `scripts/plataforma/capturas.py`

### [`scripts/render/databricks_ui.js`](../../scripts/render/databricks_ui.js)  ·  247 líneas

> Capturas de la INTERFAZ WEB de Azure Databricks con Playwright, logueado con el usuario temporal de Entra ID.
> DBX_HOST=https://adb-....azuredatabricks.net CAP_USER=... CAP_PASS=... \
> node scripts/render/databricks_ui.js targets.json docs/capturas/azure
> targets.json: [{ "name": "30-jobs", "path": "/jobs", "wait": 8000, "genie": "¿Cuál es la mora?" }, ...]
> La clave llega por variable de entorno (enmascarada en GitHub Actions) y nunca se escribe en disco.

**Lo usan:** `scripts/anexo_archivos.py`, `scripts/plataforma/capturas.py`

### [`scripts/render/guia_visual.py`](../../scripts/render/guia_visual.py)  ·  181 líneas

> Guía visual paso a paso para levantar AndesCrédito: una imagen por paso → docs/capturas/guia/.
>
> Fuentes:
> - Salidas REALES: la consola de Azure (bootstrap OIDC), la corrida de GitHub Actions (pasos y tiempos, leídos de
>   la API de GitHub) y Terraform (extracto del log). Se guardan en data/guia/ y se dibujan como ventanas.
> - ILUSTRACIONES (marcadas como tales): pantallas que piden login personal (GitHub Settings, consola de cuenta de
>   Databricks). Muestran dónde hacer clic; no son capturas.
>
>     python scripts/render/guia_visual.py && node scripts/render/screenshot.js docs/capturas/guia/html/*.html

### [`scripts/render/render_excalidraw.js`](../../scripts/render/render_excalidraw.js)  ·  56 líneas

> Convierte los "skeleton" generados por scripts/diagrams/build.py en diagramas Excalidraw
> reales (editables) y los exporta a SVG y PNG con la librería oficial dentro de Chromium.
> node scripts/render/render_excalidraw.js            # todos
> node scripts/render/render_excalidraw.js 03-medallion

**Lo usan:** `Makefile`, `scripts/anexo_archivos.py`, `scripts/diagrams/build.py`, `scripts/diagrams/kit.py`

### [`scripts/render/screenshot.js`](../../scripts/render/screenshot.js)  ·  22 líneas

> Captura páginas (HTML locales o URLs) a PNG.
> node scripts/render/screenshot.js docs/capturas/html/*.html
> node scripts/render/screenshot.js http://localhost:8000/docs=docs/capturas/api-swagger.png

**Lo usan:** `scripts/anexo_archivos.py`, `scripts/plataforma/capturas.py`, `scripts/render/databricks_evidence.py`, `scripts/render/guia_visual.py`, `scripts/render/terminal.py`

### [`scripts/render/terminal.py`](../../scripts/render/terminal.py)  ·  78 líneas

> Corre comandos REALES y guarda su salida como una ventana de terminal (HTML) para capturar con Playwright.
>
>     python scripts/render/terminal.py <nombre> "<titulo>" -- "<comando 1>" ["<comando 2>" ...]
>
> Genera docs/capturas/html/<nombre>.html; scripts/render/screenshot.js lo convierte en PNG.

### [`scripts/ticket.py`](../../scripts/ticket.py)  ·  60 líneas

> Abre / actualiza / cierra tickets de negocio (llegan a ops.tickets vía el pipeline).
>
> python scripts/ticket.py open --area Directorio --priority ALTA --title "..." --description "..." [--incident 6]
> python scripts/ticket.py close TCK-... --resolution "..."

**Lo usan:** `src/pipelines/transformations/bronze/apis.sql`

### [`scripts/upload_landing.py`](../../scripts/upload_landing.py)  ·  46 líneas

> Sube archivos de landing (locales) al Volume de Unity Catalog con el SDK de Databricks.
>
> Para Free Edition o cuando una fuente no es accesible desde Databricks (la API de la empresa corre afuera):
> la ingesta se hace donde está la fuente y los archivos se dejan en el Volume, como haría un proveedor externo.
>
>     python scripts/upload_landing.py --catalog andes_credito_dev payments collections

**Lo usan:** `.github/workflows/plataforma.yml`, `src/jobs/extract_collections.py`


## Tests (tests/)

### [`tests/conftest.py`](../../tests/conftest.py)  ·  35 líneas

> Fixtures compartidas de pytest: sesión de Spark local, conexión a Postgres de prueba (TEST_PG_DSN) y datos chicos de ejemplo.

**Lo usan:** `scripts/anexo_archivos.py`

### [`tests/test_escenario_y_macro.py`](../../tests/test_escenario_y_macro.py)  ·  63 líneas

> Tests del escenario sellado (sello SHA-256, revelado que verifica el sello) y del multiplicador macro (rezago, suavizado, límites).

**Lo usan:** `scripts/anexo_archivos.py`

### [`tests/test_http_clients.py`](../../tests/test_http_clients.py)  ·  119 líneas

> Tests de los clientes HTTP: backoff con Retry-After, tope de intentos, OAuth que se renueva, cursor, detección del cambio de paginación, presupuesto del buró.

**Lo usan:** `scripts/anexo_archivos.py`

### [`tests/test_integration.py`](../../tests/test_integration.py)  ·  186 líneas

> Integración con Postgres real: simulador → core → API → extractores.
>
> Necesita un Postgres (local o el service de CI). Usa la base ``andes_test``.

### [`tests/test_model.py`](../../tests/test_model.py)  ·  43 líneas

> Tests del modelo del simulador: cronograma francés (cuotas = capital + intereses), determinismo con la misma semilla, rangos de montos y plazos.

**Lo usan:** `scripts/anexo_archivos.py`

### [`tests/test_project_files.py`](../../tests/test_project_files.py)  ·  107 líneas

> Validaciones estáticas del bundle, dashboard y Genie (corren en CI sin workspace).

### [`tests/test_rules.py`](../../tests/test_rules.py)  ·  47 líneas

> Tests de las reglas de negocio: buckets de mora, días de atraso, mora por saldo vs. por cantidad y prohibición de float en montos.

**Lo usan:** `scripts/anexo_archivos.py`, `src/andes_credito/rules.py`

### [`tests/test_sql_spark.py`](../../tests/test_sql_spark.py)  ·  131 líneas

> Tests de la lógica SQL con Spark local.
>
> Ejecutan EXACTAMENTE el SQL versionado del repo (pipeline de pagos, snapshot de
> cartera y función de probabilidad) sobre datos chicos armados a mano, y
> comparan contra las reglas de ``andes_credito.rules``.

**Lo usan:** `scripts/diagrams/build.py`

### [`tests/test_sqlfile.py`](../../tests/test_sqlfile.py)  ·  47 líneas

> Tests del renderizador de SQL versionado: reemplazo de ${variables} y separación de sentencias.

**Lo usan:** `scripts/anexo_archivos.py`

