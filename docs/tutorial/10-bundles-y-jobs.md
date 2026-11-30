# 10 · Bundles y orquestación

## Qué vas a construir

Un **Declarative Automation Bundle** (antes Databricks Asset Bundles, DABs): todo lo de Databricks como código
en YAML: el pipeline, 3 jobs, el dashboard, las alertas, los esquemas y el Volume. Con un comando se despliega
igual en `dev` y en `prod`.

| Recurso | Archivo | Qué hace |
|---|---|---|
| `andes_credito_hourly` | `resources/jobs.yml` | cada hora: extraer → pipeline → buró + snapshot → calidad |
| `andes_credito_bootstrap` | `resources/jobs.yml` | una vez por entorno: DDL → carga completa → backfill → vistas y permisos |
| `andes_credito_reprocess_snapshot` | `resources/jobs.yml` | reprocesar un rango de fechas (runbook) |
| `andes_credito_pipeline` | `resources/andes_credito.pipeline.yml` | el medallón (serverless, triggered) |
| esquemas y Volume | `resources/catalog.yml` | `raw`, `bronze`, `silver`, `gold`, `ops` + `raw.landing` |
| dashboard y alertas | `resources/dashboard_alerts.yml` | AI/BI + alertas SQL |

![Orquestación](../arquitectura/img/10-orquestacion.png)

## Decisiones técnicas

| Decisión | Opciones | Elegido | Por qué |
|---|---|---|---|
| Despliegue | interfaz, Terraform provider de Databricks, bundles | **bundles** | nativo, entiende pipelines/jobs/dashboards, maneja el wheel y las rutas; Terraform queda para Azure |
| Orquestador | Airflow, Azure Data Factory, Lakeflow Jobs | **Lakeflow Jobs** | todo vive en Databricks (sin otro servicio que pagar/operar); dependencias entre tareas, reintentos, mails, schedules, tarea de pipeline nativa |
| Compute de los jobs | job clusters, serverless | **serverless con environments** | sin clusters que configurar; dependencias declaradas (`../dist/*.whl`) |
| Código de ingesta | notebooks | **wheel** (`src/andes_credito`) + scripts finos en `src/jobs` | la lógica se testea con pytest en local; el job solo llama a la librería |
| Aislamiento dev/prod | `mode: development` | **targets con catálogo distinto** | el modo development prefija esquemas y rompe el SQL con nombres fijos |
| Schedule en dev | activo | **PAUSED** | no gastar DBUs de noche en un entorno de prueba |

## El bundle

[`databricks.yml`](../../databricks.yml):

```yaml
bundle:
  name: andes_credito
include:
  - resources/*.yml
artifacts:
  andes_credito_lib:
    type: whl
    build: uv build --wheel          # el deploy construye y sube el wheel
variables:
  catalog: { description: Catálogo de Unity Catalog del entorno }
  payments_eventhubs_enabled: { default: "false" }   # true en Azure: pagos en vivo por Kafka
  schedule_status: { default: PAUSED }
targets:
  dev:
    default: true
    presets: { pipelines_development: true, trigger_pause_status: PAUSED }
    variables: { catalog: andes_credito_dev }
  prod:
    mode: production
    variables: { catalog: andes_credito_prod, schedule_status: UNPAUSED, payments_eventhubs_enabled: "true" }
    permissions:
      - group_name: data_engineers
        level: CAN_MANAGE
```

## El job horario

```yaml
andes_credito_hourly:
  max_concurrent_runs: 1                  # nunca dos corridas pisándose
  schedule:
    quartz_cron_expression: "0 7 * * * ?"  # minuto 7 de cada hora (no en punto: menos contención)
    timezone_id: America/Argentina/Buenos_Aires
    pause_status: ${var.schedule_status}
  tasks:
    - task_key: extract_core              # ┐
    - task_key: extract_collections       # ├ en paralelo
    - task_key: extract_public_data       # ┘
    - task_key: pipeline                  # depende de las tres extracciones
      pipeline_task: { pipeline_id: ${resources.pipelines.andes_credito_pipeline.id} }
    - task_key: extract_bureau            # después del pipeline (necesita los DNIs nuevos de silver)
      max_retries: 0                      # cada intento cuesta plata
    - task_key: snapshot                  # en paralelo con el buró
    - task_key: quality_checks            # al final; si falla, el job falla y manda mail
```

Las referencias `${resources.pipelines....id}` las resuelve el bundle: no hay IDs hardcodeados.

## Cómo probarlo

```bash
databricks bundle validate -t dev
databricks bundle deploy -t dev --var payments_eventhubs_enabled=true --var eventhubs_namespace=<ns>
databricks bundle run andes_credito_bootstrap -t dev     # primera vez
databricks bundle run andes_credito_hourly -t dev
```

## Qué tenés que ver

![Jobs & Pipelines](../capturas/azure/30-ui-jobs.png)
![Corrida de la carga completa](../capturas/azure/31-ui-corrida-bootstrap.png)
![Corrida horaria](../capturas/azure/32-ui-corrida-horaria.png)

## Errores típicos

| Error | Causa | Solución |
|---|---|---|
| Mail de avisos inválido | el default era el application id de la identidad técnica | siempre una dirección válida |
| `system.lakeflow` sin permisos en el DDL | las tablas de sistema solo las habilita Databricks | el runner de SQL omite esas sentencias con aviso |
| Wheel no encontrado | ruta relativa mal en `environments` | `../dist/*.whl` relativo al YAML del recurso |

## Construilo vos, paso a paso

1. **`databricks.yml`**: `bundle.name`, `include: resources/*.yml`, el artefacto wheel (`uv build --wheel`), variables y targets `dev`/`prod`.
2. **`resources/catalog.yml`**: esquemas y Volume.
3. **`resources/andes_credito.pipeline.yml`**: catálogo, esquema por defecto, `serverless: true`, `continuous: false`, `libraries: glob: ../src/pipelines/transformations/**` y `configuration` con las variables que lee el SQL (`catalog`, `landing_root`, `payments_eventhubs_enabled`, …).
4. **`resources/jobs.yml`**: `environments` con el wheel; tareas `spark_python_task` y `pipeline_task` con `depends_on`; `max_retries` por tarea (0 en el buró); `schedule` con `pause_status: ${var.schedule_status}`; mails de falla.
5. **Validar y desplegar**:
   ```bash
   databricks auth login --host https://adb-....azuredatabricks.net     # o variables de entorno en la CI
   databricks bundle validate -t dev
   databricks bundle deploy -t dev
   databricks bundle run andes_credito_bootstrap -t dev
   ```
   ✅ En **Jobs & Pipelines** aparecen los 3 jobs y el pipeline; el bootstrap termina con las 7 tareas en verde.

## Para entrevistas

> "Todo Databricks es un bundle: pipeline, jobs, dashboard, alertas y esquemas en YAML, con targets dev y prod
> que solo cambian el catálogo y si los schedules están activos. La lógica vive en un wheel testeado con pytest y
> los jobs son serverless; la orquestación es Lakeflow Jobs porque no necesitaba otro servicio como Airflow."
