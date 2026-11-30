# AndesCrédito explicado de punta a punta

> Para leer en 15 minutos. Si tenés 1 minuto: [objetivo.md](objetivo.md). Si querés los diagramas:
> [arquitectura/](arquitectura/README.md).

## 1. La idea en una frase

Armé la plataforma de datos completa de una fintech de microcréditos inventada pero realista, la hice funcionar
en la nube como lo haría una empresa (Azure + Databricks + Neon, todo como código y con CI/CD), la rompí a
propósito seis veces para resolver incidentes reales, y la usé para contestar preguntas de negocio ambiguas, con
y sin inteligencia artificial, sin hacer trampa con los datos.

## 2. La empresa y el problema

**AndesCrédito** presta montos chicos (de $100.000 a $1.000.000, hasta $1.200.000 con la política laxa) a comerciantes y trabajadores independientes de
Argentina, a 6-18 cuotas. Tiene ~35.000 préstamos vigentes.

El problema: **la mora subió de 5,4 % a 9,2 % en cuatro meses** y el directorio quiere saber por qué, cuánto va a
perder y qué hacer. Cada área tiene su número: Cobranzas dice 13 %, Riesgo dice 9 %, el dashboard viejo dice otra
cosa, y alguien le preguntó a una IA y le dio 5,8 %. Además los datos llegan de cinco sistemas distintos, con
duplicados, borrados y errores.

Lo que hace falta es lo que hace un equipo de datos en una empresa real:
1. **Traer los datos** de todos los sistemas sin perder ni duplicar nada.
2. **Ordenarlos** en una sola versión confiable (la arquitectura medallón).
3. **Definir las métricas una sola vez** (¿qué es "mora"?).
4. **Contestar preguntas** con análisis serio, y darle a la gente una IA que conteste bien.
5. **Operarlo**: controles de calidad, alertas, incidentes, postmortems.
6. **Que se pueda volver a armar** desde cero con un botón.

## 3. ¿Por qué datos simulados y qué tiene de real?

Ninguna empresa publica sus datos de préstamos, así que la empresa es un **simulador** en Python
(`generators/`) que genera 16 meses de historia y después sigue "viva" cada 5 minutos. Para que el análisis no
esté arreglado:

- **Escenario ciego:** el simulador sorteó en secreto qué le pasó a la empresa y publicó solo el hash SHA-256 del
  sorteo. Analicé los datos sin saber las causas, commiteé las conclusiones y recién después revelé el escenario
  y verifiqué el hash ([caso 09](casos/09-analisis-ciego-y-revelacion.md)).
- **Datos reales:** la economía es real: inflación, salarios y actividad por sector del **INDEC** y tasas del
  **BCRA**, descargados de sus APIs públicas. El simulador las usa y el lakehouse las ingiere.
- **Problemas reales:** los defectos de los datos (webhooks repetidos, reversos tardíos, borrados físicos,
  montos con decimales, timeouts del buró) son los que aparecen en cualquier fintech.

Resultado del análisis ciego: encontré las dos causas internas sorteadas (un recorte del equipo de cobranzas en
febrero y una política de aprobación más laxa desde abril) y su orden de importancia. Con contrafactuales
(misma semilla, sacando una causa por vez) medí cuánto aportó cada una.

## 4. La arquitectura, capa por capa

![Arquitectura general](arquitectura/img/01-general.png)

### 4.1 Los sistemas de la empresa (de dónde salen los datos)

| Sistema | Qué es | Dónde corre | Problema típico que trae |
|---|---|---|---|
| Core de préstamos | Postgres con clientes, solicitudes, préstamos y cuotas | **Neon** | borrados físicos, cambios de esquema |
| Procesador de pagos | manda un webhook por cada débito, transferencia o reverso | → API → **Event Hubs** | manda el mismo pago dos veces; reversos días después |
| Call center | gestiones de cobranza con notas en texto libre | API de cobranzas (OAuth2, paginada) | paginación que cambia, rate limit |
| Buró de crédito | informe por DNI, $350 cada consulta | API externa | timeouts que hacen reintentar y pagar dos veces |
| INDEC / BCRA | series económicas reales | APIs públicas | — |

La **API de la empresa** (FastAPI en Azure Container Apps) recibe los webhooks firmados con HMAC, los publica en Event
Hubs y expone las APIs de cobranzas y buró.

### 4.2 Ingesta (traer los datos sin perder ni duplicar)

- **Core:** extracción incremental por `updated_at` con solapamiento, más una tabla *outbox* que registra los
  borrados (si no, un `DELETE` en el core es invisible para el lakehouse). Una tabla de control con conteos y sumas
  permite conciliar.
- **Pagos:** en tiempo real desde Event Hubs (protocolo Kafka) y, para la historia, desde archivos.
- **APIs:** clientes con OAuth2, paginación por cursor, reintentos con *backoff* y verificación de que se leyó la
  cantidad que la API dice tener (si no, la extracción falla y el *watermark* no avanza).
- Todo cae primero como archivos **JSONL inmutables** en un Volume de Unity Catalog (`raw.landing`).

### 4.3 La arquitectura medallón

![Medallón explicado](arquitectura/img/13-medallon-explicado.png)

Un solo pipeline de **Lakeflow Declarative Pipelines** publica tres capas, cada una con un trabajo:

| Capa | Qué guarda | Regla | Para qué |
|---|---|---|---|
| **Landing** | los archivos tal cual llegaron | nunca se modifica | reprocesar todo desde cero |
| **Bronze** | una fila por registro recibido + metadatos de ingesta | no se limpia ni se deduplica; sí se validan claves | auditoría: "¿qué nos mandaron?" |
| **Silver** | la verdad de cada entidad (un préstamo, una cuota, un pago) | idempotente, montos en DECIMAL, borrados aplicados, PII enmascarada | base confiable |
| **Gold** | tablas del negocio: snapshot diario, pagos diarios, cosechas, priorización | una definición por métrica | dashboard, Genie, alertas |

Técnicas clave: **AUTO CDC** (aplica inserts, updates y deletes en orden, también SCD tipo 2 para la historia de
estados), **expectations** (reglas de calidad dentro del pipeline), **`ai_extract`** (saca fecha y monto de la nota
libre del gestor: "promete pagar $45.300 el viernes") y **máscaras de columna** sobre DNI, nombre y teléfono.

El **snapshot diario** (`gold.portfolio_snapshot`, 8,3 millones de filas) es el estado de cada préstamo en cada
fecha, reconstruido desde los eventos: así se puede calcular la mora de cualquier día pasado de forma exacta, y
reprocesar los últimos 7 días cuando llega un reverso tardío.

La **Metric View** `gold.mv_cartera` define la mora oficial **una sola vez** (saldo con más de 30 días de atraso /
saldo vigente). El dashboard y Genie leen de ahí.

### 4.4 Gobierno y seguridad

- **Unity Catalog:** un catálogo por entorno (`andes_credito_dev`, `andes_credito_prod`), esquemas por capa,
  permisos por grupo (riesgo, cobranzas, directorio, ingeniería), linaje automático.
- **PII:** máscaras de columna; solo `pii_readers` ve DNI y teléfono completos. Gold y Genie nunca ven PII.
- **Secretos:** Azure Key Vault es la única fuente; ni el repo ni los logs tienen claves.
- **Almacenamiento:** las tablas viven en un storage ADLS Gen2 nuestro, al que Databricks accede con una identidad
  administrada (Access Connector), sin claves.

### 4.5 Orquestación y operación

Tres jobs serverless (`bootstrap`, `hourly`, `reprocess_snapshot`). La corrida horaria extrae, corre el pipeline,
actualiza el snapshot y ejecuta **38 controles de calidad** (conciliación con el core, unicidad, frescura contra
SLA, *schema drift*, costo del buró, sanidad de la mora). Un FAIL corta el job y avisa; un WARN queda registrado y
el agente DataOps de Genie lo puede consultar.

## 5. Por qué cada tecnología

![Por qué cada tecnología](arquitectura/img/15-por-que-cada-tecnologia.png)

Los motivos de fondo:

- **Databricks** porque en un solo lugar resuelve ingesta en streaming con CDC declarativo, SQL, IA sobre los datos
  y gobierno con permisos y linaje. Sin él harían falta 4-5 herramientas (Airflow, un warehouse, un catálogo, una
  herramienta de BI, un servicio de LLM) y sus integraciones.
- **Azure** porque es la nube más usada por bancos y fintechs de la región, y Azure Databricks se integra nativo con
  Entra ID, Key Vault y ADLS.
- **Neon** para el core porque es Postgres real, gratis, se crea por API en segundos y se apaga solo: ideal para un
  sistema que se levanta y se borra.
- **GitHub Actions con OIDC** porque despliega sin guardar ninguna contraseña de Azure.
- **Todo como código** (Terraform para Azure, bundles para Databricks, Genie en YAML) porque así cada cambio se
  revisa en un PR, se prueba en CI y se puede recrear.

## 6. Dónde corre y cómo se levanta

![Plataforma en Azure](arquitectura/img/12-plataforma-azure.png)

Todo Azure vive en **un solo resource group** (Container Apps, Event Hubs, Key Vault, storage, Access Connector,
Databricks) y lo crea **Terraform** (`infra/terraform/`): el código describe cada recurso, `apply` crea solo lo que
falta y `destroy` borra exactamente lo que creó. El estado de Terraform se guarda en un storage aparte. Unity Catalog vive a nivel cuenta. Neon está en Virginia (aws-us-east-1), la misma zona geográfica que eastus2.

![Up / down](arquitectura/img/14-reproducible-up-down.png)

Un workflow de GitHub (`plataforma.yml`) **levanta todo en ~1 hora y lo borra en 15 minutos**, siempre con los
mismos datos (el generador es determinístico). Guía: [plataforma.md](plataforma.md).

**CI/CD** ([diagrama 06](arquitectura/img/06-cicd-y-entornos.png)): cada PR corre lint, 60 tests (unitarios, SQL
con Spark local, integración con Postgres) y valida el bundle. Merge a `main` despliega dev; prod requiere
aprobación manual y la **evaluación de Genie** bloquea el deploy si una respuesta de referencia no coincide.

## 7. Seis incidentes de producción (provocados a propósito)

Cada uno tiene script que lo provoca, ticket, investigación, fix con test, reproceso y
[postmortem](postmortems/README.md):

| # | Qué pasó | Qué se rompía | Cómo quedó resuelto |
|---|---|---|---|
| 1 | El procesador reenvió webhooks | cuotas pagadas dos veces | silver agrupa por `payment_id` |
| 2 | Reversos que llegan días después | mora del pasado mal calculada | snapshot reconstruido desde eventos + reproceso de 7 días |
| 3 | Montos sumados en `float` | centavos de diferencia con el core | DECIMAL en todo el camino + conciliación |
| 4 | Timeouts del buró | se pagaba dos veces cada consulta | caché por DNI + control de costo diario |
| 5 | Borrado físico en el core | préstamos fantasma en el lakehouse | outbox de borrados + `APPLY AS DELETE` |
| 6 | Genie contestó otra mora que el dashboard | el directorio recibió dos números | Metric View + instrucciones + evaluación en CI |

El 6 lo reproduje en vivo: sin definiciones, Genie respondió **5,82 %** (promedió todas las fechas); con la
Metric View, **9,2 %**. No era el error que yo había previsto, y esa es la lección: la defensa no es adivinar cómo
va a fallar la IA, son las definiciones y las pruebas automáticas.

## 8. Los casos de negocio (las preguntas ambiguas)

Cada caso en [casos/](casos/README.md) tiene la pregunta como la haría el directorio, por qué es ambigua, el
análisis en SQL, la conclusión y lo que contestó Genie.

| Pregunta | Lo que dicen los datos |
|---|---|
| ¿Por qué subió la mora? | No fue la mezcla de clientes: empeoró la tasa dentro de los segmentos. Primero un recorte de cobranzas (febrero), después la política laxa (abril). La economía suma poco. |
| ¿Cuál es la mora? | Depende de la definición: 9,2 % oficial (saldo +30 días); 13,2 % "de cobranzas" (desde 1 día). |
| ¿Conviene aprobar scores bajos? | Debajo de 540 el margen esperado después de pérdidas y fondeo es −1,0 %. |
| ¿El banco nos falla? | No: los rechazos son por fondos insuficientes del cliente. |
| ¿Las promesas de pago sirven? | Quien promete paga más, pero eso es correlación: hace falta un experimento. |
| ¿Cuánto vamos a perder? | Depende del horizonte: hay que preguntarlo. |
| ¿La lista de cobranza funciona? | Sí: el backtest muestra el recupero cayendo del decil 1 al 10. |
| ¿Es la inflación? | No: la mora sube en todos los rubros, también donde la actividad no cae. |

## 9. Genie: la IA que contesta preguntas

Tres agentes como código ([`src/genie/`](../src/genie/)): **Riesgo**, **Cobranzas** y **DataOps**. Cada uno tiene
instrucciones (qué significa cada término, cuándo preguntar en vez de suponer), SQL de ejemplo y preguntas de
evaluación con la respuesta exacta.

Resultado real: **10/10** en las preguntas de evaluación. En las ambiguas acertó de entrada 5, corrigió 3 después de
mejorar las instrucciones, y en "¿por qué subió la mora?" quedó **parcial**: identifica la política nueva pero no
separa causas como un analista. Lo dejo dicho en vez de esconderlo: la IA sirve para el "cuánto" y para preguntas
con el análisis ya armado; el "por qué" abierto sigue necesitando una persona.

## 10. Qué demuestra este proyecto

| Habilidad | Dónde se ve |
|---|---|
| Ingeniería de datos (batch + streaming, CDC, idempotencia) | `src/pipelines/`, `src/andes_credito/extract/`, incidentes 1, 2, 5 |
| Modelado y métricas | snapshot, Metric View, cosechas, roll rates |
| Calidad y operación | 38 controles, alertas, tickets, postmortems |
| Gobierno y seguridad | Unity Catalog, máscaras, Key Vault, OIDC |
| Cloud e infraestructura como código | `infra/`, `databricks.yml`, `plataforma.yml` |
| CI/CD y testing | `ci.yml`, `deploy.yml`, 60 tests |
| Análisis de negocio honesto | escenario ciego, contrafactuales, casos |
| IA aplicada con criterio | `ai_extract`, Genie con evaluación, incidente 6 |
| Comunicación | diagramas, casos, este documento |

## 11. Límites (lo que no es)

- Los datos de la empresa son simulados (la economía no). Los números del negocio son del escenario, no de una
  fintech real.
- Corre en una suscripción personal: dev y prod comparten workspace; en una empresa irían en workspaces separados.
- Los grupos de Free Edition no son principales de Unity Catalog: ahí los permisos quedaron en modo *best-effort*.
  En Azure Databricks funcionan completos.

## 12. Cómo recorrer el repo

| Si sos… | Empezá por |
|---|---|
| Reclutador/a | este documento → [capturas](capturas/README.md) → [diagrama general](arquitectura/img/01-general.png) |
| Alguien de negocio | [casos](casos/README.md) → [análisis ciego](casos/09-analisis-ciego-y-revelacion.md) |
| Data engineer | [arquitectura](arquitectura/README.md) → `src/` → [postmortems](postmortems/README.md) → `tests/` |
| Quien quiera levantarlo | [plataforma.md](plataforma.md) |
