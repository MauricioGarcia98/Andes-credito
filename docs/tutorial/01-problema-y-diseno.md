# 01 · El problema y el diseño

## El problema de negocio (lo que se le cuenta a un entrevistador)

**AndesCrédito** es una fintech argentina de microcréditos ($100.000 a $1.500.000) para monotributistas,
emprendedores y pymes. Tiene cuatro sistemas que no se hablan entre sí:

| Sistema | Qué guarda | Cómo se accede | Problema típico |
|---|---|---|---|
| **Core de préstamos** (Postgres) | clientes, solicitudes, préstamos, cuotas | base de datos | anula préstamos con `DELETE` físico (no queda rastro) |
| **Procesador de pagos** (externo) | pagos aprobados, rechazados, revertidos | webhooks en tiempo real | reenvía el mismo evento varias veces; los reversos llegan días después |
| **Sistema de cobranzas** (call center) | gestiones, promesas de pago | API con OAuth2 y paginación | cambia la paginación sin avisar; limita requests (429) |
| **Buró de crédito** (externo) | score e informes | API paga por consulta | timeouts; cada reintento se cobra |

El directorio pregunta: **"¿Por qué subió la mora de 5,8 % a 9,2 % en cuatro meses?"** y cada área tiene su
número: Riesgo mide mora a 30 días sobre saldo, Cobranzas desde el día 1, el dashboard viejo contaba préstamos.

## Del problema a los requisitos

Cada dolor se convierte en un requisito técnico verificable:

| Dolor | Requisito | Cómo se verifica |
|---|---|---|
| Cada área tiene su número de mora | **una sola definición gobernada** que usen dashboard y la IA | Metric View `gold.mv_cartera` + evaluación de Genie |
| Pagos duplicados inflan la cobranza | **idempotencia** por `payment_id` | control de unicidad + test |
| Reversos tardíos | **recalcular días pasados** automáticamente | snapshot con `lookback` de 7 días |
| `DELETE` físicos | **capturar borrados** | outbox + `APPLY AS DELETE` + conciliación |
| El buró cobra cada intento | **presupuesto duro** y sin reintentos automáticos | control de costo diario + `max_retries: 0` |
| La API de cobranzas cambia sin avisar | **validar completitud** | comparar contra `X-Total-Count` |
| "¿Por qué subió?" | **separar causas** (mezcla vs. tasa, economía vs. política) | tablas `caso_*` + escenario sellado |
| Todo tiene que poder borrarse y rehacerse | **infraestructura como código** | `up`/`down` con Terraform y bundles |

## El diseño en una imagen

![Arquitectura general](../arquitectura/img/01-general.png)

Leído de izquierda a derecha:

1. **Fuentes** (simuladas pero realistas): Postgres en Neon, API en Azure Container Apps, eventos en Event Hubs.
2. **Ingesta**: jobs de Python (empaquetados como wheel) que escriben archivos JSON en un *Volume* de Unity
   Catalog (zona *landing*), y un stream Kafka desde Event Hubs para los pagos en vivo.
3. **Lakehouse medallón** con Lakeflow (Spark Declarative Pipelines): bronze (crudo) → silver (limpio,
   deduplicado, estado actual) → gold (consumo).
4. **Snapshot diario de cartera** + **Metric View** con la mora oficial.
5. **Consumo**: dashboard AI/BI, alertas y **3 asistentes de Genie** (Riesgo, Cobranzas, DataOps).
6. **Plataforma**: Terraform (Azure), Declarative Automation Bundles (Databricks), GitHub Actions (CI/CD, up/down).

## Por qué datos simulados (y qué tiene de real)

Una fintech real no te da sus datos. En vez de usar un dataset de Kaggle (estático, limpio, sin problemas), el
proyecto **simula la empresa entera**, con dos ventajas:

- **Los problemas son reales**: duplicados, reversos, borrados, cambios de API, 429, timeouts. Kaggle no tiene eso.
- **Hay "verdad" para comparar**: el simulador sabe qué causó la suba de la mora (cambio de política, falla de un
  banco). El análisis tiene que descubrirlo sin mirar el código (escenario sellado con hash, capítulo 02).

Lo **real**: la economía. El riesgo de cada cliente depende de la actividad real de su rubro (EMAE sectorial de
INDEC) y del salario real (salarios / IPC), descargados de las APIs públicas de INDEC y BCRA.

## Principios que guían todas las decisiones

1. **Idempotencia en todos lados**: correr dos veces = correr una vez (extracción, pipeline, snapshot, deploy).
2. **Montos nunca en `float`**: `DECIMAL(18,2)` y strings en el JSON (el incidente #3 muestra por qué).
3. **Una definición, un dueño**: la mora la define Riesgo, vive en una Metric View y todo la consume de ahí.
4. **Todo como código**: infra, jobs, dashboards, permisos, asistentes de Genie y hasta el estado deseado.
5. **Fallar fuerte**: los controles de calidad cortan la corrida; un dato dudoso es peor que un dato tarde.
6. **Costo consciente**: serverless, schedules pausados en dev, presupuesto del buró, `down` al terminar.

## Construilo vos, paso a paso

1. **Escribí el problema en una frase** antes de tocar código ("la mora subió de 5,8 % a 9,2 % y nadie coincide en el número"). Guardalo en `docs/objetivo.md`.
2. **Listá las fuentes** y, para cada una, su defecto real (duplicados, borrados, cambios de API, costo). Esa tabla define qué técnicas vas a necesitar.
3. **Convertí cada dolor en un requisito verificable** (tabla "dolor → requisito → cómo se verifica"). Si no se puede verificar, no es un requisito.
4. **Escribí los contratos de datos** en `docs/contratos-de-datos/*.yml`: por fuente, esquema (con tipos: montos `DECIMAL(18,2)`), dueño, frecuencia, SLA de frescura y reglas. Se escriben **antes** del pipeline: el esquema de bronze sale de acá.
5. **Definí la métrica principal con su dueño** (`metricas.yml`): mora = saldo +30 días / saldo total, dueño Riesgo. Anotá las definiciones alternativas que existen (Cobranzas desde 1 día, por cantidad) para documentarlas, no para usarlas.
6. **Dibujá la arquitectura** (Excalidraw) de izquierda a derecha: fuentes → ingesta → bronze → silver → gold → consumo, y abajo la plataforma (Terraform, bundles, CI). Guardala en `docs/arquitectura/`.
7. **Escribí los principios** (idempotencia, nunca float, una definición, todo como código, fallar fuerte, costo) en el README: los vas a citar en cada decisión.
✅ Checkpoint: alguien que no sabe nada del proyecto lee `objetivo.md` + el diagrama y entiende qué se construye y por qué.

## Para entrevistas

> "Partí de un problema de negocio concreto —la mora subió y nadie se pone de acuerdo en el número— y lo traduje
> a requisitos verificables: una definición gobernada, idempotencia, captura de borrados, presupuesto del buró.
> Simulé la empresa para tener los problemas reales de las fuentes y una verdad contra la cual validar el análisis."
