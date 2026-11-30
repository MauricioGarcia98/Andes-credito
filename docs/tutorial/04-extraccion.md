# 04 · Extraer los datos

## Qué vas a construir

Cuatro extractores en Python (librería `src/andes_credito`, empaquetada como **wheel**) que corren como tareas
de un job de Databricks y escriben **archivos JSON** en la zona *landing* (un Volume de Unity Catalog):

| Extractor | Fuente | Técnica |
|---|---|---|
| `extract_core` | Postgres (core) | incremental por `updated_at` con solapamiento + outbox de borrados |
| `extract_collections` | API de cobranzas | OAuth2, cursor, validación contra `X-Total-Count`, backoff en 429 |
| `extract_bureau` | API del buró | solo DNIs nuevos, presupuesto diario, **sin reintentos** |
| `extract_public_data` | INDEC / BCRA | series macro reales (mensual) |

## Decisiones técnicas

| Decisión | Opciones | Elegido | Por qué |
|---|---|---|---|
| Herramienta de ingesta | Fivetran/Airbyte, Lakeflow Connect, código propio | **código propio en Python** | las fuentes tienen reglas de negocio (presupuesto, completitud, outbox) que un conector genérico no tiene; además muestra el oficio |
| Destino intermedio | escribir directo a Delta, landing de archivos | **landing JSON en un Volume** | desacopla extracción de transformación: se puede reprocesar bronze sin volver a consultar la fuente (y el buró cobra) |
| CDC del core | CDC por log (Debezium), `updated_at` | **`updated_at` + solapamiento + outbox** | sin acceso al WAL en Neon free; el outbox cubre lo único que `updated_at` no ve: los `DELETE` |
| Montos en JSON | número | **string** (`"1234.50"`) | un número JSON se parsea como `float` en muchos lectores; el string llega intacto a `DECIMAL(18,2)` |

## Extracción incremental del core

[`src/andes_credito/extract/core.py`](../../src/andes_credito/extract/core.py):

```python
OVERLAP = timedelta(minutes=10)

TABLES = [
    TableSpec("clients", "client_id"),
    TableSpec("applications", "application_id", "requested_amount"),
    TableSpec("loans", "loan_id", "principal"),          # columna monetaria a conciliar
    TableSpec("installments", "installment_id", "total_amount"),
]
```

La regla: leer `updated_at > watermark - 10 minutos`. **¿Por qué restar 10 minutos?** Una transacción larga puede
commitear *después* de que leíste, pero con un `updated_at` *anterior* a tu watermark: sin solapamiento, esa fila
se pierde para siempre. El solapamiento trae algunas filas repetidas, que silver resuelve con AUTO CDC (por clave
y secuencia). **Preferimos duplicar y deduplicar antes que perder.**

Para los **borrados físicos**: el `DELETE` no deja `updated_at`. Un trigger del core escribe en
`core.deleted_records`, y el extractor lo lee por id incremental y emite filas `_op = 'DELETE'`.

Cada corrida deja además un **archivo de control** (conteo y suma por tabla en el core) que el job de calidad
compara contra silver: **conciliación** (capítulo 07).

El cursor del lado del servidor (`conn.cursor(name="extract")` con `itersize = 20_000`) evita traer 500.000
filas a memoria de golpe.

## Reintentos que no te arruinan

[`src/andes_credito/http.py`](../../src/andes_credito/http.py):

```python
RETRYABLE_STATUS = {429, 500, 502, 503, 504}

def delay_for(self, attempt: int, retry_after: str | None = None) -> float:
    if retry_after:                                   # si el servidor dice cuánto esperar, se respeta
        return min(float(retry_after), self.max_delay)
    exp = self.base_delay * (2 ** (attempt - 1))      # backoff exponencial
    return min(self.max_delay, exp) * (0.5 + random.random() / 2)   # con jitter
```

- **Solo se reintenta lo transitorio** (429 y 5xx). Un 400/401/404 reintentado da el mismo error.
- **Jitter**: si 50 tareas reintentan a la vez exactamente cada 2 s, golpean la API todas juntas.
- **Tope duro de intentos**: nunca un loop infinito.

## Cobranzas: completitud contra `X-Total-Count`

[`src/andes_credito/clients/collections.py`](../../src/andes_credito/clients/collections.py): renueva el token
OAuth antes de que venza (con un margen de hasta el 20 % del TTL) y, al terminar de paginar, compara lo leído con
`X-Total-Count`. Si leyó menos, lanza `IncompleteExtraction`. **Fallar es mejor que cargar datos incompletos en
silencio**: es exactamente lo que pasó cuando la API cambió a `page=N` y el job viejo traía una sola página sin error.

## Buró: el extractor que cuesta plata

En `resources/jobs.yml` la tarea del buró tiene:

```yaml
- task_key: extract_bureau
  # SIN reintentos automáticos: cada intento cuesta plata (incidente #4)
  max_retries: 0
  parameters: [ ..., "--max-queries", "2000", "--max-cost", "800000" ]
```

Solo consulta DNIs que **no** consultó antes, corta al llegar al presupuesto y registra cada intento (con su
costo) para el control diario.

## Datos públicos reales: INDEC y BCRA (la única fuente no simulada)

**Dónde está el código:** [`src/andes_credito/extract/public_data.py`](../../src/andes_credito/extract/public_data.py)
(cliente), [`src/jobs/extract_public_data.py`](../../src/jobs/extract_public_data.py) (tarea del job),
[`bronze/apis.sql`](../../src/pipelines/transformations/bronze/apis.sql) (`macro_series`) y
[`silver/macro.sql`](../../src/pipelines/transformations/silver/macro.sql) (`macro_mensual`). Contrato:
[`docs/contratos-de-datos/datos-publicos.yml`](../contratos-de-datos/datos-publicos.yml).

**Qué APIs consume** (públicas, sin credenciales):

| API | URL | Qué trae |
|---|---|---|
| Series de tiempo de datos.gob.ar (INDEC) | `https://apis.datos.gob.ar/series/api/series/?ids=...` | IPC, índice de salarios privados, EMAE general y por sector (comercio, hoteles y restaurantes, transporte, construcción, industria) |
| Estadísticas del BCRA v4.0 | `https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/{id}?desde=...&hasta=...` | inflación mensual (27), BADLAR (7), tasa de préstamos personales (14), tipo de cambio mayorista (5) |

**Cómo las consume:**

```python
SERIES = [
    Serie("ipc", "INDEC", "148.3_INIVELNAL_DICI_M_26", "IPC nacional, nivel general", "índice"),
    Serie("emae_comercio", "INDEC", "11.3_AGCS_2004_M_41", "EMAE comercio", "índice", "COMERCIO"),  # ← rubro
    Serie("badlar", "BCRA", "7", "Tasa BADLAR bancos privados", "% TNA"),
    ...
]

def fetch_indec(client, series, start):
    # UNA sola llamada con todos los ids separados por coma; la respuesta es una matriz [fecha, v1, v2, ...]
    r = request_with_retry(client, "GET", DATOS_GOB, RetryPolicy(max_attempts=4),
                           params={"ids": ids, "start_date": start.isoformat(), "format": "json", "limit": 1000})

def fetch_bcra(client, s, start, end):
    # una llamada por variable, PAGINADA con offset de a 1000 hasta que la página venga incompleta
```

1. El job `extract_public_data` (tarea de la corrida horaria y del bootstrap) baja todo **desde 2023** (hace falta un
   año de historia para calcular variaciones interanuales) con el mismo cliente con reintentos del resto del proyecto.
2. Escribe JSONL en `landing/public/series` con `serie, fuente, fecha, valor, _fetched_at`.
3. **Bronze** `macro_series`: Auto Loader, descarta filas sin valor.
4. **Silver** `macro_mensual`: se queda con la **última descarga** de cada dato (el INDEC revisa cifras), promedia
   por mes las series diarias del BCRA, pivotea a una fila por mes y calcula inflación interanual, **salario real**
   (salarios / IPC) y la variación interanual del EMAE de cada rubro.
5. Lo usan: el caso 8 ("¿es la economía?", `gold.caso_mora_vs_macro`), el caso 3 (BADLAR como costo de fondeo
   en `caso_margen_por_score`) y Genie Riesgo (`silver.macro_mensual` está en sus tablas).

**Y en el simulador:** [`scripts/fetch_public_data.py`](../../scripts/fetch_public_data.py) usa el mismo cliente
para generar `generators/data/macro_real.json` (EMAE interanual por rubro y salario real), que mueve el riesgo de
los clientes de cada rubro (capítulo 02). Se versiona en el repo para que el `up` sea determinístico aunque el
INDEC publique datos nuevos.

**Cómo verlo:**

```bash
python -c "from andes_credito.extract.public_data import fetch_all; from datetime import date; \
  r = fetch_all(date(2025,1,1)); print(len(r), r[:3])"          # en local
```

En Databricks: `SELECT * FROM andes_credito_dev.silver.macro_mensual ORDER BY mes DESC` o preguntarle a Genie
Riesgo "¿la mora sube por la inflación?".

## Cómo probarlo

```bash
make extract                    # los extractores en local → ./data/landing
ls data/landing/core/loans      # archivos JSON por corrida
make test-fast                  # tests de clientes HTTP (paginación, 429, token)
```

## Qué tenés que ver

![Extracción del core](../capturas/03-extract-core.png)
![Extracción de cobranzas](../capturas/04-extract-collections.png)

En Databricks, cada extractor es una tarea del job (paralelas entre sí):

![Corrida horaria](../capturas/azure/32-ui-corrida-horaria.png)

## Errores típicos

| Error | Causa | Solución |
|---|---|---|
| `extract_collections` fallaba con 500 de vez en cuando | la API en Container Apps escalando | reintentos de la tarea (`max_retries: 2`) además del backoff interno |
| DNIs enmascarados (`***`) en el extractor del buró | la identidad del job no estaba en `pii_readers` y la máscara de columna se aplicaba | agregar la identidad técnica al grupo en el setup |
| Montos con centavos raros | `float` en el camino | strings en JSON + `DECIMAL(18,2)` en el esquema |

## Construilo vos, paso a paso

1. **`src/andes_credito/landing.py`**: `dumps()` que serializa `Decimal` como string y fechas en ISO UTC; `LandingWriter.write_jsonl(carpeta, filas)` que escribe en un archivo temporal y lo renombra (escritura **atómica**: Auto Loader nunca lee un archivo a medias); `StateStore` para guardar el watermark en la misma landing.
2. **`src/andes_credito/http.py`**: `RetryPolicy` (intentos, backoff exponencial con jitter, `Retry-After`) y `request_with_retry` que solo reintenta 429/5xx/timeouts.
   ✅ Test con un servidor falso que responde 429, 429, 200 → 3 intentos y respeta las esperas.
3. **`extract/core.py`**: por tabla, `SELECT ... WHERE updated_at > %s ORDER BY updated_at` con `watermark - 10 min`, cursor de servidor (`itersize = 20_000`), escribe JSONL con `_op = 'UPSERT'` y `_extracted_at`; después lee `core.deleted_records` por id y emite `_op = 'DELETE'`; al final, archivo de control con conteo y suma por tabla; recién ahí guarda el watermark nuevo.
   ✅ Correr dos veces seguidas: la segunda trae solo lo de los últimos 10 minutos.
4. **`clients/collections.py`**: `TokenManager` (renueva antes de vencer), paginación por `next_cursor`, comparación final contra `X-Total-Count` → `IncompleteExtraction` si falta.
5. **`clients/bureau.py`**: consulta solo DNIs nuevos, corta al llegar a `max_queries`/`max_cost`, sin reintentos.
6. **`extract/public_data.py`**: ver la sección de datos públicos más arriba.
7. **Scripts finos en `src/jobs/`** (`extract_core.py`, etc.): parsean argumentos, leen secretos (`dbutils.secrets` en Databricks, variables en local) y llaman a la librería. Nada de lógica acá.
   ✅ `make extract` → archivos en `data/landing/core/*`, `cobranzas/*`, `public/series`.

## Para entrevistas

> "El core se extrae incremental por `updated_at` con 10 minutos de solapamiento, porque prefiero duplicar y
> deduplicar en silver antes que perder filas de transacciones largas; los DELETE se capturan con un outbox.
> Las APIs tienen backoff con jitter y Retry-After, validación de completitud, y el buró tiene presupuesto duro
> y cero reintentos porque cada intento se cobra."
