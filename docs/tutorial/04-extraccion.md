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

## Para entrevistas

> "El core se extrae incremental por `updated_at` con 10 minutos de solapamiento, porque prefiero duplicar y
> deduplicar en silver antes que perder filas de transacciones largas; los DELETE se capturan con un outbox.
> Las APIs tienen backoff con jitter y Retry-After, validación de completitud, y el buró tiene presupuesto duro
> y cero reintentos porque cada intento se cobra."
