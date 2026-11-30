# 02 · Simular la empresa

## Qué vas a construir

Un simulador que genera **16 meses de historia** de la fintech (≈47.000 clientes, 45.700 préstamos, 507.000
cuotas, 1 millón de eventos de pago) y después la mantiene **viva**: cada tick genera solicitudes nuevas, pagos,
rechazos, reversos y gestiones de cobranza, como una empresa real.

## Decisiones técnicas

| Decisión | Opciones | Elegido | Por qué |
|---|---|---|---|
| Base del core | MySQL, Postgres local, Postgres administrado | **Postgres en Neon** (serverless) | gratis, se crea y se borra por API en segundos, *scale to zero*: no cobra cuando nadie consulta |
| Carga masiva | `INSERT` fila por fila, `executemany`, `COPY` | **`COPY` de psycopg 3** | 50-100x más rápido; 500.000 cuotas en segundos |
| Aleatoriedad | `random` global | **`random.Random(seed)` por simulador** | misma semilla = mismos datos: el `up` siempre produce la misma empresa (reproducible y comparable) |
| Qué causa la mora | reglas fijas inventadas | **economía real (INDEC/BCRA) + escenario de eventos** | el análisis tiene que separar causas externas de decisiones internas, como en la vida real |
| Tiempo real | cron, loop infinito | **`tick` idempotente** (`make live` o `--once`) | cada tick calcula "qué tendría que haber pasado desde el último tick" (estado en `sim.state`) |

## El modelo de negocio (el corazón del simulador)

Todo sale de [`generators/model.py`](../../generators/model.py). La pieza clave es la **probabilidad mensual de
que un cliente deje de pagar** (*hazard*):

```python
def monthly_default_hazard(self, client: dict, app: dict, d: date, loan: dict | None = None) -> float:
    score = app["bureau_score"]
    h = self.BASE_HAZARD * math.exp((640 - score) / 95)   # peor score → más riesgo (exponencial)
    h *= self.macro.mult(client["activity"], d)            # economía REAL del rubro + salario real
    laxa = self.esc.get("politica_laxa")
    if app["policy_version"] == "v2" and laxa:
        h *= laxa.params["mult_riesgo"]                    # la política nueva aprobó gente más riesgosa
    if loan is not None:
        h *= loan.get("_mult_tasa", 1.0)
    if client["segment"] == "PYME":
        h *= 0.8
    return min(h, 0.3)
```

Y el multiplicador macro usa **datos reales** con rezago y suavizado (así es como la economía pega en la
morosidad: con meses de demora, no de un día para otro):

```python
def mult(self, activity: str, d: date) -> float:
    # EMAE del rubro (interanual), suavizado 3 meses, con 2 meses de rezago
    e = self._smooth(self.emae.get(activity, self.emae["SERVICIOS"]), month)
    w = self._smooth(self.salario, month)               # salario real interanual
    return max(0.5, min(2.5, math.exp(-SENS_EMAE * e - SENS_SALARIO * w)))
```

Los datos salen de [`scripts/fetch_public_data.py`](../../scripts/fetch_public_data.py) (APIs de INDEC y BCRA)
y quedan versionados en `generators/data/macro_real.json`.

## El escenario sellado (lo que hace el proyecto distinto)

[`generators/escenario.py`](../../generators/escenario.py) define **qué pasó adentro de la empresa**. Hay tres modos:

- `historia`: fijo y documentado (política laxa desde junio 2026 + falla de débitos de un banco desde septiembre).
- `ciego`: **se sortea en secreto** entre 6 tipos de eventos (política laxa, falla de un banco, suba de tasa,
  recorte de cobranzas, fraude de un partner, cambio de plazos) y se guarda **solo su hash SHA-256** (el "sello").
- `revelado`: el ciego después de abrir el sobre; se verifica que el hash coincida (no se pudo cambiar después).

```python
def sellar(esc: Escenario) -> str:
    # Se publica el hash ANTES del análisis. Al revelar, sha256(escenario) tiene que coincidir:
    # prueba de que el análisis no "miró la respuesta".
```

Para qué sirve: el análisis de "¿por qué subió la mora?" se hizo **a ciegas** y después se comparó con la verdad
(ver [`docs/casos`](../casos/)). Es la diferencia entre "armé un dashboard" y "demostré que mi análisis acierta".

## Cargar la historia y mantenerla viva

```bash
make seed                      # = python -m generators.seed --reset --escenario historia
make live                      # tick cada 5 minutos (Ctrl+C para cortar)
python -m generators.live --once --sink webhook   # un solo tick mandando pagos a la API
```

`seed` aplica el esquema ([`infra/postgres/01_schema.sql`](../../infra/postgres/01_schema.sql)), simula mes a
mes y carga todo con `COPY`. Los pagos históricos no van a Postgres: van a archivos JSON (el procesador de pagos
es externo) que después se suben a la zona landing.

El tick en vivo ([`generators/live.py`](../../generators/live.py)) usa **sinks** intercambiables
([`generators/sinks.py`](../../generators/sinks.py)): archivo, webhook firmado a la API, o directo a Event Hubs.
Un `DuplicatingSink` reenvía una fracción de eventos a propósito: el procesador real entrega **al menos una vez**.

## El esquema del core (detalles que importan)

```sql
CREATE TABLE IF NOT EXISTS core.installments (
    installment_id     BIGINT PRIMARY KEY,
    loan_id            BIGINT        NOT NULL REFERENCES core.loans(loan_id) ON DELETE CASCADE,
    total_amount       NUMERIC(18,2) NOT NULL,     -- nunca float
    paid_amount        NUMERIC(18,2) NOT NULL DEFAULT 0,
    status             TEXT NOT NULL DEFAULT 'PENDIENTE' CHECK (status IN ('PENDIENTE', 'PAGADA')),
    updated_at         TIMESTAMPTZ   NOT NULL DEFAULT now(),
    UNIQUE (loan_id, installment_number)
);
CREATE INDEX IF NOT EXISTS ix_installments_updated ON core.installments (updated_at);  -- extracción incremental
-- Outbox de borrados físicos: el core anula préstamos con DELETE (incidente #5).
CREATE TABLE IF NOT EXISTS core.deleted_records (...);
```

- `updated_at` + índice: permite la extracción incremental (capítulo 04).
- `deleted_records` + trigger: el único rastro de un `DELETE` físico.
- Esquema `sim`: estado interno del simulador. **La plataforma de datos nunca lo lee** (sería hacer trampa).

## Qué tenés que ver

![Seed](../capturas/01-seed.png)

La historia cargada: clientes, solicitudes, préstamos, cuotas y pagos por mes.

![Empresa en vivo](../capturas/02-live.png)

Un tick en vivo: solicitudes nuevas, pagos aprobados/rechazados/revertidos, gestiones de cobranza.

## Errores típicos

| Error | Causa | Solución |
|---|---|---|
| Neon no creaba el proyecto | Neon dejó de ofrecer regiones de Azure | región `aws-us-east-1` (Virginia, cerca de `eastus2`) |
| La carga tardaba minutos | `INSERT` fila a fila | `COPY` en lotes |
| Cada `up` daba números distintos | aleatoriedad sin semilla y fecha "ahora" | semilla fija + `SIM_NOW` fijo en el workflow |

## Construilo vos, paso a paso

1. **Esquema del core** en `infra/postgres/01_schema.sql`: esquemas `core`, `cobranzas`, `buro`, `sim`; tablas con `NUMERIC(18,2)`, `CHECK` en los estados, `updated_at` con índice en cada tabla, y `core.deleted_records` + trigger `AFTER DELETE` en `loans` (outbox). Hacelo idempotente (`IF NOT EXISTS`).
   ✅ `psql $PG_DSN -f infra/postgres/01_schema.sql` dos veces seguidas sin error.
2. **`generators/db.py`**: `apply_schema(conn)` y `copy_rows(conn, table, rows)` con `cursor.copy("COPY ... FROM STDIN")` de psycopg 3.
3. **`generators/model.py`**, en este orden:
   - catálogos con pesos (bancos, provincias, rubros, segmentos) y `pick(rng, opciones)`;
   - `french_schedule(capital, tasa, n, fecha)`: cronograma de cuotas (sistema francés) con `Decimal` y redondeo bancario;
   - clase `Simulator(seed)` con `random.Random(seed)` y `Faker("es_AR")` sembrado: `_new_client`, `originate` (solicitud → decisión por score/política → préstamo + cronograma), `monthly_default_hazard` y `plan_payments` (para cada cuota: ¿se paga?, ¿cuándo?, ¿rechazo de débito?, ¿reverso?).
   ✅ Test: `test_model.py` verifica que la suma de cuotas = capital + intereses y que misma semilla → mismos datos.
4. **Datos macro reales**: `scripts/fetch_public_data.py` baja INDEC/BCRA y genera `generators/data/macro_real.json`; la clase `Macro` lo lee y devuelve el multiplicador por rubro y mes (rezago 2 meses, suavizado 3).
5. **`generators/escenario.py`**: `Evento(tipo, desde, params, hasta)`, `Escenario` con `sello()` = SHA-256 del JSON canónico; modos `historia`, `ciego` (sorteo + guardar solo el sello) y `revelado` (verifica el sello).
6. **`generators/seed.py`**: `--reset --escenario <modo> --now <fecha>`; simula mes a mes, carga con `COPY` y escribe los pagos históricos como JSON (son de un sistema externo).
   ✅ `make seed` → conteos ~47k clientes / ~45k préstamos / ~500k cuotas en unos 3 minutos.
7. **`generators/sinks.py`**: `FileSink`, `WebhookSink` (firma HMAC), `EventHubsSink` y `DuplicatingSink` (reenvía un % a propósito).
8. **`generators/live.py`**: `tick()` lee el último instante simulado de `sim.state`, genera lo que pasó desde entonces y lo guarda; `--once` para un solo tick.
   ✅ `python -m generators.live --once --sink file` dos veces: la segunda no duplica lo de la primera.

## Para entrevistas

> "Simulé la empresa con un modelo de riesgo que usa datos macro reales de INDEC con rezago, más eventos internos
> sorteados en secreto y sellados con un hash. Así pude validar que el análisis de la suba de mora encuentra la
> causa verdadera, no la que yo ya sabía."
