# Qué quiero lograr con este proyecto

*Explicado para cualquier persona: reclutadores, gente de negocio, o alguien que recién empieza en datos.*

## En una frase

Demostrar que puedo hacer el trabajo completo de un equipo de datos en una empresa real: traer datos de muchos
sistemas, ordenarlos, asegurarme de que estén bien, responder preguntas de negocio ambiguas con números defendibles,
y dejar que la gente de negocio consulte sola con IA (Genie) sin que la IA invente.

## La historia en 1 minuto

**AndesCrédito** es una fintech de microcréditos (inventada) con ~35.000 préstamos activos. La mora subió del 6 % al
9 % y el directorio pregunta por qué. Además, cada área calcula "la mora" distinto y nadie se pone de acuerdo.

Construí todo lo que haría falta en una empresa de verdad para responder eso:

1. **Los sistemas de la empresa** (simulados, pero funcionando): una app que otorga préstamos, un procesador de
   pagos que manda avisos, un call center que gestiona deudas y un buró de crédito que cobra cada consulta.
2. **La plataforma de datos** en Azure + Databricks que junta todo, lo limpia y calcula los indicadores.
3. **Respuestas a 8 preguntas difíciles** del negocio, cada una resuelta paso a paso.
4. **Asistentes de IA (Genie)** para que Riesgo, Cobranzas y el equipo de datos pregunten en español.
5. **Fallas provocadas a propósito** para practicar cómo se detectan y se arreglan.

## ¿Y si los datos son inventados, qué tiene de real?

Es la pregunta correcta. Tres cosas lo hacen honesto:

| Problema de los datos inventados | Cómo lo resolví |
|---|---|
| "Si inventaste los datos, ya sabías la respuesta" | **Escenario ciego**: la computadora sorteó en secreto qué le pasó a la empresa, guardó la respuesta con un sello (hash) y yo la descubrí solo con los datos. Después se reveló: acerté las 2 causas, sus fechas y sus valores. Y documenté en qué me equivoqué. |
| "Nada depende del mundo real" | Una parte del riesgo de los clientes sale de **datos reales de Argentina**: la actividad de cada rubro y el salario real (INDEC), y la tasa con la que se fondea la empresa (BCRA). |
| "Los problemas son de juguete" | Las preguntas son las que llegan de verdad a un equipo de datos, **ambiguas a propósito**: "¿cuál es la mora?", "¿conviene prestarle a los de score bajo?", "¿es culpa del banco?", "¿es la economía?". |

## Qué demuestra, habilidad por habilidad

| Habilidad | Dónde se ve |
|---|---|
| Ingesta de datos de fuentes distintas (base de datos, eventos, APIs, archivos, datos públicos) | `src/andes_credito/`, `src/jobs/`, [diagrama de ingesta](arquitectura/img/02-ingesta.png) |
| Modelado (bronze → silver → gold) con calidad automática | `src/pipelines/`, [diagrama medallion](arquitectura/img/03-medallion.png) |
| Métricas de negocio bien definidas (una sola "mora") | Metric View `gold.mv_cartera`, [caso 2](casos/02-cual-es-la-mora.md) |
| Análisis de causas sin confundir correlación con causa | [casos 1, 5 y 8](casos/README.md), [análisis ciego](casos/09-analisis-ciego-y-revelacion.md) |
| Decisiones con plata de por medio | [caso 3](casos/03-conviene-aprobar-scores-bajos.md) (score mínimo rentable), [caso 6](casos/06-cuanto-vamos-a-perder.md) (pérdida esperada) |
| IA responsable (Genie que no inventa) | `src/genie/`, evaluación automática, [incidente 6](postmortems/06-genie-mora-incorrecta.md) |
| Resolver incidentes de producción | [6 postmortems](postmortems/README.md), runbooks |
| Seguridad y gobierno de datos | máscaras de datos personales, permisos, [diagrama](arquitectura/img/07-gobierno-y-seguridad.png) |
| Ingeniería de software | 60 tests, CI/CD, entornos dev y prod, todo como código |

## Las preguntas ambiguas y qué debería contestar Genie

Una IA que responde rápido pero mal es peor que no tener IA. Por eso cada asistente tiene instrucciones para
**preguntar o explicitar supuestos** cuando la pregunta es ambigua, y preguntas de prueba con la respuesta correcta.

| Lo que pregunta alguien de negocio | El problema | Lo que tiene que hacer Genie |
|---|---|---|
| "¿Cuál es la mora?" | hay 5 definiciones | usar la oficial (9,2 %) desde la Metric View |
| "¿Por qué subió la mora?" | causas mezcladas | decir qué período usa, separar mezcla de deterioro y no afirmar causas por coincidencias |
| "¿Subimos las tasas?" | la tasa promedio engaña | comparar dentro de cada banda de score (no subió) |
| "¿Conviene prestarle a los de score bajo?" | "conviene" es ambiguo | mostrar el margen después de pérdidas y fondeo, con los supuestos |
| "¿El banco nos falla?" | dos motivos de rechazo | separar error del banco de cliente sin fondos, con tasas |
| "¿Las promesas sirven?" | correlación vs. causa | comparar casos parecidos y proponer un experimento |
| "¿Cuánto vamos a perder?" | falta el horizonte | preguntar o asumir 6 meses y decirlo |
| "¿Es por la inflación?" | dos tendencias siempre coinciden | usar los datos reales y comparar rubros entre sí |

### Lo que contestó Genie de verdad (Databricks, 28/11/2026)

Se le hicieron estas preguntas a los agentes desplegados. Cuando contestó mal, se corrigieron las instrucciones
(versionadas en `src/genie/*.yml`) y se volvió a preguntar. Texto completo y SQL generado en cada
[caso](casos/README.md); resumen visual en [esta captura](capturas/databricks/24-genie-ambiguas.png).

| Pregunta | 1ª respuesta | Después de corregir instrucciones |
|---|---|---|
| "¿Cuál es la mora?" (agente sin definiciones) | ❌ 5,82 %: promedió todas las fechas | ✅ 9,2 % desde la Metric View |
| "¿Cuál es la mora de cobranzas?" | ❌ la oficial abierta por canal | ✅ 13,2 % (desde 1 día) vs. 9,2 % oficial |
| "¿Por qué subió la mora?" | ⚠️ suma segmentos superpuestos | ⚠️ pone la política v2 primero, pero no separa causas: **queda para el analista** |
| "¿Los clientes nuevos son peores?" | ⚠️ ve la tendencia, no separa política | — |
| "¿Subimos las tasas?" | ✅ no, dentro de cada banda | |
| "¿Conviene prestarle a los de score bajo?" | ✅ margen −1,0 % debajo de 540 | |
| "¿El banco nos falla?" | ✅ no: son fondos insuficientes | |
| "¿Las promesas sirven?" | ❌ contestó la tasa de cumplimiento | ✅ "es correlación", compara por tramo y propone un experimento |
| "¿Cuánto vamos a perder?" | ✅ pregunta el horizonte | |
| "¿Es por la inflación?" | ❌ "suben juntas" | ✅ compara rubros: sube en todos, no es la macro |

Las 10 preguntas de evaluación con respuesta exacta (benchmarks) dan **10/10**.

**La conclusión honesta:** con definiciones y ejemplos, Genie contesta bien las preguntas de "cuánto" y la mayoría
de las de "por qué" si la tabla ya trae el análisis armado. La pregunta causal abierta ("¿por qué subió?") no la
resuelve solo: ahí sigue haciendo falta una persona.

## Estado

**Hecho y probado:** primer despliegue completo en Databricks Free Edition con el core en Neon (carga completa y
corrida horaria en verde, conciliación exacta, 38/38 controles OK, Genie 10/10). La evidencia quedó en el repo
([capturas](capturas/databricks/), [respuestas de Genie](casos/genie_respuestas/)) y después **se borró todo**
(catálogo, jobs, pipeline, Genie, secretos y el proyecto de Neon), como se haría al cerrar un entorno.

**Versión final en Azure:** se levanta y se borra con un botón (`plataforma.yml`, ver [plataforma.md](plataforma.md)).
Requiere una configuración de 10 minutos que solo puede hacer el dueño de la suscripción de Azure.

## Cómo leer el repo según quién sos

| Si sos… | Empezá por |
|---|---|
| Reclutador/a (5 minutos) | este documento → [README](../README.md) → [diagrama general](arquitectura/img/01-general.png) |
| Alguien de negocio | [los casos](casos/README.md) → [análisis ciego](casos/09-analisis-ciego-y-revelacion.md) |
| Data engineer | [arquitectura](arquitectura/README.md) → `src/` → [postmortems](postmortems/README.md) → `tests/` |
| Entrevistador/a técnico/a | [guía de entrevista](entrevista.md) → [casos](casos/README.md) |
