# 05 · El lakehouse medallón

## Qué vas a construir

Un pipeline de **Lakeflow Spark Declarative Pipelines** (antes Delta Live Tables) con 27 tablas en tres capas:

| Capa | Qué guarda | Regla de oro | Tipo de tabla |
|---|---|---|---|
| **bronze** | todo tal cual llegó (con duplicados y errores) | nunca transformar, nunca perder | streaming tables (append) |
| **silver** | estado actual limpio, deduplicado, tipado, con PII enmascarada | una fila por entidad, idempotente | AUTO CDC (SCD 1) y materialized views |
| **gold** | tablas de consumo para negocio | preguntas de negocio, sin PII | materialized views + tablas del snapshot |

![Medallón explicado](../arquitectura/img/13-medallon-explicado.png)

## Decisiones técnicas

| Decisión | Opciones | Elegido | Por qué |
|---|---|---|---|
| Motor de transformación | notebooks + jobs, dbt, Lakeflow declarativo | **Lakeflow Declarative Pipelines** | el motor resuelve dependencias, checkpoints, reintentos e incrementalidad; las *expectations* de calidad vienen integradas; con dbt habría que reimplementar el streaming y el CDC |
| SQL o Python | todo PySpark, todo SQL | **SQL** salvo Kafka y una regla compleja | SQL lo lee cualquier analista; Python solo donde aporta (leer Event Hubs, promesas) |
| Ingesta de archivos | `spark.read` batch | **`read_files` / Auto Loader en streaming** | procesa solo archivos nuevos (checkpoint), detecta esquema y manda lo raro a `_rescued_data` |
| Estado actual | `MERGE` a mano | **`AUTO CDC`** | resuelve orden (`SEQUENCE BY`), duplicados y borrados (`APPLY AS DELETE`) en 6 líneas |
| Compute | cluster clásico | **serverless + Photon** | arranca en segundos, sin administrar clusters, se paga por uso |
| Layout físico | particiones por fecha | **liquid clustering** (`CLUSTER BY`) | se adapta solo, sin el problema de particiones chicas; cambiable sin reescribir |

## Bronze: guardar todo, contrato explícito

[`src/pipelines/transformations/bronze/core.sql`](../../src/pipelines/transformations/bronze/core.sql):

```sql
CREATE OR REFRESH STREAMING TABLE core_loans (
  CONSTRAINT tiene_clave EXPECT (loan_id IS NOT NULL) ON VIOLATION DROP ROW,   -- sin clave no sirve
  CONSTRAINT capital_positivo EXPECT (_op = 'DELETE' OR principal > 0),        -- se registra, no se descarta
  CONSTRAINT sin_datos_rescatados EXPECT (_rescued_data IS NULL)                -- avisa cambios de esquema
)
AS SELECT *, _metadata.file_path AS _file, current_timestamp() AS _ingested_at
FROM STREAM read_files(
  '${landing_root}/core/loans',
  format => 'json',
  schema => 'loan_id BIGINT, ..., principal DECIMAL(18,2), ..., _op STRING, _extracted_at TIMESTAMP',
  rescuedDataColumn => '_rescued_data'
);
```

Tres niveles de expectativa: **`DROP ROW`** (la fila es inútil), **solo registrar** (se mide, la fila pasa) y
**`FAIL UPDATE`** (no usado acá: frenaría todo). El **esquema explícito es el contrato** con la fuente
([`docs/contratos-de-datos/core.yml`](../contratos-de-datos/core.yml)); si la fuente agrega una columna o cambia
un tipo, no rompe: va a `_rescued_data` y el control de calidad avisa.

## Bronze en tiempo real: Event Hubs vía Kafka

[`src/pipelines/transformations/bronze/payments.py`](../../src/pipelines/transformations/bronze/payments.py):
**dos fuentes, una tabla** con `append_flow` (no `UNION`: cada flujo tiene su propio checkpoint, se puede agregar
o quitar uno sin reprocesar el otro):

```python
dp.create_streaming_table(name="payment_events", cluster_by=["event_ts"], expect_all={
    "tiene_event_id": "event_id IS NOT NULL",
    "tipo_valido": "event_type IN ('payment.approved', 'payment.rejected', 'payment.reversed')",
    "monto_positivo": "amount > 0",
})

@dp.append_flow(target="payment_events", name="payments_files")      # histórico (archivos)
def payments_files(): return spark.readStream.format("cloudFiles")...

@dp.append_flow(target="payment_events", name="payments_eventhubs")  # en vivo (Kafka)
def payments_eventhubs():
    # kafka.bootstrap.servers = <namespace>.servicebus.windows.net:9093, SASL_SSL,
    # usuario "$ConnectionString", contraseña = connection string (desde el secret scope)
```

Bronze guarda **los duplicados a propósito**: sirven para medir cuántas veces reenvía el procesador
(control `entregas_duplicadas_24h`).

## Silver: AUTO CDC y la idempotencia de los pagos

[`src/pipelines/transformations/silver/core.sql`](../../src/pipelines/transformations/silver/core.sql):

```sql
CREATE FLOW loans_cdc AS AUTO CDC INTO silver.loans
FROM STREAM(core_loans)
KEYS (loan_id)
APPLY AS DELETE WHEN _op = 'DELETE'                 -- borrados físicos del core (incidente #5)
SEQUENCE BY STRUCT(updated_at, _extracted_at)      -- el más nuevo gana, aunque llegue desordenado
COLUMNS * EXCEPT (_op, _rescued_data, _file, _ingested_at)
STORED AS SCD TYPE 1;
```

`SEQUENCE BY STRUCT(updated_at, _extracted_at)` desempata: si dos versiones tienen el mismo `updated_at`, gana
la extraída después. Los duplicados del solapamiento del watermark desaparecen solos.

Además, `silver.loans_history` guarda la **historia del estado** del préstamo en SCD tipo 2, pero solo cuando
cambia el estado (`TRACK HISTORY ON status`): auditoría de "¿cuándo se canceló?" sin versionar cada cambio menor.

**IA dentro del pipeline**: [`silver/promesas.py`](../../src/pipelines/transformations/silver/promesas.py) usa
`ai_extract` para sacar **fecha y monto prometidos** del texto libre que escribe el gestor ("dice que paga el
viernes 50 mil"). Es streaming a propósito: cada nota se procesa **una sola vez** (las AI Functions cobran por
llamada) y se deduplica por `action_id` dentro de un watermark.

**Pagos** ([`silver/payments.sql`](../../src/pipelines/transformations/silver/payments.sql)): una fila por
`payment_id`, llegue el evento 1 o 5 veces:

```sql
CREATE OR REFRESH MATERIALIZED VIEW silver.payments (
  CONSTRAINT reverso_posterior EXPECT (reversed_at IS NULL OR reversed_at >= approved_at),
  CONSTRAINT monto_unico EXPECT (distinct_amounts = 1)      -- mismo pago con montos distintos = alarma
) AS SELECT
  payment_id,
  min(event_ts) FILTER (WHERE event_type = 'payment.approved') AS approved_at,
  min(event_ts) FILTER (WHERE event_type = 'payment.reversed') AS reversed_at,
  CASE WHEN min(event_ts) FILTER (WHERE event_type = 'payment.reversed') IS NOT NULL THEN 'REVERTIDO'
       WHEN min(event_ts) FILTER (WHERE event_type = 'payment.approved') IS NOT NULL THEN 'APROBADO'
       ELSE 'RECHAZADO' END AS status,
  count(*) - count(DISTINCT event_id) AS duplicate_deliveries
FROM payment_events GROUP BY payment_id;
```

¿Por qué **materialized view** y no streaming? El estado final depende de **todos** los eventos del pago, y un
reverso puede llegar días después: la MV se recalcula (incrementalmente cuando puede) y el pago cambia de estado
solo. Con una streaming table habría que manejar ese estado a mano.

**PII**: `silver.clients` declara `dni STRING MASK ${catalog}.ops.mask_pii`: la máscara se aplica en el motor,
para cualquier consulta, según el grupo del usuario (capítulo 08).

## Gold: preguntas de negocio

[`src/pipelines/transformations/gold/gold.sql`](../../src/pipelines/transformations/gold/gold.sql):
`dim_prestamos` (préstamo con cosecha, banda de score y monto, segmento; **sin PII**), `pagos_diarios` (tasa de
rechazo del débito por banco, en hora Argentina), `promesas_pago` (¿se cumplió la promesa?), etc.

```sql
CASE WHEN a.bureau_score < 540 THEN '1. <540'
     WHEN a.bureau_score < 600 THEN '2. 540-599' ...      -- el prefijo numérico ordena bien en los gráficos
```

## Cómo probarlo

```bash
make test        # tests/test_sql_spark.py: corre el SQL de silver/gold con Spark local sobre datos chicos
make analysis    # todo el pipeline en local → docs/capturas/11-analisis-local.png
databricks bundle deploy -t dev && databricks bundle run andes_credito_bootstrap -t dev
```

## Qué tenés que ver

![Pipeline en Databricks](../capturas/azure/33-ui-pipeline.png)

El grafo completo (archivos → bronze → silver → gold) y abajo cada tabla con filas escritas y expectations
cumplidas ("3 met"). Resumen con conteos:

![Pipeline (resumen)](../capturas/azure/21-pipeline.png)

## Errores típicos

| Error | Causa | Solución |
|---|---|---|
| Esquemas `dev_usuario_silver` | `mode: development` del bundle prefija esquemas | no usar ese modo; aislar entornos por **catálogo** |
| `Kafka protocol is supported for Standard...` | Event Hubs Basic | plan Standard |
| Montos con centavos raros | `double` en el camino | `DECIMAL(18,2)` en el esquema de bronze |

## Construilo vos, paso a paso

1. **Bronze del core** (`bronze/core.sql`): una `STREAMING TABLE` por tabla con `read_files(..., schema => '...', rescuedDataColumn => '_rescued_data')`, `_file` y `_ingested_at`, y tres expectations (clave → `DROP ROW`; regla de negocio → registrar; `_rescued_data IS NULL` → registrar). El esquema se copia del contrato.
2. **Bronze de APIs** (`bronze/apis.sql`): gestiones, informes del buró, series macro, tickets.
3. **Bronze de pagos** (`bronze/payments.py`): `dp.create_streaming_table("payment_events", ...)` + `@dp.append_flow` para archivos (`cloudFiles`) y, si `payments_eventhubs_enabled`, otro para Kafka (`kafka.bootstrap.servers = <ns>.servicebus.windows.net:9093`, `SASL_SSL`, `PLAIN`, usuario `$ConnectionString`, contraseña desde el secret scope), parseando el JSON con el esquema del contrato.
4. **Silver del core** (`silver/core.sql`): una tabla vacía por entidad + `CREATE FLOW ... AS AUTO CDC INTO ... KEYS (...) SEQUENCE BY STRUCT(updated_at, _extracted_at) ... STORED AS SCD TYPE 1`; en `loans` agregá `APPLY AS DELETE WHEN _op = 'DELETE'`; y `loans_history` en SCD 2 con `TRACK HISTORY ON status`. En `clients`, las columnas de PII con `MASK ${catalog}.ops.mask_pii`.
5. **Silver de pagos** (`silver/payments.sql`): MV con `GROUP BY payment_id` y el estado final con `FILTER`.
6. **Silver de promesas** (`silver/promesas.py`): streaming + `dropDuplicatesWithinWatermark(["action_id"])` + `ai_extract(notes, ...)`.
7. **Gold** (`gold/gold.sql`): `dim_prestamos`, `pagos_diarios`, `promesas_pago`, etc., todas MV sin PII.
8. **Probalo en local antes de desplegar**: `tests/test_sql_spark.py` crea tablas chicas con Spark local, ejecuta el SQL real (reemplazando `STREAM`/`AUTO CDC` por su equivalente batch) y verifica idempotencia (mismo pago 3 veces → 1 fila) y reversos.
   ✅ `make test`.
9. **Pipeline en el bundle** (capítulo 10) y `databricks bundle run andes_credito_bootstrap -t dev`.
   ✅ En la UI del pipeline: 27 tablas en verde, expectations "met".

## Para entrevistas

> "Bronze guarda todo con esquema explícito como contrato y manda lo inesperado a `_rescued_data`; silver usa
> AUTO CDC con `SEQUENCE BY` y `APPLY AS DELETE` para el core, y los pagos son idempotentes por construcción
> porque agrupo por `payment_id` en una materialized view que absorbe reenvíos y reversos tardíos."
