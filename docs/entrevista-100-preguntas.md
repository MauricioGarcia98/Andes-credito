# Entrevista: cómo explicar AndesCrédito y 120 preguntas con respuesta

> Complementa [entrevista.md](entrevista.md) (las 7 preguntas clave) y [explicacion-completa.md](explicacion-completa.md).
> Las respuestas son cortas a propósito: decilas con tus palabras y abrí el archivo o el diagrama que corresponde.

---

## Parte 1 · Cómo explicarlo paso a paso

### En 30 segundos (el "elevator pitch")

> "Armé la plataforma de datos completa de una fintech de microcréditos. La empresa es simulada, pero los problemas
> son los de producción: pagos duplicados, borrados en el sistema de origen, APIs que fallan. Traigo los datos de
> cinco fuentes a Azure Databricks con arquitectura medallón, defino la mora una sola vez, tengo 38 controles de
> calidad y tres asistentes de IA con evaluación automática. Rompí la plataforma seis veces a propósito y documenté
> cada incidente. Y todo se levanta y se borra con un botón desde GitHub."

### En 2 minutos (la historia)

1. **El problema:** la mora subió de 5,4 % a 9,2 % en cuatro meses y cada área tenía un número distinto.
2. **Los datos:** cinco sistemas (core en Postgres, pagos por webhooks, call center, buró, datos del INDEC/BCRA), cada uno con sus defectos.
3. **La plataforma:** ingesta a un Volume, pipeline bronze → silver → gold, snapshot diario, Metric View con la mora oficial.
4. **La operación:** 38 controles por corrida, alertas, tickets y 6 incidentes con postmortem.
5. **La IA:** tres agentes Genie como código; el incidente 6 muestra cómo una IA sin definiciones da un número creíble y equivocado.
6. **El negocio:** 8 preguntas ambiguas resueltas con un análisis a ciegas (el escenario se selló antes de analizar).
7. **La ingeniería:** todo como código, CI con 60 tests, despliegue sin contraseñas y `up`/`down` con un botón.

### En 10 minutos (recorrido con diagramas)

| Minuto | Qué mostrar | Qué decir |
|---|---|---|
| 0-1 | [01 · General](arquitectura/img/01-general.png) | El negocio, las fuentes y quién consume los datos |
| 1-3 | [02 · Ingesta](arquitectura/img/02-ingesta.png) | Cómo traigo cada fuente sin perder ni duplicar |
| 3-5 | [13 · Medallón explicado](arquitectura/img/13-medallon-explicado.png) | Un pago repetido recorriendo las capas |
| 5-6 | [04 · Snapshot y métricas](arquitectura/img/04-snapshot-y-metricas.png) | Por qué reconstruyo el estado desde eventos y cómo defino la mora |
| 6-7 | [Captura 23](capturas/databricks/23-genie-incidente6.png) | Incidente 6: Genie roto vs. arreglado |
| 7-8 | [Caso 09](casos/09-analisis-ciego-y-revelacion.md) | El análisis ciego y lo que encontré |
| 8-9 | [12 · Plataforma](arquitectura/img/12-plataforma-azure.png) + [14 · up/down](arquitectura/img/14-reproducible-up-down.png) | Dónde corre y cómo se recrea |
| 9-10 | [15 · Por qué cada tecnología](arquitectura/img/15-por-que-cada-tecnologia.png) | Decisiones y qué cambiaría con 10× datos |

### Demo en vivo (si te lo piden)

1. Abrir el repo y el README (diagrama general).
2. Mostrar `src/pipelines/transformations/silver/` (cómo se deduplican los pagos).
3. Mostrar `src/genie/riesgo.yml` (instrucciones y benchmarks).
4. Mostrar una corrida de GitHub Actions de `plataforma.yml`.
5. Cerrar con el postmortem 06.

### Reglas para responder

- Empezá por el **problema**, después la **solución**, después el **resultado con un número**.
- Si no sabés algo, decí qué harías para averiguarlo.
- Aclará vos que la empresa es simulada: da credibilidad.

---

## Parte 2 · Las preguntas

### A. Negocio y contexto (10)

**1. ¿Qué problema resuelve el proyecto?**
Que una fintech no sabía por qué subía la mora ni tenía un número único para medirla. La plataforma da datos confiables, una definición oficial y respuestas a las preguntas del directorio.

**2. ¿Por qué una fintech de microcréditos?**
Porque tiene todos los problemas interesantes juntos: pagos en tiempo real, sistemas heredados, datos sensibles, riesgo crediticio y preguntas de negocio difíciles.

**3. ¿Los datos son reales?**
La empresa es simulada (nadie publica datos de préstamos). La economía es real: inflación, salarios y actividad del INDEC y tasas del BCRA. Los defectos de los datos son los de producción.

**4. ¿Cómo evitaste que el análisis estuviera "arreglado"?**
El simulador sorteó las causas en secreto y publicó solo su huella SHA-256. Analicé, commiteé las conclusiones y recién después revelé y verifiqué la huella.

**5. ¿Qué encontraste?**
Dos causas internas: un recorte del equipo de cobranzas en febrero y una política de aprobación más laxa desde abril. La economía suma poco. Más la maduración natural de una cartera que creció rápido.

**6. ¿Cuánto aportó cada causa?**
Con contrafactuales (misma semilla, sacando una causa): sin el recorte, −0,9 puntos de mora hoy; sin la política laxa, −0,65 hoy y −1,2 de la suba; sin la economía real, −0,4.

**7. ¿Quiénes son los usuarios?**
Riesgo (cosechas, mora), Cobranzas (a quién llamar), el directorio (dashboard) y el equipo de datos (DataOps).

**8. ¿Qué valor de negocio tiene?**
Decisiones con un solo número, una lista de cobranza priorizada por recupero esperado, detectar que aprobar debajo de score 540 pierde plata y no pagar dos veces el buró.

**9. ¿Por qué hay tres definiciones de mora?**
Porque cada área la usa para otra cosa: Cobranzas desde 1 día de atraso (13,2 %), Riesgo por saldo con más de 30 días (9,2 %, la oficial). Ninguna está mal; el problema es no decir cuál se usa.

**10. ¿Qué harías si el directorio te pide "la mora de mañana"?**
Separaría pronóstico de medición: roll rates (probabilidad de pasar de un tramo de atraso al siguiente) aplicados a la cartera actual, con supuestos explícitos.

### B. Arquitectura general (10)

**11. Describí la arquitectura en una frase.**
Fuentes → Volume (archivos inmutables) → pipeline medallón en Databricks → snapshot y Metric View → dashboard, Genie y alertas; todo gobernado por Unity Catalog y desplegado como código.

**12. ¿Por qué Databricks?**
Porque en un solo lugar tengo ingesta en streaming con CDC declarativo, SQL, IA sobre los datos y gobierno con linaje y permisos. Sin eso serían 4 o 5 herramientas integradas a mano.

**13. ¿Por qué Azure?**
Es la nube más común en bancos y fintechs de la región, y Azure Databricks se integra nativo con Entra ID, Key Vault y ADLS.

**14. ¿Por qué Neon para el core?**
Es Postgres real, gratis, se crea por API en segundos y se apaga solo. Ideal para una plataforma que se crea y se borra.

**15. ¿Por qué pasar por archivos en vez de leer directo de la fuente?**
Porque los archivos son inmutables y reprocesables: si una regla estaba mal, recalculo sin pedirle nada a la fuente. Y separa "traer" de "transformar".

**16. ¿Qué es un lakehouse?**
Almacenamiento barato en archivos (Delta) con garantías de base de datos: transacciones, esquemas, versiones. Sirve tanto para BI como para ingeniería y ML.

**17. ¿Por qué Delta Lake?**
Transacciones ACID, MERGE, historial de versiones (time travel) y es el formato nativo de Databricks.

**18. ¿Qué parte es batch y qué parte streaming?**
Pagos en streaming desde Event Hubs; core, cobranzas y buró en incremental por hora. Las tablas bronze son streaming tables; gold son vistas materializadas.

**19. ¿Cómo está organizado el repo?**
`generators/` (la empresa), `source_apis/` (la API), `src/` (pipeline, jobs, SQL, Genie), `resources/` (bundle), `infra/`, `tests/`, `docs/`.

**20. ¿Qué cambiarías de la arquitectura si empezaras de nuevo?**
Empezaría con Terraform desde el día uno (lo agregué al final reemplazando scripts bash) y separaría dev y prod en workspaces distintos.

### C. Ingesta (12)

**21. ¿Cómo extraés el core?**
Incremental por `updated_at` con una ventana de solapamiento (para no perder filas que se actualizaron durante la extracción), más una tabla de control con conteos y sumas para conciliar.

**22. ¿Cómo detectás los borrados del core?**
Con una tabla *outbox* (`core.deleted_records`) que registra cada borrado. Si no, un `DELETE` físico es invisible para una extracción por `updated_at`.

**23. ¿Qué es CDC?**
Change Data Capture: capturar inserts, updates y deletes de una fuente y aplicarlos en orden en el destino.

**24. ¿Cómo llegan los pagos?**
El procesador manda webhooks firmados con HMAC a la API (FastAPI en Container Apps), que los publica en Event Hubs. El pipeline los lee con el conector Kafka.

**25. ¿Por qué HMAC en los webhooks?**
Para que nadie pueda inventar un pago: la API verifica la firma con un secreto compartido y rechaza lo que no coincide.

**26. ¿Qué pasa si el procesador manda el mismo pago dos veces?**
Bronze guarda las dos filas (auditoría) y silver agrupa por `payment_id`: cuenta una. Fue el incidente 1.

**27. ¿Cómo leés la API de cobranzas?**
OAuth2 con client credentials, paginación por cursor, reintentos con backoff y verifico que leí la cantidad que la API dice tener; si no, falla y el watermark no avanza.

**28. ¿Qué es un watermark?**
La marca de "hasta dónde leí". Solo avanza si la extracción terminó bien, así una falla no deja huecos.

**29. ¿Qué pasa si la API te limita (rate limit)?**
El cliente respeta el `Retry-After`, espera y sigue. Y renueva el token antes de que venza con un margen proporcional al tiempo de vida.

**30. ¿Cómo controlás el costo del buró?**
Caché por DNI (no consulto dos veces el mismo cliente en el período) y un control diario de costo contra presupuesto. Fue el incidente 4.

**31. ¿Cómo traés los datos del INDEC y BCRA?**
Un job que llama a sus APIs públicas, guarda las series en el Volume y el pipeline las pivotea en `silver.macro_mensual`.

**32. ¿Qué hacés si cambia el esquema de una fuente?**
Auto Loader guarda las columnas inesperadas en `_rescued_data`; un control avisa si aparece algo ahí. No se pierde el dato y me entero.

### D. Medallón y Lakeflow (12)

**33. Explicá la arquitectura medallón.**
Landing (archivos tal cual), bronze (registro de lo recibido), silver (la verdad de cada entidad), gold (tablas del negocio). Cada capa un trabajo y un contrato.

**34. ¿Por qué no limpiar todo en una sola tabla?**
Porque perdés la capacidad de reprocesar y de saber si un error vino de la fuente o de tu transformación.

**35. ¿Qué es Lakeflow Declarative Pipelines?**
El framework de Databricks (antes Delta Live Tables) donde declarás tablas y reglas y él resuelve orden, dependencias, reintentos y calidad.

**36. ¿Qué es AUTO CDC?**
La instrucción que aplica cambios (insert/update/delete) en orden por una clave y una secuencia. Soporta SCD tipo 1 y tipo 2.

**37. ¿Qué es SCD tipo 2 y dónde lo usás?**
Guardar la historia de cambios con vigencia desde/hasta. Lo uso en `silver.loans_history` para saber en qué estado estaba un préstamo en cada fecha.

**38. ¿Qué son las expectations?**
Reglas de calidad dentro del pipeline: registran, descartan la fila o frenan el pipeline si no se cumplen. Ejemplos: `tiene_event_id`, `monto_positivo`.

**39. ¿Cuándo descartás una fila y cuándo solo avisás?**
Descarto si no tiene clave (no se puede ubicar); aviso si el dato es raro pero válido. Nunca descarto en silencio montos.

**40. ¿Qué es una streaming table y qué una vista materializada?**
La streaming table procesa solo lo nuevo (incremental). La vista materializada guarda el resultado de una consulta y se refresca.

**41. ¿Cómo usaste IA dentro del pipeline?**
`ai_extract` saca fecha y monto de la nota libre del gestor ("promete pagar $45.300 el viernes") para medir si se cumplen las promesas.

**42. ¿Qué pasó con `ai_extract`?**
En la primera corrida cambió el formato de respuesta y las 17.213 promesas fallaron la regla. Corregí el parseo y full refresh: quedó 1 sola sin extraer.

**43. ¿Dónde aplicás las máscaras de PII?**
En silver, con máscaras de columna de Unity Catalog. Gold y Genie nunca ven DNI ni teléfono.

**44. ¿Cómo reprocesás si una regla estaba mal?**
Full refresh de la tabla afectada en el pipeline, que recalcula desde bronze. Los archivos de landing nunca se tocan.

### E. Modelado y métricas (10)

**45. ¿Qué es el snapshot diario?**
`gold.portfolio_snapshot`: el estado de cada préstamo en cada fecha (8,3 millones de filas). Permite medir la mora de cualquier día pasado.

**46. ¿Por qué reconstruirlo desde eventos y no guardar una foto por día?**
Porque llegan reversos tardíos: la foto de ayer puede estar mal. Reconstruyendo, corrijo el pasado. Fue el incidente 2.

**47. ¿Cómo se define la mora oficial?**
Saldo de capital con más de 30 días de atraso dividido el saldo vigente, en una fecha de corte. Por saldo, no por cantidad de préstamos.

**48. ¿Qué es una Metric View?**
Una definición de métricas en Unity Catalog (dimensiones y medidas en YAML) que consultan igual el dashboard, Genie y cualquier SQL.

**49. ¿Qué es una cosecha (vintage)?**
Agrupar préstamos por mes de originación y mirar su mora a los mismos meses de vida. Así comparo políticas sin que la antigüedad engañe.

**50. ¿Qué son los roll rates?**
La proporción de préstamos que pasa de un tramo de atraso al siguiente en un mes. Sirve para pronosticar.

**51. ¿Por qué DECIMAL y no float?**
Porque float acumula errores de redondeo; en plata no se acepta ni un centavo de diferencia. Fue el incidente 3.

**52. ¿Cómo priorizás la lista de cobranza?**
Monto vencido × probabilidad de pago (función `ops.prob_pago()`), ordenado por recupero esperado.

**53. ¿Cómo validaste esa lista?**
Backtest por decil: el recupero real cae de forma monótona del decil 1 al 10.

**54. ¿Qué modelo de datos tiene el core?**
Clientes → solicitudes → préstamos → cuotas, más eventos de pago y gestiones. Ver [diagrama 09](arquitectura/img/09-modelo-de-datos.png).

### F. Calidad y operación (10)

**55. ¿Qué controles de calidad tenés?**
38 por corrida: conciliación de filas y montos con el core, unicidad de pagos, frescura contra SLA, schema drift, expectations, costo del buró y sanidad de la mora.

**56. ¿Qué es conciliar?**
Comparar conteos y sumas entre la fuente y el lakehouse. En la corrida real: 45.546 préstamos y $13.742 M cobrados, cero diferencia.

**57. ¿Qué pasa si un control falla?**
FAIL corta el job y manda aviso; WARN queda registrado y el agente DataOps lo ve.

**58. ¿Qué es un SLA de frescura?**
El máximo atraso aceptado de una tabla (por ejemplo, pagos: 2 horas). Si se pasa, alerta.

**59. ¿Cómo se orquesta todo?**
Tres jobs serverless: `bootstrap` (primera carga), `hourly` (cada hora) y `reprocess_snapshot` (reprocesar fechas).

**60. ¿Qué es un contrato de datos?**
Un acuerdo escrito con la fuente: esquema, claves, frescura y dueño. Están en `docs/contratos-de-datos/`.

**61. ¿Cómo te enterás de una falla de noche?**
Notificación del job por mail, alertas SQL (frescura, costo, salto de mora) y un ticket en `ops.tickets`.

**62. ¿Cómo investigás un incidente?**
Ticket → preguntarle al agente DataOps qué falló → reproducir en dev → fix con test → reproceso → postmortem.

**63. ¿Qué es un postmortem y por qué sin culpables?**
Un documento con qué pasó, impacto, causa raíz y cómo evitar que vuelva. Sin culpables porque el objetivo es arreglar el sistema, no a la persona.

**64. ¿Cómo testeás el SQL?**
Con Spark local en pytest: corro el SQL real del pipeline sobre datos chicos y verifico el resultado.

### G. Incidentes (8)

**65. Contame tu incidente favorito.**
El 6: Genie dijo 5,82 % de mora y el dashboard 9,2 %. Promediaba todas las fechas. Lo resolví con una Metric View, instrucciones y evaluación automática.

**66. ¿Qué aprendiste del incidente 6?**
Que no se puede adivinar cómo va a fallar una IA: yo había previsto otro error. La defensa son las definiciones y las pruebas automáticas.

**67. Incidente 1: webhooks duplicados.**
El procesador reenviaba pagos; se sumaban dos veces. Fix: agrupar por `payment_id` en silver y un control de unicidad.

**68. Incidente 2: reversos tardíos.**
Un reverso días después cambiaba la mora del pasado. Fix: snapshot desde eventos y reproceso de los últimos 7 días.

**69. Incidente 3: float.**
Diferencias de centavos con el core. Fix: DECIMAL en todo el camino y conciliación de montos.

**70. Incidente 4: buró.**
Timeouts hacían reintentar y pagar dos veces. Fix: caché por DNI y control de costo diario.

**71. Incidente 5: borrados físicos.**
Préstamos borrados en el core seguían en el lakehouse. Fix: outbox de borrados y `APPLY AS DELETE`.

**72. ¿Cómo provocaste los incidentes?**
Con scripts de caos en `generators/chaos/` que rompen la fuente a propósito y se pueden revertir.

### H. Gobierno y seguridad (8)

**73. ¿Qué es Unity Catalog?**
El catálogo de Databricks: permisos, linaje, auditoría, máscaras y descubrimiento de datos en un solo lugar.

**74. ¿Cómo organizás los catálogos?**
Uno por entorno (`andes_credito_dev`, `andes_credito_prod`) y un esquema por capa.

**75. ¿Cómo protegés los datos personales?**
Máscaras de columna: solo el grupo `pii_readers` ve DNI y teléfono completos.

**76. ¿Dónde están los secretos?**
En Azure Key Vault. Los jobs los leen de un secret scope; ni el repo ni los logs tienen claves.

**77. ¿Cómo despliega GitHub en Azure sin contraseñas?**
Con OIDC: GitHub firma un token, Entra ID lo cambia por uno de Azure de 1 hora, y solo para el environment `azure` de este repo.

**78. ¿Qué te pasó con OIDC?**
GitHub cambió el formato de identidad del repo (agrega números de dueño y repo) y Azure rechazó el login. Lo diagnostiqué con el error y registré el formato nuevo.

**79. ¿Cómo accede Databricks al storage?**
Con una identidad administrada (Access Connector) con rol sobre el storage. Sin claves.

**80. ¿Qué es el linaje y para qué sirve?**
El mapa de qué tabla sale de cuál. Sirve para saber a quién afecta un cambio y de dónde viene un número.

### I. Genie e IA (10)

**81. ¿Qué es Genie?**
El asistente de Databricks que convierte preguntas en lenguaje natural en SQL sobre tablas gobernadas.

**82. ¿Por qué tres agentes y no uno?**
Porque cada área tiene vocabulario y tablas distintas. Un agente chico y enfocado responde mejor.

**83. ¿Qué es "Genie como código"?**
Las instrucciones, los ejemplos y las preguntas de evaluación están en YAML en el repo, se revisan en PR y se despliegan por CI.

**84. ¿Cómo evaluás a Genie?**
Preguntas con respuesta exacta (benchmarks). El script compara y bloquea el deploy a prod si alguna falla. Resultado: 10/10.

**85. ¿Cómo responde a preguntas ambiguas?**
Las instrucciones le piden explicitar supuestos o preguntar. Ejemplo: "¿cuánto vamos a perder?" → pregunta el horizonte.

**86. ¿En qué falló Genie?**
En "¿por qué subió la mora?" queda parcial: identifica la política nueva pero no separa causas como un analista.

**87. ¿Cómo mejoraste sus respuestas?**
Leyendo dónde fallaba, agregando instrucciones y ejemplos de SQL, y volviendo a preguntar. Tres respuestas pasaron de mal a bien.

**88. ¿Le darías Genie al directorio?**
Sí, para el "cuánto" y con la Metric View. Para el "por qué", con un analista al lado.

**89. ¿Cómo evitás que la IA vea datos sensibles?**
Genie solo ve tablas gold, que no tienen PII, y respeta los permisos de Unity Catalog del usuario.

**90. ¿Qué otra IA usaste?**
`ai_extract` en el pipeline para leer las notas libres de los gestores.

### J. Cloud, infraestructura y CI/CD (10)

**91. ¿Qué recursos de Azure usás?**
Container Apps (API), Event Hubs (pagos), Key Vault (secretos), ADLS Gen2 + Access Connector (storage), Azure Databricks. Todo en un resource group.

**92. ¿Por qué un solo resource group?**
Para borrar todo con un comando y no dejar restos que cuesten plata.

**93. ¿Qué es un Declarative Automation Bundle?**
La forma de definir jobs, pipelines, dashboards y alertas de Databricks en YAML y desplegarlos por entorno.

**94. ¿Qué corre la CI?**
Lint, 60 tests (unitarios, SQL con Spark local, integración con Postgres), validación del bundle, `terraform validate` y búsqueda de secretos.

**95. ¿Cómo pasás de dev a prod?**
Merge a `main` despliega dev. Prod es manual, con aprobación, y corre la evaluación de Genie antes.

**96. ¿Qué hace `plataforma.yml`?**
`up` levanta Neon, Azure y Databricks, carga datos, corre todo y saca capturas; `down` borra todo en orden. Con botón o cambiando `infra/estado.yml`.

**97. ¿Por qué `down` borra Unity Catalog antes del resource group?**
Porque el metastore vive a nivel cuenta: si borro solo el workspace, quedan catálogo y credenciales apuntando a un storage que no existe.

**98. ¿Qué es idempotente y por qué importa?**
Que correrlo dos veces da el mismo resultado. Si un deploy falla a mitad, lo vuelvo a correr sin romper nada.

**99. ¿Cómo sacaste las capturas de la interfaz?**
Con Playwright, logueado con un usuario temporal de Entra ID con clave aleatoria que nunca sale del job y se borra con `down`.

**100. ¿Cuánto cuesta tenerlo prendido?**
Entre 1 y 3 dólares por día en Azure (más los DBUs de Databricks). Por eso se levanta, se capturan las evidencias y se borra.

**100b. ¿Qué crea Terraform y qué no?**
Terraform crea todo Azure: resource group, Event Hubs, registro de imágenes y Container Apps, Key Vault con sus secretos, storage, Access Connector y el workspace de Databricks. Lo de adentro de Databricks (jobs, pipeline, dashboard) lo despliegan los bundles. Es la división habitual: Terraform para la nube, la herramienta nativa para la plataforma.

**100c. ¿Dónde guarda Terraform el estado y por qué importa?**
En un blob de un storage de Azure aparte. Cada corrida de GitHub arranca en una máquina nueva: sin un estado compartido, Terraform no sabría qué creó antes y no podría borrarlo. `down` destruye todo y al final borra también ese storage.

**100d. ¿Qué ganaste pasando de scripts bash a Terraform?**
Antes tenía que programar a mano "si existe, no lo crees" y el borrado. Terraform compara el código con lo que existe, muestra un plan y aplica solo la diferencia; y `destroy` borra exactamente lo que creó.

**100e. ¿Cómo manejás los secretos en Terraform?**
Los genera `random_password`, van a Key Vault y a la configuración de la API; las variables sensibles se marcan `sensitive` para que no aparezcan en los logs. El estado sí los contiene, por eso vive en un storage privado.

### K. Análisis y casos de negocio (8)

**101. ¿Cómo separás mezcla de deterioro?**
Descomposición: cuánto cambió la mora porque cambió la composición de la cartera (mezcla) y cuánto porque empeoró cada segmento (tasa).

**102. ¿Conviene aprobar scores bajos?**
No: debajo de 540 el margen esperado después de pérdidas y costo de fondeo (BADLAR real) es −1,0 %.

**103. ¿El banco falla con los débitos?**
No: separando error del banco de fondos insuficientes, casi todo es fondos insuficientes del cliente.

**104. ¿Las promesas de pago funcionan?**
Quien promete paga más (73 % vs 38 % en el tramo 1-15 días), pero puede ser que igual iba a pagar. Para saberlo hace falta un experimento.

**105. ¿Es la inflación?**
No: la mora sube en todos los rubros, también en los que la actividad no cae.

**106. ¿Qué es un contrafactual?**
Volver a simular la misma historia sacando una causa, para medir cuánto aportó.

**107. ¿Por qué "cuánto explica cada causa" depende de la pregunta?**
Porque no es lo mismo cuánto explica la suba que cuánto explica el nivel actual; y una cartera joven sube de mora aunque no pase nada.

**108. ¿Qué harías con una pregunta que no tiene datos?**
Lo digo, propongo qué dato o experimento la contestaría y doy un rango con supuestos explícitos.

### L. Escala, costos y decisiones (8)

**109. ¿Qué cambiarías con 10 veces más datos?**
Pipeline continuo para pagos, liquid clustering en el snapshot, dev y prod en workspaces separados y módulos de Terraform por entorno.

**110. ¿Qué cuello de botella ves primero?**
El snapshot diario: crece con préstamos × días. Lo particionaría por fecha y solo recalcularía lo afectado.

**111. ¿Por qué serverless?**
No administro clusters y pago por uso. Para cargas por hora es más barato y más simple.

**112. ¿Qué alternativa descartaste para orquestar?**
Airflow: otro sistema más para operar. Los jobs de Databricks alcanzan.

**113. ¿Por qué no dbt?**
Lakeflow ya resuelve dependencias, calidad y CDC. dbt sumaría valor si el equipo ya lo usa o si hay muchos modelos SQL.

**114. ¿Cómo controlarías el costo?**
Auto-stop del warehouse, serverless, tablas de sistema de billing con alertas por job y presupuesto en Azure.

**115. ¿Qué harías con un equipo de 5 personas?**
Dueños por dominio (riesgo, cobranzas, plataforma), revisión de código obligatoria y un on-call rotativo con los runbooks de los postmortems.

**116. ¿Cuál es la deuda técnica más grande?**
Dev y prod en el mismo workspace, y que Neon se crea con un script y no con su provider de Terraform.

### M. Sobre vos y el proyecto (6)

**117. ¿Por qué hiciste este proyecto?**
Para mostrar que sé llevar datos de punta a punta como en una empresa, no solo hacer un notebook.

**118. ¿Qué fue lo más difícil?**
Que todo sea reproducible: datos determinísticos, infraestructura idempotente y un borrado sin restos.

**119. ¿Qué harías distinto?**
Empezaría por los contratos de datos y la Metric View; definir la métrica antes de construir evita discusiones después.

**120. ¿Usaste IA para construirlo?**
Sí, como asistente, igual que en un equipo actual. Las decisiones, la validación y los incidentes los revisé y los puedo defender uno por uno.

**121. ¿Qué te gustaría agregar?**
Monitoreo de calidad nativo, un modelo de probabilidad de pago con MLflow y un tablero de costos. Ver Parte 3.

**122. ¿Cómo lo mantendrías vivo?**
Con el workflow programado una vez por semana: `up`, evaluación de Genie, capturas y `down`. Si algo se rompe, me entero.

---

## Parte 3 · Herramientas para sumar (de menor a mayor esfuerzo)

| Herramienta | Qué agregaría | Esfuerzo | Por qué suma en el CV |
|---|---|---|---|
| **Lakehouse Monitoring** (Databricks) | monitoreo automático de calidad y cambios de distribución en `silver.payments` y el snapshot | bajo | calidad de datos con herramienta nativa, sin código propio |
| **Tablas de sistema de billing + alerta** | costo por job y por pregunta de Genie | bajo | FinOps, algo que piden todas las empresas |
| **MLflow + Feature Store** | entrenar `prob_pago` como modelo real, registrarlo en Unity Catalog y comparar contra la regla actual | medio | suma ML de punta a punta sin cambiar la arquitectura |
| **Power BI** sobre el SQL warehouse | el tablero del directorio en la herramienta que usan los bancos | medio | muy pedido en Argentina |
| **Delta Sharing** | compartir la cartera con un banco socio sin copiar datos | bajo | gobierno y colaboración entre empresas |
