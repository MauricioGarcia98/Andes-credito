# Próximo proyecto · "Rutas del Sur": plataforma de datos e IA de un operador logístico

> Plan completo para el segundo proyecto de portfolio. Mismo estándar que AndesCrédito (empresa simulada con
> defectos reales, datos públicos reales, todo como código, up/down con un botón, capturas reales, tutorial, ADRs,
> postmortems) pero **un nivel más difícil**: más herramientas (**dbt, Airflow**), más IA (**agentes que leen
> contratos, proponen acciones y se evalúan**) y un problema donde cada herramienta tiene un motivo de negocio.

---

## 1. La idea en una frase

Un operador logístico de última milla que **paga de más a sus transportistas y no sabe por qué entrega tarde**:
la plataforma concilia facturas en PDF contra entregas reales, mide el cumplimiento de cada contrato, explica las
demoras (¿transportista, zona, clima, promesa comercial?) y un agente de IA **prepara los reclamos de penalidades
con la cláusula del contrato como evidencia**, que una persona aprueba.

## 2. La empresa y el problema de negocio

**Rutas del Sur** entrega paquetes de e-commerce en AMBA, Córdoba, Rosario y Mendoza (~15.000 entregas/día) con
**8 transportistas tercerizados**, cada uno con su contrato (tarifas por zona y peso, SLA de entrega, penalidades).

El directorio tiene tres preguntas que nadie puede contestar con los datos actuales:

1. **"El costo por entrega subió 22 % en seis meses. ¿Por qué?"** (¿tarifas, mezcla de zonas, combustible, re-entregas,
   o nos facturan de más?)
2. **"Las entregas tarde pasaron de 8 % a 14 %. ¿De quién es la culpa?"** (¿transportista, clima, el depósito que
   despacha tarde, o comercial que promete plazos imposibles?)
3. **"¿Cuánto le podemos reclamar a cada transportista por incumplir el SLA, según su contrato?"** (hoy se hace a
   mano con Excel y se reclama el 10 % de lo que corresponde)

La pregunta 3 es **plata que se pierde todos los meses** y es la que justifica la IA.

## 3. Fuentes (simuladas, con defectos reales)

| Sistema | Tecnología | Cómo se accede | Defectos que tiene que manejar la plataforma |
|---|---|---|---|
| **OMS** (órdenes) | Postgres (Azure Flexible Server) | **CDC por replicación lógica** (Lakeflow Connect) | órdenes que cambian de dirección; cancelaciones tardías; `DELETE` |
| **WMS** (depósito) | SQL Server (Azure SQL) | CDC nativo de SQL Server | despachos con hora local mal cargada (sin zona horaria) |
| **Tracking GPS** | app de los choferes | eventos a **Event Hubs** (miles/min) | eventos desordenados, duplicados, GPS que salta 50 km, celulares sin señal que mandan todo junto |
| **Portales de transportistas** | cada uno distinto | **SFTP con CSV/Excel** (3), **API REST** (3), **mail con PDF** (2) | columnas que cambian de nombre, Excel con celdas combinadas, encoding Latin-1 |
| **Facturas de transportistas** | PDF escaneados | archivos en un storage | sin estructura; montos con formato argentino; facturas duplicadas |
| **Contratos** | PDF (20-40 páginas c/u) | SharePoint simulado (storage) | cláusulas de SLA y penalidades redactadas distinto en cada contrato; adendas |
| **Reclamos de clientes** | WhatsApp / mail | API de mensajería | texto libre, audios transcriptos, sarcasmo, varios temas en un mensaje |
| **ERP** (contabilidad) | export nocturno | archivo | cierre contable que no coincide con operaciones |

## 4. Datos públicos reales (lo que hace creíble el análisis)

| Dato | Fuente | Para qué |
|---|---|---|
| Clima histórico y pronóstico por ciudad | Open-Meteo (API abierta) / SMN | ¿las demoras coinciden con lluvia? (con control por zona y día) |
| Precio del gasoil por provincia | Secretaría de Energía (datos abiertos) | ¿el aumento de costo es combustible? (cláusulas de ajuste) |
| Inflación (IPC) | INDEC | ajuste de tarifas por contrato |
| Feriados nacionales y provinciales | API de feriados | demanda y capacidad |
| Calendario de eventos de e-commerce (Hot Sale, Cyber Monday) | público | picos de volumen |

## 5. Arquitectura y por qué cada herramienta

```
 Fuentes                     Orquestación (Airflow)                       Azure Databricks (Unity Catalog)
 ─────────                   ──────────────────────                       ─────────────────────────────────
 OMS Postgres ─CDC──────────────────────────────────────────────▶ Lakeflow Connect ─┐
 WMS SQL Server ─CDC────────────────────────────────────────────▶ Lakeflow Connect ─┤
 GPS ─▶ Event Hubs ─Kafka───────────────────────────────────────▶ streaming bronze ─┤
 SFTP / API / mail ─▶ Airflow (sensores, descarga, validación) ─▶ landing (Volume) ─┤──▶ BRONZE ─▶ SILVER (Lakeflow)
 PDF facturas y contratos ─▶ Volume ─▶ ai_parse_document ───────────────────────────┘          │
                                                                                               ▼
                                 Airflow dispara ─▶ dbt (gold: marts, tests, contratos, docs) ─▶ GOLD
                                                                                               │
          ┌────────────────────────────────────────────────────────────────────────────────────┤
          ▼                    ▼                        ▼                         ▼             ▼
   Metric Views        Genie Agents          Knowledge Assistant        Supervisor Agent    Delta Sharing
   (costo, SLA)        (operaciones)         (contratos PDF)            (reclamos)          (a transportistas)
                                                                          │
                                                       Databricks App + Lakebase (aprobación humana, write-back)
```

| Herramienta | Por qué (motivo de negocio) | Por qué no la alternativa |
|---|---|---|
| **Airflow** (3.x, en AKS con el Helm chart oficial o Astronomer) | hay que orquestar **sistemas fuera de Databricks**: sensores de SFTP, mails con adjuntos, APIs de 8 transportistas con horarios distintos, reintentos por proveedor, y recién después disparar Databricks y dbt | Lakeflow Jobs alcanza cuando todo vive en Databricks (como en AndesCrédito); acá la mitad del trabajo es afuera. ADF es más limitado para lógica en Python y testing |
| **dbt** (dbt-databricks, en un job de Databricks disparado por Airflow, o con Astronomer Cosmos) | la capa gold la mantienen **analistas**: modelos SQL con tests (`unique`, `relationships`, `accepted_values`), **model contracts**, documentación y linaje navegable, revisión por PR | Lakeflow sigue para bronze/silver (streaming, CDC, Kafka) donde dbt no llega; usar dbt para todo obligaría a reimplementar streaming |
| **Lakeflow Connect** | CDC real por log de Postgres y SQL Server, sin carga extra en las bases y capturando `DELETE` | el `updated_at` de AndesCrédito no escala a 15.000 órdenes/día con cambios de dirección |
| **Lakeflow Declarative Pipelines** | GPS en streaming (dedupe, watermark, eventos tardíos), AUTO CDC | — |
| **`ai_parse_document` + `ai_extract`** | convertir **facturas PDF** en filas para conciliarlas contra entregas reales (detectar sobrefacturación) | OCR externo = otro servicio, otro contrato y los datos salen de la plataforma |
| **Knowledge Assistant** (Agent Bricks) | responder sobre **contratos** con citas a la cláusula exacta ("¿qué penalidad tiene Transportes Norte por entrega tarde en AMBA?") | un RAG artesanal con Vector Search: más código y sin evaluación integrada |
| **Supervisor Agent** | combinar datos (Genie) + contratos (Knowledge Assistant) + cálculo (función de UC) para **preparar un reclamo** | un solo agente con todo mezcla responsabilidades y es imposible de evaluar |
| **Databricks App + Lakebase** | la persona de Compras **aprueba o rechaza** cada reclamo propuesto; la decisión se guarda (write-back) y alimenta la evaluación | un dashboard no permite acciones; una app externa duplicaría permisos |
| **Delta Sharing** con filtros de fila | compartir con **cada transportista solo sus datos** de cumplimiento (transparencia → menos discusiones) | mandar Excel por mail (desactualizado, sin control) |
| **MLflow 3** (evaluación y monitoreo de agentes) | medir si el agente de reclamos **acierta montos y cita la cláusula correcta**, antes y después de cada cambio | probar a mano |
| **Terraform** | toda Azure + **Unity Catalog a nivel cuenta** (provider `databricks`): metastore, external locations, catálogos, grupos | — |
| **GitHub Actions + OIDC** | CI/CD sin secretos, up/down GitOps (como AndesCrédito) | — |

## 6. Las piezas de IA (cada una con un motivo de plata)

| # | Pieza | Qué hace | Cómo se mide que sirve |
|---|---|---|---|
| 1 | **Conciliación de facturas con IA** | `ai_parse_document` lee la factura PDF → `ai_extract` saca líneas (fecha, guía, zona, peso, monto) → se cruza con entregas reales | % de facturas conciliadas automáticamente; **$ de sobrefacturación detectada** |
| 2 | **Clasificación de reclamos** | `ai_classify` + `ai_extract` sobre WhatsApp: motivo (demora, daño, no entregado, chofer), guía, sentimiento | precisión contra 300 reclamos etiquetados a mano |
| 3 | **Asistente de contratos** | Knowledge Assistant sobre los 8 contratos + adendas, con citas | benchmark de 50 preguntas con la cláusula correcta |
| 4 | **Agente de reclamos** (lo distintivo) | Supervisor: (a) Genie calcula entregas fuera de SLA por transportista y mes, (b) Knowledge Assistant trae la cláusula y la fórmula de penalidad, (c) una **función de UC** calcula el monto, (d) arma el borrador del reclamo con evidencia | **monto propuesto vs. monto correcto** (la verdad sale del simulador), % aprobado por la persona, citas correctas |
| 5 | **Genie operaciones** | "¿por qué subió el costo por entrega?" sobre Metric Views de costo y SLA | benchmark con respuestas conocidas (como AndesCrédito) |
| 6 | **Pronóstico de volumen** | `ai_forecast` por ciudad para dimensionar transportistas en Hot Sale | error del pronóstico vs. realidad (backtest) |

**Regla del proyecto:** ninguna pieza de IA entra si no tiene (a) una métrica de negocio y (b) una evaluación
automática. Nada de "le agregué un chatbot".

**Lo poco común:** un agente que **propone una acción con plata** (un reclamo), con **evidencia citada**, que una
persona aprueba en una app, y cuyas decisiones vuelven como datos de evaluación (*human-in-the-loop* con
feedback). Casi ningún portfolio muestra el ciclo completo: datos → agente → acción → aprobación → evaluación.

## 7. El escenario sellado (para validar el análisis)

Igual que AndesCrédito, el simulador sortea en secreto 2-4 causas entre 7 y publica el hash:

1. Un transportista **sobrefactura** re-entregas que no hizo.
2. Comercial cambia la **promesa de entrega** de 72 h a 48 h en Córdoba.
3. El depósito de Rosario **despacha tarde** por falta de personal (turno noche).
4. **Lluvias** reales (no sorteadas: vienen de Open-Meteo) → el análisis tiene que separarlas.
5. Un transportista **reemplaza choferes** (más "no estaba en el domicilio" falsos).
6. Cambio de **mezcla de zonas** (más entregas en zonas caras) → efecto mezcla en el costo.
7. **Ajuste por gasoil** aplicado mal (con el IPC en vez del precio del gasoil).

## 8. Incidentes provocados (con test, postmortem y runbook)

| # | Incidente | Qué enseña |
|---|---|---|
| 1 | GPS de un chofer sin señal manda 3 horas de eventos juntos | watermarks y eventos tardíos en streaming |
| 2 | Un transportista cambia el nombre de 2 columnas del CSV | contratos de datos que rompen la CI / `_rescued_data` |
| 3 | La misma factura llega dos veces (una escaneada torcida) | dedupe semántico de documentos |
| 4 | El WMS guarda horas sin zona horaria y cambia el horario de verano de un país vecino | timestamps y zonas horarias |
| 5 | El Knowledge Assistant cita una cláusula **derogada por una adenda** | versionado de documentos y evaluación de agentes |
| 6 | El agente de reclamos propone un monto x10 por un error de unidades | guardrails (topes, validación con función determinística) y aprobación humana |
| 7 | Airflow reintenta una descarga del portal y la procesa dos veces | idempotencia entre orquestador y lakehouse |
| 8 | dbt: un `relationships` test falla en prod por entregas de un transportista nuevo | tests de dbt como red de seguridad |

## 9. Gobierno y seguridad (más difícil que AndesCrédito)

- **Unity Catalog con ABAC**: tags `pii`, `contrato_confidencial` y políticas por tag (no máscara por columna).
- **Row filters**: cada transportista ve solo lo suyo (en Delta Sharing y en la app).
- **Tres dominios** con su catálogo: `operaciones`, `finanzas`, `comercial` (mesh liviano).
- Contratos de datos **ejecutables** en la CI entre dominios.
- Auditoría con `system.access` y costo por dominio con `system.billing` + tags.

## 10. Plataforma, CI/CD y operación

- **Terraform**: Azure (Postgres Flexible, Azure SQL, Event Hubs, ADLS, Key Vault, AKS para Airflow, Container Apps
  para las APIs simuladas) + **provider `databricks`** a nivel cuenta (metastore, catálogos, grupos, external locations).
- **Bundles** para Databricks (pipelines, jobs, Metric Views, app, agentes); **dbt** en su propio proyecto con CI
  (`dbt build` contra un esquema efímero por PR).
- **Airflow**: DAGs testeados (`pytest` + `airflow dags test`), conexiones desde Key Vault (secrets backend).
- **up/down** con un botón y GitOps (`infra/estado.yml`), datos determinísticos, capturas automáticas (incluido el
  portal de Azure y la UI de Airflow).
- **SLOs**: frescura por tabla, % facturas conciliadas, latencia GPS → tablero de SLOs con alertas.

## 11. Entregables de documentación (el estándar)

| Documento | Contenido |
|---|---|
| README | problema, capturas reales arriba de todo, arquitectura, resultados del análisis ciego |
| `docs/tutorial/` | 15-20 capítulos "construilo desde cero" con código real, decisiones, capturas y errores reales |
| `docs/decisiones-tecnicas.md` | ADRs (contexto, opciones, decisión, trade-offs, cuándo lo cambiaría) + análisis 10x |
| `docs/guia-paso-a-paso.md` | levantar todo con capturas reales del portal de Azure, Airflow, Databricks y GitHub |
| `docs/casos/` | cada pregunta ambigua resuelta, con el análisis a ciegas y la revelación |
| `docs/postmortems/`, `docs/runbooks/` | uno por incidente |
| `docs/evaluacion-ia.md` | métricas de cada pieza de IA, benchmarks y resultados (incluido lo que salió mal) |
| `docs/entrevista.md` | 120+ preguntas con respuestas |
| Diagramas | Excalidraw editables, uno por capa + "por qué cada herramienta" |

## 12. Fases (orden de construcción)

| Fase | Entregable | Semana |
|---|---|---|
| 0 | Repo, devcontainer, CI, Terraform base, up/down vacío | 1 |
| 1 | Simulador (OMS, WMS, GPS, transportistas, facturas PDF, contratos PDF, reclamos) + escenario sellado | 2-3 |
| 2 | Ingesta: Lakeflow Connect (CDC), Event Hubs, Airflow (SFTP/API/mail) | 4-5 |
| 3 | Bronze/silver en Lakeflow; gold en dbt con tests y contratos | 6-7 |
| 4 | Metric Views, dashboard, Genie operaciones + benchmark | 8 |
| 5 | IA de documentos: parse de facturas + conciliación; Knowledge Assistant de contratos | 9-10 |
| 6 | Supervisor Agent de reclamos + Databricks App + Lakebase + evaluación MLflow | 11-12 |
| 7 | Delta Sharing, ABAC, incidentes, postmortems | 13 |
| 8 | Análisis ciego, revelación, documentación, capturas, tutorial | 14-15 |

## 13. Criterios de aceptación ("está terminado cuando…")

- [ ] `up` levanta todo desde cero en < 1 hora y `down` deja Azure en cero.
- [ ] Costo por entrega y % tarde dan **igual** en el dashboard, en la Metric View y en Genie.
- [ ] ≥ 95 % de las facturas PDF conciliadas automáticamente; la sobrefacturación sorteada se detecta.
- [ ] El agente de reclamos propone montos con error < 2 % contra la verdad del simulador y cita la cláusula
      correcta en ≥ 90 % de los casos (MLflow).
- [ ] Ningún reclamo sale sin aprobación humana; las decisiones quedan en Lakebase y vuelven a la evaluación.
- [ ] Cada transportista ve solo sus datos por Delta Sharing.
- [ ] El análisis ciego identifica las causas sorteadas (y documenta lo que no encontró).
- [ ] Tutorial, ADRs, postmortems y capturas reales completos.

## 14. Costo estimado

| Recurso | Aproximado |
|---|---|
| Azure fijo mientras está prendido (Postgres + SQL + Event Hubs + AKS chico + Container Apps) | USD 4-8/día |
| Databricks (trial y después serverless por uso; AI Functions y agentes por uso) | variable: medir con `system.billing` |
| Un ciclo completo up → capturas → down | ~USD 5-10 |

Mismo principio: **`down` siempre**, presupuesto con alertas, schedules pausados en dev.

## 15. Riesgos y cómo mitigarlos

| Riesgo | Mitigación |
|---|---|
| Features nuevas de Databricks (Agent Bricks, Lakebase, Metric Views) cambian o no están en la región | verificar disponibilidad en la región antes de la fase 5; plan B documentado (Vector Search + agente propio) |
| AKS + Airflow agrega costo y operación | Airflow en docker-compose para desarrollo; AKS solo durante `up` |
| Los PDFs simulados son demasiado "limpios" | generarlos con ruido real: escaneo torcido, sellos, tablas partidas entre páginas |
| El proyecto crece demasiado | las fases 0-4 ya son un proyecto completo; 5-7 son el diferencial |

## 16. Cómo se contaría en una entrevista

> "Construí la plataforma de datos de un operador logístico que pagaba de más a sus transportistas. Ingesta CDC con
> Lakeflow Connect, GPS en streaming desde Event Hubs, portales de transportistas orquestados con Airflow, silver
> en Lakeflow y gold en dbt con tests y contratos. Lo distintivo: la IA lee las facturas en PDF y las concilia
> contra las entregas reales, y un agente supervisor combina Genie, un asistente de contratos y una función de
> cálculo para proponer reclamos de penalidades con la cláusula como evidencia. Una persona aprueba en una
> Databricks App y esas decisiones alimentan la evaluación del agente en MLflow. Recuperamos [X] por mes en el
> escenario simulado, y todo se levanta y se borra con un botón."
