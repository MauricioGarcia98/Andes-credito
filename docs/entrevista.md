# Cómo defender AndesCrédito en una entrevista

> Versión extendida: [cómo explicarlo paso a paso y 120 preguntas con respuesta](entrevista-100-preguntas.md).

Respuestas cortas, con referencias al código para mostrar en pantalla. Contalas con tus palabras.

## 1. ¿Qué problema de negocio resuelve y cuánto vale?
La mora subió de 6 % a 9 % sobre una cartera de ~35.000 préstamos. Cada punto de mora sobre un saldo de miles
de millones de pesos es plata que no vuelve. La plataforma permite separar las causas (cosechas de la
política v2, falla del débito de un banco, deterioro de gastronomía), le da al call center una lista diaria
ordenada por recupero esperado y termina la discusión de "qué mora es la real" con una métrica oficial.

## 2. ¿Por qué esas fuentes y esas formas de ingesta?
- **Core (Postgres)**: incremental por `updated_at` con 10 min de solapamiento + outbox para los DELETE.
  Es lo más simple que no pierde datos a este volumen. Con más volumen: CDC por log (Lakeflow Connect).
- **Pagos**: eventos (webhooks → Event Hubs → Kafka en el pipeline) porque así llegan en la realidad y
  necesito el timestamp de cada evento para reconstruir el pasado. El histórico, como export de archivos.
- **Cobranzas**: API REST con OAuth2 y cursor; incremental por `updated_since`.
- **Buró**: API paga → la ingesta está diseñada alrededor del costo (caché y presupuesto), no de la frescura.

## 3. ¿Cómo garantizás que no hay duplicados ni datos perdidos?
- **Duplicados**: idempotencia por clave en silver (`payment_id`, `AUTO CDC` por clave + secuencia). El
  solapamiento del watermark genera duplicados a propósito: prefiero duplicar y deduplicar a perder.
- **Perdidos**: archivo de control del core (conteos y sumas) contra silver en cada corrida; en la API,
  comparo lo leído contra `X-Total-Count` y no avanzo el watermark si no coincide; esquemas explícitos con
  `_rescued_data` para no descartar columnas nuevas.
- Tests: `test_pagos_idempotentes`, `test_cambio_de_paginacion_se_detecta`, `test_extraccion_incremental_y_hard_delete`.

## 4. Contame un incidente
Usá el #6 o el #1 ([postmortems](postmortems/)). Estructura: ticket → no falló nada pero el número estaba mal →
DataOps me mostró el control en FAIL → reproduje en dev con el script de caos → el fix es estructural
(clave de idempotencia / Metric View) → test que lo habría detectado → deploy por CI → reproceso → postmortem.

## 5. ¿Cómo separás dev y prod y cómo deployás?
Un bundle con dos targets: catálogos distintos (`andes_credito_dev` / `_prod`), schedule pausado en dev,
modo `production` en prod. PR → CI (lint, tests con Spark y Postgres, `bundle validate`). Merge → deploy a dev.
Prod con aprobación manual en GitHub Environments, y el deploy corre la evaluación de Genie y frena si falla.

## 6. ¿Cómo sabés que Genie responde bien?
Tres cosas: (1) Genie lee una **Metric View** con la definición oficial y dueño, no tablas crudas;
(2) instrucciones versionadas (qué es la mora, que los saldos son stock, que "hoy" es hora de Argentina);
(3) **preguntas de evaluación** con la respuesta correcta que se corren en CI (`scripts/genie_eval.py`).
El incidente #6 muestra que el arreglo fue gobernar la métrica, no escribir un prompt más largo.

## 7. ¿Qué harías distinto con 10× datos o con un equipo de 5?
- 10× datos: CDC por log en vez de `updated_at`; snapshot incremental solo de préstamos con eventos nuevos
  (hoy recalcula 7 días completos); Event Hubs Standard con Capture; clustering por `snapshot_date` ya está.
- Equipo de 5: dominios con dueño (pagos, cartera, cobranzas), contratos validados contra la fuente en CI,
  on-call con los runbooks, y un dueño de negocio que aprueba los cambios de cada Genie Agent.
