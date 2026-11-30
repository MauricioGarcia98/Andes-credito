# Capturas

Todas salen de comandos **reales** corridos sobre este repo (simulador + Postgres + API local + Spark local).
Se regeneran con `scripts/render/terminal.py` y `scripts/render/screenshot.js` (Playwright).

## Databricks (workspace Free Edition, catálogo `andes_credito_dev`)

La interfaz web de Databricks pide login con usuario y contraseña, así que estas páginas se arman con los
**datos reales que devuelve la API** (SDK + SQL warehouse): `scripts/render/databricks_evidence.py --refresh`.

| # | Captura | Qué muestra |
|---|---|---|
| 20 | ![](databricks/20-databricks-jobs.png) | Bootstrap (19,6 min) y corrida horaria (4 min) en verde, con la línea de tiempo de cada tarea |
| 21 | ![](databricks/21-pipeline.png) | 30 tablas del pipeline con sus filas y las expectations; en `payment_promises` se ve el error de la 1ª corrida (17.213) y el arreglo (1) |
| 22 | ![](databricks/22-calidad.png) | 38/38 controles de calidad en OK: conciliación exacta con el core, unicidad, frescura, schema drift |
| 23 | ![](databricks/23-genie-incidente6.png) | **Incidente 6 en vivo**: Genie sin definiciones dice 5,82 %, con la Metric View dice 9,2 % |
| 24 | ![](databricks/24-genie-ambiguas.png) | Las preguntas ambiguas, lo que contestó Genie y la nota de cada una |
| 25 | ![](databricks/25-resultados.png) | KPIs de la cartera y los 10 benchmarks de Genie en OK |

## Local

| # | Captura | Qué muestra |
|---|---|---|
| 01 | ![](01-seed.png) | El simulador genera 16 meses: 44.185 préstamos, 490.266 cuotas, 241.125 eventos de pago y 119.958 gestiones en ~17 s |
| 02 | ![](02-live.png) | Un tick de la empresa en vivo: débitos, pagos, reversos y duplicados enviados como webhooks firmados |
| 03 | ![](03-extract-core.png) | Extracción incremental del core: la segunda corrida solo trae el solapamiento |
| 04 | ![](04-extract-collections.png) | API de cobranzas: OAuth2 + cursor, leídas == `X-Total-Count` |
| 05 | ![](05-api.png) | La API: token, paginación con `X-Total-Count`, costo del buró en `X-Query-Cost`, firma HMAC rechazada |
| 05b | ![](05b-api-swagger.png) | Swagger de la API (FastAPI) |
| 06 | ![](06-chaos-paginacion.png) | **Caos**: la API cambia la paginación → `IncompleteExtraction` (informó 119.958, se leyeron 500) y el watermark no avanza |
| 07 | ![](07-chaos-hard-delete.png) | **Caos #5**: el core borra 5 préstamos → el outbox emite los DELETE (préstamos + cuotas) y llega el ticket |
| 08 | ![](08-chaos-double.png) | **Caos #3**: la misma suma en float vs. Decimal vs. el core |
| 09 | ![](09-rate-limit.png) | **Caos**: rate limit 20 req/min y token de 60 s → el cliente respeta `Retry-After` y renueva el token (y un bug que esta captura destapó, ver abajo) |
| 10 | ![](10-tests.png) | `ruff` + 52 tests en verde (unitarios, SQL con Spark local, integración con Postgres) |
| 11 | ![](11-analisis-local.png) | **Análisis local con Spark** corriendo el SQL real del pipeline: la mora pasa de 5,3 % (jul) a 9,6 % (hoy); cosechas v2 peores al mismo MOB; rechazos por error del banco desde septiembre; gastronomía con la mora más alta |

### Un bug real que encontró una captura

La primera versión de la captura 09 mostraba **un pedido de token por cada request**: el cliente renovaba el
token "60 s antes de que venza", y con tokens de 60 s eso es siempre. Se corrigió (margen = mín(60 s, 20 % del
TTL)) y quedó el test `test_token_corto_no_se_pide_en_cada_request`. En la captura actual: 2 tokens en 80 s.

### Capturas de la interfaz que conviene sacar a mano (necesitan login)

- Dashboard "AndesCrédito · Cartera y mora" (publicarlo primero)
- Grafo del pipeline (bronze → silver → gold)
- Lista de corridas del job `andes_credito_hourly`
- Una conversación de Genie Riesgo con el SQL desplegado
- Linaje en Unity Catalog de `gold.mv_cartera`
