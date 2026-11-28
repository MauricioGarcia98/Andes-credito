# Capturas

Todas salen de comandos **reales** corridos sobre este repo (simulador + Postgres + API local + Spark local).
Se regeneran con `scripts/render/terminal.py` y `scripts/render/screenshot.js` (Playwright).

> Todavía no hay capturas de Databricks (pipeline, Genie, dashboard): se agregan cuando el bundle esté
> desplegado en el workspace. Ver "Capturas pendientes" abajo.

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

### Capturas pendientes (cuando esté el workspace)

- Pipeline en Databricks (grafo bronze → silver → gold con expectations)
- Job `andes_credito_hourly` (corrida en verde y una en rojo durante un incidente)
- Dashboard "AndesCrédito · Cartera y mora" publicado
- Genie Riesgo respondiendo "¿cuál es la mora?" con el SQL generado (antes y después del incidente #6)
- Genie DataOps respondiendo "¿qué falló anoche?"
- `ops.data_quality_results` con un FAIL de conciliación
- Linaje en Unity Catalog de `gold.mv_cartera`
