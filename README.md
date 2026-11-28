# AndesCrédito: plataforma de datos de una fintech de microcréditos

**Azure · Databricks (Unity Catalog, Lakeflow Declarative Pipelines, Metric Views, Genie) · Postgres · Event Hubs · FastAPI · CI/CD con DABs + GitHub Actions**

> Proyecto de portfolio de **Mauricio Nahuel García** ([MauricioGarcia98](https://github.com/MauricioGarcia98)).
> La empresa es inventada. Los problemas, las fuentes y las fallas son los que pasan en producción.

![Arquitectura general](docs/arquitectura/img/01-general.png)

📐 [10 diagramas de arquitectura y diseño](docs/arquitectura/) · 📸 [Capturas](docs/capturas/) ·
🧭 [Paso a paso](Paso%20a%20paso.md) · 🧯 [Postmortems](docs/postmortems/) · 🎤 [Guía de entrevista](docs/entrevista.md)

---

## El problema de negocio

AndesCrédito presta entre **$100.000 y $1.500.000** a emprendedores y monotributistas desde una app y cobra
las cuotas por débito automático o transferencia. Tiene **~35.000 préstamos activos**.

**La mora subió del 6 % al 9 % en cuatro meses.** El directorio quiere saber por qué:

| Hipótesis | ¿Cómo se responde con los datos? |
|---|---|
| Los clientes nuevos son peores (originación más laxa) | Curvas de **cosecha**: mora 30+ sobre lo originado, al mismo mes en libros, por política |
| Un canal de cobro está fallando | **Débitos rechazados** por banco y motivo (`ERROR_ARCHIVO_DEBITO` vs. `FONDOS_INSUFICIENTES`) |
| Un segmento se deterioró | Mora por **actividad / segmento / provincia** desde la Metric View |

Además, **Riesgo y Cobranzas calculaban la mora distinto** y llevaban números que no coincidían. La plataforma
define **una** mora oficial (Metric View con dueño) que usan el dashboard y Genie.

Preguntas que responde:
1. ¿Qué cosechas se están deteriorando?
2. ¿A qué clientes llamar hoy para maximizar el recupero? (lista diaria priorizada por recupero esperado)
3. ¿Cuál es *la* mora oficial?

> Los datos simulados traen tres causas mezcladas (política v2 desde jun-2026, falla del débito automático de
> "Banco del Plata" desde sep-2026 y deterioro de gastronomía desde jul-2026). El análisis tiene que separarlas.

### Lo que muestran los datos

Corriendo el SQL real del pipeline con Spark local sobre los datos simulados (`scripts/local_lakehouse.py`):
la mora oficial pasa de **5,3 % (jul) a 9,6 % (hoy)**; las cosechas de la política v2 son peores **al mismo mes
en libros**; desde septiembre aparecen los débitos rechazados por error del banco; y gastronomía tiene la mora
más alta. La línea punteada es la "mora" que daba Genie contando préstamos (incidente #6).

![Análisis local](docs/capturas/11-analisis-local.png)

---

## Arquitectura

```mermaid
flowchart LR
  subgraph Empresa["Sistemas de AndesCrédito (simulados y vivos)"]
    APP[App de clientes] --> CORE[(Core de préstamos<br/>Postgres · Neon)]
    PROC[Procesador de pagos] -- webhook HMAC --> API[API de la empresa<br/>FastAPI · App Service]
    CC[Call center] --> API
    BURO[Buró de crédito<br/>API paga] --> API
    API --> EH[[Event Hubs 'pagos']]
  end

  subgraph DBX["Azure Databricks · Unity Catalog (andes_credito_dev / _prod)"]
    J1[extract_core<br/>incremental + outbox DELETE] --> VOL[(Volume raw.landing)]
    J2[extract_collections<br/>OAuth2 · cursor · 429] --> VOL
    J3[extract_bureau<br/>caché · presupuesto] --> VOL
    VOL -- Auto Loader --> B[bronze]
    EH -- Kafka --> B
    B --> S[silver<br/>AUTO CDC · idempotencia · ai_extract]
    S --> G[gold<br/>dim · pagos · promesas]
    S --> SNAP[gold.portfolio_snapshot<br/>reconstruido desde eventos]
    SNAP --> V[roll rates · cosechas<br/>priorización]
    SNAP --> MV{{Metric View<br/>mora oficial}}
    V --> QA[quality_checks<br/>conciliación · frescura]
  end

  CORE --> J1
  API --> J2
  API --> J3
  MV --> DASH[Dashboard Directorio]
  MV --> GR[Genie Riesgo]
  V --> GC[Genie Cobranzas]
  QA --> GD[Genie DataOps<br/>system tables + UC functions]
```

Diez diagramas Excalidraw editables (general, ingesta, medallion, snapshot y métricas, Genie e IA, CI/CD,
gobierno, incidentes, modelo de datos y orquestación): [`docs/arquitectura/`](docs/arquitectura/).

| Ingesta | Medallion |
|---|---|
| ![](docs/arquitectura/img/02-ingesta.png) | ![](docs/arquitectura/img/03-medallion.png) |
| **Genie e IA** | **Incidentes** |
| ![](docs/arquitectura/img/05-genie-e-ia.png) | ![](docs/arquitectura/img/08-incidentes.png) |

### Capas

| Capa | Qué hay | Decisión clave |
|---|---|---|
| **Fuentes** | Postgres (core), webhooks → Event Hubs (pagos), API REST con OAuth2 (cobranzas), API paga (buró), tickets | Cada fuente tiene un [contrato de datos](docs/contratos-de-datos/) con esquema, dueño y SLA |
| **Landing** | Volume `raw.landing` con JSONL escritos atómicamente | Los extractores no escriben tablas: dejan archivos y el pipeline es dueño de todo |
| **Bronze** | Streaming tables con **esquema explícito** (= contrato) y `_rescued_data` | Un cambio de esquema no rompe ni se pierde: queda rescatado y alertado |
| **Silver** | `AUTO CDC` (SCD1 + SCD2 de estados), `APPLY AS DELETE`, pagos por `payment_id`, `ai_extract` | Idempotencia por construcción, no por "ojalá no lleguen duplicados" |
| **Gold** | Snapshot diario de cartera, roll rates, cosechas, priorización, Metric View | El snapshot se **reconstruye desde eventos con timestamp**: un reverso tardío corrige el pasado |
| **Consumo** | Dashboard AI/BI, 3 alertas SQL, 3 Genie Agents | Genie lee la Metric View; las respuestas se evalúan antes de ir a prod |
| **Operación** | `quality_checks`, `ops.tickets`, funciones DataOps sobre `system.lakeflow.*` | El agente DataOps diagnostica fallas con herramientas gobernadas |

---

## Lo que hace que no sea "de juguete"

- **Fuentes vivas**: `generators/live.py` hace que la empresa funcione cada 5 minutos (originaciones, débitos,
  rechazos, reversos, gestiones del call center, cambios de datos de clientes).
- **Historia con señal**: 16 meses de historia simulada donde la mora sube por tres causas distintas.
- **6 incidentes de producción provocados** con scripts, cada uno con ticket de negocio, detección, fix con test,
  reproceso y [postmortem](docs/postmortems/).
- **Dev y prod separados**: catálogos `andes_credito_dev` / `andes_credito_prod`, deploy por CI/CD con aprobación manual a prod.
- **Gobierno**: máscaras de columna sobre PII (DNI, nombre, email, teléfono), permisos por grupo, Metric View con dueño.
- **Plata**: cada decisión responde algo que cuesta plata (mora, recupero, costo del buró, conciliación al centavo).
- **IA con sentido**: `ai_extract` para promesas de pago en texto libre; Genie sobre métricas gobernadas;
  agente DataOps con funciones de Unity Catalog como herramientas; evaluación automática de Genie.

### Incidentes

| # | Qué pasa | Cómo se ve | Fix | Postmortem |
|---|---|---|---|---|
| 1 | El procesador reenvía webhooks | Cuotas pagadas dos veces, mora artificialmente baja | Pagos agrupados por `payment_id` | [01](docs/postmortems/01-webhooks-duplicados.md) |
| 2 | Un reverso llega 3 días tarde | Cliente al día que no lo está | Snapshot desde eventos + ventana de 7 días | [02](docs/postmortems/02-reverso-tardio.md) |
| 3 | Montos en `double` | No cierra con contabilidad por centavos | `DECIMAL(18,2)` de punta a punta + conciliación | [03](docs/postmortems/03-montos-double.md) |
| 4 | Buró lento + reintentos sin control | Factura del buró x3 | Caché, 2 intentos, presupuesto, alerta | [04](docs/postmortems/04-buro-costo.md) |
| 5 | El core hace hard delete | Préstamos fantasma | Outbox de borrados + `APPLY AS DELETE` | [05](docs/postmortems/05-hard-delete.md) |
| 6 | Genie dice "12 %" y el dashboard "9 %" | Ticket del directorio | Metric View + instrucciones + benchmarks en CI | [06](docs/postmortems/06-genie-mora-incorrecta.md) |

Bonus: cambio de paginación de la API (detectado por `X-Total-Count`), rate limit 429 y token OAuth que vence.

---

## Genie Agents

| Agente | Usuarios | Fuentes | Ejemplo |
|---|---|---|---|
| **Riesgo** | Analistas de riesgo, directorio | `gold.mv_cartera`, `cosechas`, `roll_rates` | "Mostrame la mora a 6 meses por cosecha de 2026" |
| **Cobranzas** | Supervisores del call center | `priorizacion_cobranza`, `promesas_pago` | "¿Cuántas promesas se cumplieron esta semana por gestor?" |
| **DataOps** | Equipo de datos | `ops.*`, `system.lakeflow.*`, funciones UC | "¿Qué falló anoche?", "¿Qué tablas no se actualizaron hoy?" |

Los agentes son **código** (`src/genie/*.yml`): instrucciones, SQL de ejemplo y preguntas de evaluación con la
respuesta correcta. `scripts/deploy_genie.py` los despliega y `scripts/genie_eval.py` mide si responden bien
(bloquea el deploy a prod si alguna respuesta no coincide).

---

## Estructura del repo

```
├── databricks.yml               # bundle: targets dev / prod
├── resources/                   # pipeline, jobs, esquemas, volume, dashboard, alertas
├── src/
│   ├── andes_credito/           # librería: clientes HTTP (retry, OAuth2, cursor, presupuesto), extractores, reglas
│   ├── jobs/                    # tareas de los jobs (extracción, snapshot, calidad, SQL versionado)
│   ├── pipelines/transformations/{bronze,silver,gold}/   # Lakeflow Declarative Pipelines (SQL + Python)
│   ├── sql/                     # snapshot, vistas gold, Metric View, funciones UC, permisos
│   ├── genie/                   # Genie Agents como código
│   └── dashboards/              # dashboard AI/BI (generado por scripts/build_dashboard.py)
├── source_apis/                 # API de la empresa (FastAPI): cobranzas, buró, webhooks, caos
├── generators/                  # simulador de la empresa (seed + live) y chaos/ (incidentes)
├── infra/                       # Postgres DDL, scripts de Azure (deploy / destroy)
├── scripts/                     # Genie deploy/eval, tickets, dashboard, diagramas (kit de íconos), capturas, análisis local
├── tests/                       # unitarios, SQL con Spark local, integración con Postgres, bundle
├── docs/                        # arquitectura, contratos, runbooks, postmortems, guía de entrevista
└── .github/workflows/           # ci.yml (lint + tests + validate) · deploy.yml (dev auto, prod con aprobación)
```

---

## Correrlo

Guía completa con todos los comandos en orden: **[Paso a paso.md](Paso%20a%20paso.md)**.

En local (5 minutos, sin cuentas de nube):

```bash
make install
docker compose up -d postgres            # o un Postgres propio
cp .env.example .env && set -a && . ./.env && set +a
make seed                                # 16 meses de historia
make api &                               # API de la empresa en :8000
make live                                # la empresa "viva"
make test                                # unitarios + SQL con Spark local + integración
python scripts/local_lakehouse.py        # el SQL del pipeline con Spark local → gráfico de hallazgos
```

En la nube: Neon (core) → Azure (`infra/azure/deploy.sh`: Event Hubs, App Service, Key Vault, Databricks,
presupuesto) → `databricks bundle deploy -t dev` → `databricks bundle run andes_credito_bootstrap -t dev`.

---

## Tests

| Suite | Qué prueba |
|---|---|
| `test_rules.py` | buckets, días de atraso, mora por saldo vs. por cantidad, `float` prohibido |
| `test_http_clients.py` | backoff con `Retry-After`, tope de reintentos, OAuth2 que se renueva tras 401, cursor, detección de cambio de paginación, caché y presupuesto del buró |
| `test_sql_spark.py` | **el SQL real del repo** con Spark local: idempotencia de pagos, snapshot que reconstruye el pasado con reversos, paridad SQL ↔ Python |
| `test_integration.py` | Postgres real: seed, API (token, paginación, firma HMAC, costo del buró), extracción incremental, hard delete, ticks en vivo |
| `test_project_files.py` | bundle (archivos referenciados, sin reintentos del buró), dashboard (campos y grilla), Genie (formato del `serialized_space`), contratos y postmortems |

---

## Decisiones técnicas (y qué haría con 10× datos)

- **¿Por qué el snapshot no es una materialized view?** Porque es historia: necesito el estado de cada préstamo
  a cada fecha y poder **recalcular un rango** sin tocar el resto (`REPLACE WHERE`). Una MV recalcula todo o
  nada y no deja controlar la ventana de reproceso.
- **¿Por qué los extractores escriben archivos y no tablas?** El pipeline es dueño de todas las tablas, los
  archivos son replay-ables (reprocesar = volver a leer landing) y Auto Loader da exactly-once.
- **¿Por qué extracción por `updated_at` y no CDC por log?** Simple y suficiente a este volumen. Los borrados se
  resuelven con un outbox. Con 10× datos: **Lakeflow Connect** para PostgreSQL (replicación lógica).
- **¿Por qué Event Hubs Basic?** Es el más barato y habla Kafka. Retiene 1 día: el pipeline tiene que correr
  al menos una vez por día (está en el contrato). Con más volumen: Standard con Capture a ADLS.
- **Con un equipo de 5:** dueños por dominio (pagos, cartera, cobranzas), contratos validados en CI contra las
  fuentes, y los Genie Agents con dueño de negocio que aprueba cambios de instrucciones.

Preparación de entrevista (las 7 preguntas, respondidas con este proyecto): [docs/entrevista.md](docs/entrevista.md).
