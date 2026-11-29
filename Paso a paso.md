# Paso a paso

Comandos exactos, en orden. Cada bloque dice **dónde** se corre.
Tiempo total estimado: 2-3 horas la primera vez (sin contar la grabación).

> Antes de activar el trial de Azure Databricks, hacé los pasos 1 a 3 (todo local y gratis).
> Los nombres de features de Databricks cambian seguido: si algo no aparece, buscalo en la doc de tu workspace.

---

## 0. Cuentas que necesitás

| Cuenta | Para qué | Costo |
|---|---|---|
| GitHub (con Codespaces) | repo, CI/CD, entorno de trabajo | gratis |
| Neon | Postgres del core | gratis (plan free) |
| Azure (pay-as-you-go con alerta de presupuesto) | Event Hubs, App Service, Key Vault, Databricks | ~USD 1-3/día con todo prendido |
| Azure Databricks (trial Premium 14 días) | lakehouse, Unity Catalog, Genie | DBUs gratis durante el trial |

---

## 1. Entorno de trabajo (Codespaces)

```bash
# En GitHub: Code → Codespaces → Create codespace on main (usa .devcontainer/)
make install                         # si no lo corrió el devcontainer
cp .env.example .env
set -a && . ./.env && set +a         # repetilo en cada terminal nueva
```

## 2. Probar todo en local

```bash
docker compose up -d postgres
make seed                            # ~35.000 préstamos activos, 16 meses (SIM_SCALE=0.1 para ir rápido)
make api &                           # http://localhost:8000/docs
make live                            # Ctrl+C para cortar
make extract                         # extractores → ./data/landing
make test                            # todo en verde antes de seguir
```

Chequeos rápidos:
```bash
curl -s localhost:8000/health
curl -s localhost:8000/buro/v1/informes/30123456 -H "X-API-Key: dev-bureau-key"
psql "$PG_DSN" -c "SELECT status, count(*) FROM core.loans GROUP BY 1"
```

### 2b. Escenario ciego (los casos de negocio)

```bash
python scripts/fetch_public_data.py              # actualiza los datos reales (INDEC + BCRA)
python -m generators.seed --reset --escenario ciego   # sortea y sella qué le pasó a la empresa
python src/jobs/extract_core.py --landing-root data/landing
python src/jobs/extract_collections.py --landing-root data/landing
python scripts/casos/analizar.py                 # vistas gold.caso_* con Spark local → docs/casos/
# analizar y commitear conclusiones ANTES de:
python -m generators.escenario revelar
python scripts/casos/contrafactual.py            # cuánto aportó realmente cada causa
```

## 3. Core en Neon

1. En console.neon.tech: **New project** → nombre `andes-credito`, región más cercana (AWS São Paulo).
2. Copiá la connection string (con `?sslmode=require`) y ponela en `.env` como `PG_DSN`.
3. Cargá la historia en Neon:
   ```bash
   set -a && . ./.env && set +a
   python -m generators.run_all seed --reset
   ```

## 4. Azure (Event Hubs, App Service, Key Vault, Databricks, presupuesto)

```bash
az login
export PG_DSN="postgresql://...neon.tech/neondb?sslmode=require"
export BUDGET_EMAIL="tu-mail"
bash infra/terraform/tf.sh apply     # Terraform: crea todo Azure e imprime API_URL, DATABRICKS_HOST, etc.
export APP=app-andescredito-xxxxx    # el nombre que imprimió
bash infra/azure/deploy_api.sh
curl https://$APP.azurewebsites.net/health
```

Actualizá `.env`: `API_URL`, `WEBHOOK_SECRET`, `ADMIN_TOKEN`, `COBRANZAS_CLIENT_SECRET`, `BUREAU_API_KEY`,
`DATABRICKS_HOST`, `EVENTHUB_NAME=pagos`, `PAYMENTS_SINK=webhook`.

## 5. Databricks: catálogos, grupos y secretos

1. **CLI**:
   ```bash
   databricks auth login --host "$DATABRICKS_HOST"
   databricks current-user me
   ```
2. **SQL warehouse**: en el workspace, SQL Warehouses → el serverless "Starter" → copiá el ID a `.env`
   (`DATABRICKS_WAREHOUSE_ID`).
3. **Catálogos** (SQL editor):
   ```sql
   CREATE CATALOG IF NOT EXISTS andes_credito_dev;
   CREATE CATALOG IF NOT EXISTS andes_credito_prod;
   ```
   Si pide managed location, usá la del metastore por defecto o creá una external location sobre ADLS.
4. **Grupos** (Settings → Identity and access → Groups): `data_engineers`, `riesgo_analistas`,
   `cobranzas_gestores`, `directorio`, `pii_readers`. Agregate a `data_engineers` y a `pii_readers`
   (el job del buró corre con tu identidad en dev y necesita leer los DNI sin máscara; en prod, el service principal).
5. **Secret scope respaldado por Key Vault**: abrí `https://<workspace>#secrets/createScope`
   - Scope name: `andes-credito` · DNS name y Resource ID del Key Vault que creó Terraform (`terraform -chdir=infra/terraform output`).
   - Verificá: `databricks secrets list-secrets andes-credito` → `pg-core-dsn`, `api-base-url`,
     `cobranzas-client-id`, `cobranzas-client-secret`, `bureau-api-key`, `eventhub-connection-string`.

## 6. Deploy del bundle a dev

```bash
export BUNDLE_VAR_warehouse_id=$DATABRICKS_WAREHOUSE_ID
databricks bundle validate -t dev
databricks bundle deploy -t dev
databricks bundle run andes_credito_bootstrap -t dev     # DDL → carga completa → pipeline → backfill → vistas → permisos
```

Para leer pagos en vivo desde Event Hubs en dev:
```bash
databricks bundle deploy -t dev --var payments_eventhubs_enabled=true --var eventhubs_namespace=<EVENTHUBS_NAMESPACE>
```

La empresa en vivo, contra Azure:
```bash
python -m generators.run_all live --interval 300      # webhooks → API → Event Hubs
databricks bundle run andes_credito_hourly -t dev       # o despausá el schedule
```

Comprobaciones (SQL editor):
```sql
SELECT * FROM andes_credito_dev.ops.conciliacion_core;
SELECT MEASURE(`Mora`) FROM andes_credito_dev.gold.mv_cartera
WHERE `Fecha de corte` = (SELECT max(snapshot_date) FROM andes_credito_dev.gold.portfolio_snapshot);
SELECT * FROM andes_credito_dev.ops.data_quality_results ORDER BY run_ts DESC LIMIT 30;
```

## 7. Genie Agents

```bash
python scripts/deploy_genie.py --catalog andes_credito_dev --warehouse-id $DATABRICKS_WAREHOUSE_ID
python scripts/genie_eval.py  --catalog andes_credito_dev --warehouse-id $DATABRICKS_WAREHOUSE_ID
```
En la UI del agente DataOps, agregá las funciones `andes_credito_dev.ops.*` como *trusted assets* si tu
workspace lo permite (así Genie las llama como herramientas).

## 8. Dashboard

El bundle ya lo desplegó ("AndesCrédito · Cartera y mora"). Abrilo, revisá y **Publish**. Opcional: vincular
el Genie Agent de Riesgo ("Ask Genie").

## 9. Incidentes (uno por vez, grabando)

Ciclo para cada uno: script → corrida horaria → ticket en `ops.tickets` → investigar con Genie DataOps →
reproducir en dev → (el fix ya está en el repo: mostralo y mostrá el test) → reproceso → postmortem.

```bash
python -m generators.chaos.inc01_webhooks_duplicados --rate 0.4     # después: --revert
python -m generators.chaos.inc02_reverso_tardio --n 60
python -m generators.chaos.inc03_montos_double
python -m generators.chaos.inc04_buro_timeouts --rate 0.6           # después: --revert
python -m generators.chaos.inc05_hard_delete --n 15                 # --no-outbox = core viejo
python -m generators.chaos.inc06_genie_mora --catalog andes_credito_dev --warehouse-id $DATABRICKS_WAREHOUSE_ID
python -m generators.chaos.bonus_api_paginacion                     # después: --revert
python -m generators.chaos.bonus_rate_limit_token                   # después: --revert
```

Después de cada uno:
```bash
databricks bundle run andes_credito_hourly -t dev
databricks bundle run andes_credito_reprocess_snapshot -t dev --params start_date=2026-11-01,end_date=2026-11-28
python scripts/ticket.py close TCK-XXXX --resolution "Ver docs/postmortems/0N-....md"
```

## 10. CI/CD y prod

1. Service principal en Databricks (Settings → Identity → Service principals) con secreto OAuth;
   dale `USE CATALOG`/`ALL PRIVILEGES` en `andes_credito_prod` y agregalo a `data_engineers`.
2. En GitHub → Settings:
   - Variables: `DATABRICKS_HOST`, `DATABRICKS_WAREHOUSE_ID`, `EVENTHUBS_NAMESPACE`.
   - Secrets: `DATABRICKS_CLIENT_ID`, `DATABRICKS_CLIENT_SECRET`.
   - Environments: `dev` y `prod` (en `prod`, *required reviewers* = vos).
3. PR → `ci.yml` (lint, tests, validate). Merge a main → `deploy.yml` despliega dev.
4. Actions → deploy → Run workflow → `prod` → aprobar → deploy + Genie + **evaluación de Genie** (bloquea si falla).
5. Primera vez en prod: `databricks bundle run andes_credito_bootstrap -t prod`.

## 11. Variante Databricks Free Edition (la que está desplegada)

Así se desplegó el 28/11/2026, sin Azure y sin costo. Diferencias con la versión completa:

| Tema | En Free Edition |
|---|---|
| Core | Neon. Si tu red bloquea el 5432, cargalo por HTTPS: `PG_DSN=<local> NEON_DSN=<neon> python infra/postgres/neon_http_copy.py` |
| Pagos | sin Event Hubs: archivos al Volume. `python scripts/upload_landing.py --catalog andes_credito_dev payments collections` (parte los JSONL en ~8 MB) |
| Secretos | secret scope común: `databricks secrets create-scope andes-credito` y `put-secret` para `pg-core-dsn` (los de la API quedan sin cargar: los extractores de buró y cobranzas avisan y salen sin fallar) |
| Grupos y GRANT | los grupos del workspace no son principales de Unity Catalog: los `GRANT` corren *best-effort* y las máscaras de PII usan `is_member()` |
| Target dev | `presets` (pipeline en development, schedules en pausa) en vez de `mode: development`, para que los esquemas se llamen `bronze`/`silver`/`gold` y no `dev_<usuario>_bronze` |

```bash
export BUNDLE_VAR_warehouse_id=<id del warehouse>
databricks bundle deploy -t dev
databricks bundle run andes_credito_bootstrap -t dev      # ~20 min la primera vez
python scripts/dbx_watch_run.py <run_id>                   # muestra el error de la tarea que falle
databricks bundle run andes_credito_hourly -t dev          # ~4 min
python scripts/deploy_genie.py --catalog andes_credito_dev --warehouse-id $BUNDLE_VAR_warehouse_id
python scripts/genie_eval.py  --catalog andes_credito_dev --warehouse-id $BUNDLE_VAR_warehouse_id   # 10/10
python scripts/genie_ask.py   --catalog andes_credito_dev --agent riesgo --json "¿Cuál es la mora?"
python scripts/casos/pegar_genie.py                         # pega las respuestas en docs/casos/
python scripts/render/databricks_evidence.py --refresh && node scripts/render/screenshot.js docs/capturas/databricks/html/*.html
```

Errores que aparecieron en la primera corrida y cómo quedaron resueltos (ya están en el repo):
`__file__` no existe en serverless (se usa `sys.argv[0]`); `SystemExit(0)` marca la tarea como fallida (se usa
`return`); `ai_extract` 2.1 devuelve `{campo: {value: ...}}` (se parsean las dos formas); el upload de un archivo de
30 MB por el SDK se cortaba (se parte en 8 MB).

## 12. Apagar todo

```bash
# Ctrl+C en generators.live
databricks bundle destroy -t dev
bash infra/terraform/tf.sh destroy   # Terraform borra todo Azure y el storage del estado
```
El repo queda como evidencia (código, tests, postmortems, capturas en `docs/`).
