# Accesos necesarios

Qué cuentas y permisos hacen falta para pasar de "funciona en local" a "funciona en la nube", para qué sirve cada
uno, cómo darlo **sin pegar secretos en el chat** y cuánto cuesta.

> Regla general: los tokens y contraseñas **nunca** van en el chat ni en el repo. Para los que yo (Claude) necesito
> usar, abro un formulario seguro: el valor queda guardado en el entorno de la sesión y yo nunca lo veo. Los que usan
> los jobs van a Azure Key Vault (lo crea Terraform, `infra/terraform/`) o a los secrets de GitHub.

## Resumen

| # | Acceso | ¿Obligatorio? | Quién lo hace | Costo | Para qué |
|---|---|---|---|---|---|
| 1 | Workspace de Databricks + token | **Sí** | vos creás el workspace; el token va por el formulario seguro | trial 14 días gratis (o Free Edition) | desplegar y probar pipeline, jobs, dashboard, Genie |
| 2 | ID del SQL warehouse | **Sí** | vos me pasás el ID (no es secreto) | incluido | dashboard, alertas, Genie, evaluación |
| 3 | Grupos en Databricks | **Sí** | vos (consola de cuenta) | — | permisos y máscaras de PII |
| 4 | Neon (Postgres del core) | **Sí** | me das el OK y lo creo con el conector, o lo creás vos | gratis | la base transaccional de la empresa |
| 5 | Azure (suscripción) | Sí para la versión completa | lo crea Terraform desde GitHub Actions | ~USD 1-3/día prendido | Event Hubs, App Service, Key Vault, Databricks |
| 6 | Secret scope respaldado por Key Vault | Sí | vos (UI de Databricks, 1 minuto) | — | que los jobs lean secretos sin código |
| 7 | GitHub: secrets, variables, environments | Sí para CI/CD | vos (Settings del repo) | gratis | deploy automático a dev y con aprobación a prod |
| 8 | Service principal de Databricks | Sí para prod / CI | vos | — | que CI/CD y prod no corran con tu usuario |
| 9 | APIs públicas BCRA e INDEC | No hace falta nada | — | gratis | datos reales (inflación, salarios, actividad, tasas) |
| 10 | Codespaces | Opcional | vos | gratis (cuota) | entorno de trabajo igual al de este repo |

## Detalle

### 1. Workspace de Databricks
- **Opción A (recomendada para ensayar): Databricks Free Edition.** Gratis, sin tarjeta. Sirve para pipeline,
  vistas, Metric View, dashboard y Genie. Límites: sin Event Hubs (los pagos entran por archivos) y con cuota diaria.
- **Opción B: Azure Databricks trial Premium** (lo crea Terraform). Necesario para Unity Catalog
  con Key Vault, Event Hubs y la versión "como en una empresa".
- **Qué necesito:** la URL del workspace (`https://adb-....azuredatabricks.net` o la de Free Edition) y un
  **token personal** con permisos de workspace. El token lo cargás en el formulario seguro que te abro; no lo pegues.
- **Permisos que tiene que tener tu usuario:** crear catálogos (o que existan `andes_credito_dev` y
  `andes_credito_prod`), crear pipelines y jobs, usar el SQL warehouse, crear Genie Agents.

### 2. SQL warehouse
- El serverless "Starter Warehouse" alcanza. Pasame el **ID** (SQL Warehouses → el warehouse → Connection details).

### 3. Grupos
Crearlos en *Settings → Identity and access → Groups*: `data_engineers`, `riesgo_analistas`,
`cobranzas_gestores`, `directorio`, `pii_readers`. Agregate a `data_engineers` y `pii_readers`
(el job del buró corre con tu identidad en dev y necesita leer los DNI sin máscara).

### 4. Neon
- **Opción A:** me das el OK y creo el proyecto `andes-credito` con el conector de Neon que ya está conectado,
  aplico el esquema y cargo la historia.
- **Opción B:** lo creás vos en console.neon.tech y la connection string va a Key Vault (Terraform la recibe como
  variable de entorno, nunca en el chat).

### 5. Azure
- Una suscripción pay-as-you-go con permiso para crear resource groups.
- Desde GitHub Actions (`plataforma.yml`) o desde tu máquina con `az login` y `bash infra/terraform/tf.sh apply`.
  Crea todo en **un solo resource group** que se borra con `bash infra/terraform/tf.sh destroy`.
- Antes: alerta de presupuesto (el script la crea, por ejemplo USD 20).
- **Qué me pasás después:** el nombre de la API en Container Apps, el namespace de Event Hubs y la URL del workspace
  (no son secretos). Los secretos quedan en Key Vault.

### 6. Secret scope
En `https://<workspace>#secrets/createScope`: nombre `andes-credito`, DNS y Resource ID de Key Vault (los imprime
Terraform). En Free Edition se usa un secret scope común con `databricks secrets put-secret`.

### 7. GitHub
- *Settings → Secrets and variables → Actions*:
  - Variables: `DATABRICKS_HOST`, `DATABRICKS_WAREHOUSE_ID`, `EVENTHUBS_NAMESPACE`.
  - Secrets: `DATABRICKS_CLIENT_ID`, `DATABRICKS_CLIENT_SECRET` (del service principal).
- *Settings → Environments*: `dev` y `prod`; en `prod`, "Required reviewers" = vos.
- Desde esta sesión yo puedo abrir el PR (ya tengo acceso al repo); el merge lo hacés vos.

### 8. Service principal
*Settings → Identity and access → Service principals → Add*, generar un secreto OAuth, darle
`ALL PRIVILEGES` en `andes_credito_prod` y sumarlo a `data_engineers` y `pii_readers`.

### 9. Datos públicos reales
`apis.datos.gob.ar` (INDEC: inflación, salarios, actividad por sector) y `api.bcra.gob.ar` (tasas, tipo de cambio).
Son públicas y sin credenciales. Desde Databricks serverless tienen que estar permitidas en la red (lo están por
defecto, salvo que tu cuenta tenga políticas de red restrictivas).

## Estado al 28/11/2026

Primer despliegue (Free Edition + Neon) hecho, evidenciado y **borrado**. La versión en Azure se levanta con
[plataforma.md](plataforma.md): los únicos accesos que faltan son la identidad OIDC de Azure (un script en Cloud
Shell) y la API key de Neon como secret de GitHub.


| Acceso | Estado |
|---|---|
| Databricks Free Edition + token (formulario seguro) | ✅ usado: deploy, jobs, Genie, evaluación |
| SQL warehouse `Serverless Starter` | ✅ |
| Grupos | ✅ creados en el workspace. En Free Edition los grupos del workspace **no** son principales de Unity Catalog: los `GRANT` corren en modo *best-effort* (`run_sql.py --best-effort`) y las máscaras usan `is_member()` |
| Neon | ✅ proyecto `andes-credito`, core cargado. Desde el contenedor de Claude el puerto 5432 está bloqueado: la carga se hizo por la API HTTP de Neon (`infra/postgres/neon_http_copy.py`). Databricks serverless sí llega por 5432 |
| Azure | ⏸ no usado (opcional). Sin Event Hubs: los pagos entran como archivos al Volume (`scripts/upload_landing.py`, en partes de ~8 MB) |
| GitHub secrets / service principal | ⏸ pendiente para CI/CD a prod |

## Qué puedo hacer yo con cada acceso

| Con… | Hago… |
|---|---|
| 1 + 2 + 3 | `bundle validate/deploy`, bootstrap, corrijo los errores de la primera corrida, despliego Genie y lo evalúo, saco las capturas con Playwright |
| 4 | creo el core en Neon y cargo la historia |
| 5 + 6 | conecto pagos en vivo por Event Hubs y la API en Container Apps |
| 7 + 8 | dejo funcionando el CI/CD con aprobación a prod |
