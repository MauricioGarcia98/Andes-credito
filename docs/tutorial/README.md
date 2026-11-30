# Tutorial: construir AndesCrédito desde cero

Este tutorial explica **cómo se construye el proyecto**, pieza por pieza, como si lo fueras programando vos.
No es la guía para *levantarlo* (eso está en [guia-paso-a-paso.md](../guia-paso-a-paso.md)): acá se explica
**qué escribir, por qué así y qué tenés que ver** en cada etapa.

Cada capítulo tiene la misma estructura:

1. **Qué vas a construir** y qué problema resuelve.
2. **Decisiones técnicas** (qué opciones había, cuál se eligió y por qué).
3. **El código importante** (extractos reales del repo, con la ruta del archivo).
4. **Cómo probarlo** (comandos exactos).
5. **Qué tenés que ver** (capturas reales).
6. **Errores típicos** que aparecieron de verdad y cómo se resolvieron.
7. **Para entrevistas**: cómo contarlo en 30 segundos.

> Las decisiones técnicas en profundidad (con alternativas descartadas y qué cambiaría si el volumen fuera
> 10 veces mayor) están en [decisiones-tecnicas.md](../decisiones-tecnicas.md).

## Capítulos

| # | Capítulo | Lo que aprendés |
|---|---|---|
| 00 | [Preparar el entorno](00-entorno.md) | Codespaces, uv, Make, Docker, variables de entorno |
| 01 | [El problema y el diseño](01-problema-y-diseno.md) | Cómo pasar de "una fintech con mora que sube" a una arquitectura |
| 02 | [Simular la empresa](02-simular-la-empresa.md) | Postgres del core, generador con economía real, escenario sellado, tiempo real |
| 03 | [La API de la empresa](03-api.md) | FastAPI, OAuth2, paginación por cursor, webhooks firmados, Event Hubs, caos |
| 04 | [Extraer los datos](04-extraccion.md) | Watermark con solapamiento, outbox de borrados, reintentos, presupuesto del buró |
| 05 | [El lakehouse medallón](05-medallon.md) | Bronze / silver / gold con Lakeflow, AUTO CDC, expectations, Kafka |
| 06 | [Snapshot y métricas](06-snapshot-y-metricas.md) | Snapshot diario idempotente, Metric View, casos de negocio, dashboard |
| 07 | [Calidad e incidentes](07-calidad-e-incidentes.md) | Conciliación, frescura, presupuesto, 6 incidentes provocados, postmortems |
| 08 | [Gobierno y seguridad](08-gobierno.md) | Unity Catalog, grupos, máscaras de PII, linaje, Key Vault |
| 09 | [Genie como código](09-genie.md) | Agentes en YAML, Metric View, evaluación automática, preguntas ambiguas |
| 10 | [Bundles y orquestación](10-bundles-y-jobs.md) | Declarative Automation Bundles, jobs serverless, targets dev/prod |
| 11 | [Azure con Terraform](11-terraform-azure.md) | Cada recurso y por qué, dos pasadas, estado remoto, OIDC sin contraseñas |
| 12 | [CI/CD y GitOps](12-cicd-y-gitops.md) | Tests, deploy, up/down con un botón, `infra/estado.yml` |
| 13 | [Capturas automáticas](13-capturas.md) | Playwright, login de Entra ID con verificación en dos pasos (TOTP) |
| 14 | [Costos, operación y cierre](14-costos-y-cierre.md) | Cuánto cuesta, qué mirar cada día, checklist final, ejercicios |
| A | [Anexo A: qué hace cada archivo](anexo-a-archivos.md) | Los 111 archivos de código, SQL, YAML y Terraform, con su propósito y quién los usa |
| 15 | **[Levantar todo desde cero (detallado)](15-levantar-desde-cero.md)** | Cuentas, identidad OIDC, GitHub, primer `up`, activar Databricks, recorrer, `down`, errores por paso |

## Mapa del repo (dónde está cada cosa)

```
generators/            ← la "empresa" simulada (core, pagos, cobranzas, caos)
source_apis/           ← API de la empresa (FastAPI): cobranzas, buró, webhooks de pagos
infra/postgres/        ← esquema del core (Postgres en Neon)
infra/terraform/       ← toda la infraestructura de Azure
infra/neon/            ← crear/borrar el proyecto de Neon por API
src/andes_credito/     ← librería de ingesta (se empaqueta como wheel)
src/jobs/              ← tareas de los jobs de Databricks
src/pipelines/         ← pipeline medallón (bronze, silver, gold) en SQL y Python
src/sql/               ← DDL, snapshot, vistas gold, Metric View, permisos
src/genie/             ← los 3 asistentes de Genie como código (YAML)
resources/             ← definición del bundle: jobs, pipeline, dashboard, alertas
.github/workflows/     ← CI, deploy y la plataforma up/down
scripts/               ← utilidades: deploy de Genie, evaluación, capturas, diagramas
tests/                 ← tests unitarios, SQL con Spark local e integración con Postgres
docs/                  ← documentación, capturas, postmortems, runbooks, contratos de datos
```

## Orden recomendado

Si querés **entender**: leé los capítulos en orden (cada uno usa lo anterior).
Si querés **preparar una entrevista**: 01 → 05 → 06 → 09 → 11 → [decisiones-tecnicas.md](../decisiones-tecnicas.md).
Si querés **rehacerlo en tu cuenta**: [15 · Levantar todo desde cero](15-levantar-desde-cero.md) (clic por clic).
