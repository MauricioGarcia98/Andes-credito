# AndesCrédito · Plataforma de datos de una fintech de microcréditos

**Azure · Databricks** (Unity Catalog, Lakeflow Declarative Pipelines, Metric Views, Genie, AI Functions) **·
Terraform · Event Hubs (Kafka) · Container Apps · Postgres (Neon) · FastAPI · GitHub Actions (OIDC, GitOps)**

> Proyecto de portfolio de **Mauricio Nahuel García** ([MauricioGarcia98](https://github.com/MauricioGarcia98)).
> La empresa es inventada; las fuentes, los problemas y las fallas son los de producción. **Todo lo de este README
> corrió de verdad en Azure**: las capturas las sacó la propia plataforma y después se borró todo con un botón.

![Dashboard real en Azure Databricks](docs/capturas/azure/34-ui-dashboard.png)

| 📘 Aprender | 🧠 Entender | 🚀 Correrlo | 🎤 Entrevista |
|---|---|---|---|
| **[Tutorial desde cero (15 capítulos)](docs/tutorial/)** | **[Decisiones técnicas y qué cambiaría a 10x](docs/decisiones-tecnicas.md)** | **[Levantar todo desde cero (clic por clic)](docs/tutorial/15-levantar-desde-cero.md)** | [120 preguntas de entrevista](docs/entrevista-100-preguntas.md) |
| [Explicación completa](docs/explicacion-completa.md) | [8 casos de negocio ambiguos](docs/casos/) | [Guía visual](docs/guia-paso-a-paso.md) · [Up/down](docs/plataforma.md) | [Guía de entrevista](docs/entrevista.md) |
| [Diagramas (15)](docs/arquitectura/) · [Publicar en otro repo](docs/publicar-en-otro-repo.md) | [Análisis ciego y revelación](docs/casos/09-analisis-ciego-y-revelacion.md) | [Accesos necesarios](docs/accesos.md) | [Postmortems](docs/postmortems/) · [Runbooks](docs/runbooks/) |

---

## El problema

AndesCrédito presta entre **$100.000 y $1.500.000** a monotributistas, emprendedores y pymes. **La mora subió de
5,8 % a 9,2 % en cuatro meses** y nadie se pone de acuerdo ni en el número: Riesgo mide saldo con más de 30 días,
Cobranzas desde el día 1 y el dashboard viejo contaba préstamos. Los datos están en cuatro sistemas que no se hablan:

| Sistema | Acceso | Problema real que hubo que resolver |
|---|---|---|
| Core de préstamos (Postgres) | base de datos | anula préstamos con `DELETE` físico |
| Procesador de pagos | webhooks firmados | reenvía eventos; los reversos llegan días después |
| Call center | API OAuth2 con cursor | cambia la paginación sin avisar; 429 |
| Buró de crédito | API paga por consulta | timeouts; cada reintento se cobra |

**Lo que entrega la plataforma:** una mora oficial gobernada (Metric View con dueño) que usan igual el dashboard,
las alertas y tres asistentes de Genie; pagos idempotentes; captura de borrados; conciliación al centavo contra la
fuente; presupuesto del buró; y el análisis de *por qué* subió la mora, validado contra una verdad sellada.

## Así se ve funcionando (capturas reales)

| Jobs y pipelines (Databricks) | Pipeline medallón: 27 tablas, expectations |
|---|---|
| ![](docs/capturas/azure/30-ui-jobs.png) | ![](docs/capturas/azure/33-ui-pipeline.png) |
| **Genie responde con la definición oficial** | **Genie DataOps detecta un problema real** |
| ![](docs/capturas/azure/40-ui-genie.png) | ![](docs/capturas/azure/43-ui-genie.png) |
| **Unity Catalog: esquema gold** | **Linaje: quién depende del snapshot** |
| ![](docs/capturas/azure/35-ui-catalogo.png) | ![](docs/capturas/azure/36-ui-linaje.png) |
| **Azure: todo en un resource group** | **Terraform: salida real del `apply`** |
| ![](docs/capturas/azure/50-portal-resource-group.png) | ![](docs/capturas/azure/37-terraform-apply.png) |

Todas las capturas: [`docs/capturas/azure/`](docs/capturas/azure/) · Cómo las saca un robot con login de Entra ID
y verificación en dos pasos: [tutorial, capítulo 13](docs/tutorial/13-capturas.md).

---

## Arquitectura

![Plataforma en Azure](docs/arquitectura/img/12-plataforma-azure.png)

| Capa | Qué hay | Decisión clave ([por qué →](docs/decisiones-tecnicas.md)) |
|---|---|---|
| **Fuentes** | Postgres (Neon), API FastAPI en Container Apps, webhooks → Event Hubs | cada fuente tiene un [contrato de datos](docs/contratos-de-datos/) con esquema, dueño y SLA |
| **Ingesta** | extractores Python (wheel) → JSON en un Volume; Kafka desde Event Hubs | incremental con solapamiento + outbox de `DELETE`; backoff con jitter; buró sin reintentos |
| **Bronze** | streaming tables con esquema explícito y `_rescued_data` | guardar todo, también los duplicados (para medirlos) |
| **Silver** | AUTO CDC (SCD1 + historia SCD2 del estado), pagos por `payment_id`, `ai_extract` de promesas, máscaras de PII | idempotencia por construcción |
| **Gold** | snapshot diario (`REPLACE WHERE` + 7 días de lookback), cosechas, roll rates, casos, **Metric View** | una sola definición de mora, con dueño |
| **Consumo** | dashboard AI/BI, 3 alertas, 3 Genie Agents como código con evaluación automática | la IA lee la Metric View, no tablas crudas |
| **Plataforma** | Terraform (Azure), bundles (Databricks), GitHub Actions con OIDC, up/down GitOps | cero secretos en GitHub; todo se borra y se rehace igual |

| Medallón explicado | Por qué cada tecnología |
|---|---|
| ![](docs/arquitectura/img/13-medallon-explicado.png) | ![](docs/arquitectura/img/15-por-que-cada-tecnologia.png) |

---

## El análisis: ¿por qué subió la mora? (a ciegas)

El simulador sorteó en secreto qué le pasó a la empresa (2 a 4 causas entre 6 posibles, con fechas y fuerzas al
azar), publicó solo el **hash SHA-256** y lo reveló después del análisis. El riesgo de los clientes además se mueve
con la **economía real** (INDEC: actividad por rubro y salario real; BCRA: BADLAR).

**Resultado:** el análisis encontró las 2 causas sorteadas con fechas y valores (política más laxa desde abril con
score mínimo 500; recorte del call center desde febrero), descartó con datos las otras 4 y detectó una trampa (la
tasa promedio "subía" solo por mezcla). Su error: no separó la **maduración natural** de una cartera joven, que
resultó ser la parte más grande de la suba. Detalle: [análisis ciego y revelación](docs/casos/09-analisis-ciego-y-revelacion.md).

| Pregunta ambigua | Respuesta |
|---|---|
| [¿Cuál es la mora?](docs/casos/02-cual-es-la-mora.md) | 5 definiciones dan de 6,1 % a 13,2 %; la oficial (saldo +30 días) es 9,2 % |
| [¿Conviene prestarle a scores bajos?](docs/casos/03-conviene-aprobar-scores-bajos.md) | debajo de 540 se pierde plata con fondeo a BADLAR real |
| [¿Es el banco o los clientes?](docs/casos/04-banco-o-clientes.md) | no es el banco: son clientes sin fondos |
| [¿Las promesas sirven?](docs/casos/05-sirven-las-promesas.md) | predicen el pago, pero no prueban causa → experimento |
| [¿Cuánto vamos a perder?](docs/casos/06-cuanto-vamos-a-perder.md) | ≈ 13,8 % del saldo a 6 meses (matrices de transición) |
| [¿La lista de cobranza sirve?](docs/casos/07-la-lista-de-cobranza-sirve.md) | el top 20 % trae el 37,6 % del cobro |
| [¿Es la economía?](docs/casos/08-es-la-economia.md) | entre rubros no hay relación con la actividad real; suma ~0,4 puntos |

---

## Lo que hace que no sea "de juguete"

- **Fuentes vivas** con los defectos de producción, y **6 incidentes provocados** con test, reproceso,
  [postmortem](docs/postmortems/) y [runbook](docs/runbooks/): webhooks reenviados, reverso tardío, montos en
  `double`, costo del buró x3, hard delete, Genie con la mora mal.
- **Conciliación contra la fuente** (filas y montos), frescura, unicidad, esquema y costo en cada corrida, con
  OK/WARN/FAIL.
- **Gobierno**: un catálogo por entorno sobre storage propio, permisos por grupo, máscaras de PII, linaje.
- **IA con sentido**: `ai_extract` para promesas en texto libre; Genie sobre métricas gobernadas, con
  instrucciones para preguntas ambiguas y un benchmark que se corre en cada deploy.
- **Plataforma reproducible**: `up` levanta Neon + Azure + Databricks con datos determinísticos y saca las
  capturas; `down` deja la suscripción en cero. Sin una sola contraseña guardada (OIDC).

## Correrlo

**Nube, con un botón:** Actions → `plataforma` → `up` (~45 min) y `down` al terminar (~USD 1-3 en total).
Configuración de una sola vez: [docs/plataforma.md](docs/plataforma.md) · paso a paso con capturas:
[guía visual](docs/guia-paso-a-paso.md).

**Local, sin nube (5 minutos):**

```bash
make install
docker compose up -d postgres
cp .env.example .env && set -a && . ./.env && set +a
make seed          # 16 meses de historia
make api &         # API de la empresa en :8000
make live          # la empresa "viva"
make test          # unitarios + SQL con Spark local + integración con Postgres
```

## Estructura

```
generators/        empresa simulada (seed, live, escenario sellado, caos)   source_apis/   API FastAPI
infra/terraform/   toda Azure                                                infra/neon/    proyecto Neon por API
src/andes_credito/ librería de ingesta (wheel)                               src/jobs/      tareas de los jobs
src/pipelines/     medallón bronze / silver / gold                           src/sql/       snapshot, vistas, Metric View, permisos
src/genie/         Genie Agents como código                                  resources/     bundle: jobs, pipeline, dashboard, alertas
.github/workflows/ ci · deploy · plataforma (up/down)                        docs/          tutorial, decisiones, casos, capturas…
```

## Tests

| Suite | Qué prueba |
|---|---|
| `test_rules.py` | buckets, días de atraso, mora por saldo vs. por cantidad, `float` prohibido |
| `test_http_clients.py` | backoff con `Retry-After`, OAuth2, cursor, cambio de paginación, presupuesto del buró |
| `test_sql_spark.py` | **el SQL real del pipeline** con Spark local: idempotencia, reversos tardíos, snapshot |
| `test_integration.py` | Postgres real: seed, API (token, firma HMAC), extracción incremental, hard delete |
| `test_project_files.py` | bundle, dashboard, formato de Genie, contratos y postmortems |
