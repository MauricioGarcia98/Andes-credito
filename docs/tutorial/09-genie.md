# 09 · Genie como código

## Qué vas a construir

Tres **Genie Agents** (antes Genie Spaces), definidos en YAML y desplegados por script, cada uno para un público:

| Agente | Para | Tablas | Ejemplo |
|---|---|---|---|
| **Riesgo** | analistas y directorio | Metric View, cosechas, roll rates, casos | "¿Por qué subió la mora?" |
| **Cobranzas** | gestores del call center | priorización, promesas, pagos por banco | "¿A qué 10 clientes llamo primero hoy?" |
| **DataOps** | ingeniería de datos | controles de calidad, conciliación, tickets | "¿Qué falló en las últimas 24 horas?" |

Y una **evaluación automática**: preguntas con respuesta conocida (calculada con SQL) que se le hacen a Genie en
cada deploy. Si contesta mal, se sabe antes que el directorio.

![Genie e IA](../arquitectura/img/05-genie-e-ia.png)

## Decisiones técnicas

| Decisión | Opciones | Elegido | Por qué |
|---|---|---|---|
| Configurar Genie | a mano en la interfaz | **YAML versionado + script** | revisable en un PR, reproducible en cada `up`, igual en dev y prod |
| De dónde saca la mora | tablas crudas | **Metric View** | la IA no inventa la fórmula: usa `MEASURE(Mora)` |
| Ambigüedad | dejar que adivine | **instrucciones explícitas** | "si falta el período, preguntá o empezá con *Supuesto:*"; "nunca afirmes causalidad por coincidencia temporal" |
| Calidad | probar a mano | **benchmark automático** | Genie es probabilístico: hay que medirlo como un modelo |
| Uno o varios | un agente con todo | **tres por público** | menos tablas = menos confusión; cada público ve solo lo que puede ver |

## El agente como código

[`src/genie/riesgo.yml`](../../src/genie/riesgo.yml) (extracto):

```yaml
title: "AndesCrédito · Riesgo"
tables:
  - "{catalog}.gold.mv_cartera"   # metric view
  - "{catalog}.gold.cosechas"
  - "{catalog}.gold.caso_mora_descomposicion"
instructions: |
  DEFINICIÓN OFICIAL DE MORA (dueño: Riesgo):
  - Mora = saldo de capital con MÁS de 30 días de atraso / saldo de capital total.
  - Es un ratio de SALDOS, no de cantidad de préstamos. Nunca calcules mora contando préstamos.
  - Siempre usá la medida MEASURE(`Mora`) de la metric view gold.mv_cartera.
  FECHAS:
  - Las medidas de saldo son de stock: filtrá SIEMPRE una única `Fecha de corte`.
  PREGUNTAS AMBIGUAS (muy importante):
  - Si falta el período, la definición o el grupo, hacé UNA pregunta de aclaración o empezá con "Supuesto: …".
  - Nunca afirmes que algo CAUSÓ la suba solo porque coincide en el tiempo.
  - "¿Subimos las tasas?": compará la TNA DENTRO de cada banda de score (efecto mezcla).
```

[`scripts/deploy_genie.py`](../../scripts/deploy_genie.py) arma el `serialized_space` (tablas, instrucciones,
preguntas de ejemplo, consultas SQL de ejemplo), busca el agente por título y lo crea o actualiza (idempotente).
Solo incluye tablas que la identidad puede leer (`accesibles()`): un agente con una tabla sin permiso no se crea.

## La evaluación

[`scripts/genie_eval.py`](../../scripts/genie_eval.py): para cada pregunta del benchmark calcula la respuesta
correcta con SQL, le pregunta a Genie por la API de conversación, toma el primer número de la respuesta y compara
con tolerancia (0,5 puntos). El incidente #6 nació acá: Genie contaba préstamos en vez de saldos.

## Qué tenés que ver

Genie respondiendo en la interfaz (capturas reales del workspace):

![Genie: mora](../capturas/azure/40-ui-genie.png)

"¿Cuál es la mora?" → 9,2 % al último cierre, con saldo en mora y saldo total, y la definición oficial.

![Genie: cobranzas](../capturas/azure/42-ui-genie.png)
![Genie: DataOps](../capturas/azure/43-ui-genie.png)

Las 15 preguntas ambiguas y sus respuestas:

![Preguntas ambiguas](../capturas/azure/24-genie-ambiguas.png)

Ejemplos reales: "¿Los clientes nuevos son peores?" → **pregunta primero** qué significa "nuevos";
"¿Cuál es la mora de cobranzas?" → 13,1 % (desde 1 día) contra 9,2 % oficial, y explica la diferencia.

## Construilo vos, paso a paso

1. **Escribí el YAML del agente** (`src/genie/riesgo.yml`): `title`, `description`, `tables` (empezá solo con la Metric View), `instructions` (definición, fechas, contexto, ambigüedad), `sample_questions`, `example_sql` y `benchmarks` (pregunta + SQL de la respuesta correcta).
2. **`scripts/deploy_genie.py`**: lee el YAML, reemplaza `{catalog}`, filtra las tablas que la identidad puede leer, arma el `serialized_space` y crea o actualiza el agente por título vía la API de Genie.
   ✅ `python scripts/deploy_genie.py --agent riesgo --catalog andes_credito_dev --warehouse-id <id>` dos veces → la segunda actualiza, no duplica.
3. **Probá a mano** en la interfaz las 5 preguntas de ejemplo y una ambigua ("¿los clientes nuevos son peores?"): tiene que pedir aclaración.
4. **`scripts/genie_eval.py`**: por cada benchmark calcula la respuesta con SQL, le pregunta a Genie (API de conversación), espera, extrae el primer número y compara con tolerancia. Devuelve código de salida ≠ 0 si alguno falla.
5. **Agregá tablas de a una** (cosechas, casos…) y corré la evaluación después de cada una: si empeora, la instrucción o la tabla está confundiendo.
6. **Repetí para Cobranzas y DataOps** y sumá el deploy + la evaluación al workflow de deploy.

## Para entrevistas

> "Genie es código: tres agentes en YAML, desplegados en cada entorno, que leen la mora de una Metric View y
> tienen instrucciones explícitas para ambigüedad y causalidad. Lo evalúo como un modelo, con un benchmark de
> respuestas conocidas en cada deploy; así detecté que contaba préstamos en vez de saldos."
