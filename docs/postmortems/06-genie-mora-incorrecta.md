# Postmortem 06 — "Genie dice otra cosa que el dashboard"

**Estado:** resuelto · **Severidad:** alta (directorio) · **Ticket:** "Genie dice otra cosa que el dashboard" (Directorio)

## Resumen
Un director le preguntó a Genie "¿cuál es la mora?" y obtuvo un número cercano al 12 %; el dashboard de Riesgo
decía 9 %. Genie no estaba equivocado al azar: contaba **préstamos** con más de 30 días de atraso sobre el total
de préstamos (la forma en que Cobranzas calculaba "la mora"). La mora oficial es por **saldo**. Los préstamos
morosos suelen ser los más chicos y nuevos (originados con la política v2), así que contar préstamos da más alto.

## Impacto
- El directorio recibió dos números distintos para la misma métrica el día antes de su reunión.
- Pérdida de confianza en la herramienta de autoservicio.

## Causa raíz
El Genie Agent tenía la tabla cruda del snapshot y ninguna definición de negocio. "Mora" es ambigua y el modelo
eligió la interpretación más directa (contar filas). Es un problema de **gobierno de métricas**, no de prompts:
había dos definiciones vivas en la empresa y ninguna era la oficial en los datos.

## Detección
Ticket del directorio. Reproducible con `python -m generators.chaos.inc06_genie_mora` (despliega la versión rota
del agente) y `scripts/genie_eval.py` (la pregunta "¿Cuál es la mora?" falla).

## Solución
1. **Una definición oficial** acordada con Riesgo y Cobranzas: saldo +30 días / saldo total
   (`docs/contratos-de-datos/metricas.yml`).
2. **Metric View** `gold.mv_cartera` con la medida `Mora` (y sinónimos: morosidad, tasa de mora, NPL…).
   Dashboard y Genie leen de ahí.
3. **Instrucciones** del agente: usar siempre `MEASURE(\`Mora\`)`, filtrar una sola fecha de corte, "hoy" = última fecha.
4. **Preguntas de evaluación** con la respuesta correcta (`benchmarks` en `src/genie/riesgo.yml`).
5. La definición vieja queda como `gold.legacy_mora_cobranzas`, comentada "NO USAR", para explicar la diferencia.

## Cómo evitamos que vuelva
- `scripts/genie_eval.py` corre en el deploy a prod y **bloquea** si una respuesta no coincide.
- Genie como código: instrucciones y ejemplos versionados y revisados en PR, desplegados por CI.
- Cualquier métrica nueva entra primero a la Metric View con dueño, después al agente.

## Evidencia
```sql
-- oficial (saldos) vs. la que daba Genie (cantidades)
SELECT MEASURE(`Mora`) AS mora_oficial,
       MEASURE(`Préstamos en mora`) / MEASURE(`Préstamos vigentes`) AS mora_por_cantidad
FROM andes_credito_dev.gold.mv_cartera
WHERE `Fecha de corte` = (SELECT max(snapshot_date) FROM andes_credito_dev.gold.portfolio_snapshot);
```
