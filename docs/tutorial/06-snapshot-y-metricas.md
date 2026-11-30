# 06 · Snapshot y métricas

## Qué vas a construir

1. **`gold.portfolio_snapshot`**: la foto diaria de la cartera (una fila por préstamo vigente por día, con saldo,
   días de atraso y *bucket* de mora). Es la base de la mora.
2. **`gold.mv_cartera`**: una **Metric View** con la definición oficial de mora (y otras medidas).
3. Las **vistas de análisis** (cosechas, roll rates, priorización de cobranza) y las tablas `caso_*` que
   responden las preguntas ambiguas.
4. El **dashboard** "Cartera y mora" (AI/BI) y las alertas.

## Por qué el snapshot NO es una materialized view

| Opción | Problema |
|---|---|
| MV en el pipeline | recalcular 16 meses × 45.000 préstamos en cada refresh es caro; y "¿cómo estaba la cartera el 31/7?" tiene que ser una foto **estable** |
| Tabla con `MERGE` | más complejo y propenso a errores para una foto por día |
| **Job con `INSERT ... REPLACE WHERE`** | idempotente por rango de fechas, barato (solo los últimos 7 días), backfill por meses |

[`src/jobs/snapshot.py`](../../src/jobs/snapshot.py):

```python
for s, e in month_chunks(start, end):                       # backfill por meses: acota el join fecha × cuota
    spark.sql(
        f"INSERT INTO {a.catalog}.gold.portfolio_snapshot "
        f"REPLACE WHERE snapshot_date BETWEEN DATE'{s}' AND DATE'{e}' {query}"
    )
```

- **`REPLACE WHERE`** reemplaza atómicamente solo ese rango: correrlo dos veces da el mismo resultado.
- **`--lookback-days 7`** en la corrida horaria: un reverso que llega 3 días tarde corrige los días afectados sin
  que nadie haga nada (incidente #2).
- **Hora Argentina**: el "cierre del día" es a medianoche de Buenos Aires, no UTC.

## La Metric View: una sola mora

[`src/sql/gold/views.sql`](../../src/sql/gold/views.sql):

```yaml
CREATE OR REPLACE VIEW ${catalog}.gold.mv_cartera WITH METRICS LANGUAGE YAML AS $$
version: 1.1
source: ${catalog}.gold.portfolio_snapshot
comment: "Mora oficial = saldo de capital con más de 30 días de atraso / saldo de capital total. Dueño: Riesgo."
dimensions:
  - name: Fecha de corte
    expr: snapshot_date
    comment: "Para 'hoy' o 'actual' usar la máxima disponible."
    synonyms: ["fecha", "corte", "día"]
  - name: Política de originación
    expr: policy_version
    comment: "v1 hasta mayo 2026, v2 (más laxa: score mínimo 480) desde junio 2026."
measures:
  - name: Saldo de capital
    expr: SUM(outstanding_principal)
  - name: Saldo en mora
    expr: SUM(outstanding_principal) FILTER (WHERE dpd > 30)
  - name: Mora
    expr: MEASURE(`Saldo en mora`) / MEASURE(`Saldo de capital`)
    comment: "MORA OFICIAL: saldo con más de 30 días de atraso / saldo total. NO es cantidad de préstamos."
```

La medida `Mora` se arma **con otras medidas** (`MEASURE(...)`): la división se hace *después* de agregar, que es
lo correcto para un ratio (promediar ratios por préstamo daría otro número).

**Por qué importa**: la mora es un **ratio de saldos**. Si cada dashboard la calcula a mano, uno cuenta préstamos,
otro usa 1 día de atraso y otro suma entre fechas (error clásico: sumar stocks). Con la Metric View se consulta
`MEASURE(Mora)` y el motor arma el SQL correcto. Los `comment` y `synonyms` son **para Genie** (capítulo 09).

## Las preguntas ambiguas como tablas

[`src/sql/gold/casos.sql`](../../src/sql/gold/casos.sql) tiene una vista por pregunta difícil:

| Pregunta | Vista | Técnica |
|---|---|---|
| ¿Por qué subió la mora? | `caso_mora_descomposicion` | descomposición **mezcla vs. tasa** (¿cambió la composición de la cartera o empeoró cada segmento?) |
| ¿Subimos las tasas? | `caso_tna_por_banda` | TNA dentro de cada banda de score (paradoja de Simpson) |
| ¿Los clientes nuevos son peores? | `caso_politica_misma_epoca` | comparar políticas en la **misma época** (controla la macro) |
| ¿Conviene aprobar scores bajos? | `caso_margen_por_score` | margen esperado = tasa − pérdida esperada (PD × LGD) − fondeo |
| ¿Cuánto vamos a perder? | `caso_matriz_transicion` | matriz de Markov entre buckets |
| ¿Es la inflación? | `caso_mora_vs_macro` | correlación por rubro con advertencia de tendencias espurias |

## Qué tenés que ver

![Dashboard](../capturas/azure/34-ui-dashboard.png)

Mora oficial 9,2 % (5,8 % hace 4 meses), saldos, y los gráficos por política, rubro y cosecha. **Ojo con leerlo
rápido**: que la línea de la política v1 esté más alta no prueba que v1 sea peor; sus préstamos son más viejos y una
cartera madura acumula más mora (maduración). Para eso están las tablas `caso_*`: comparan políticas a la misma
antigüedad y en la misma época. Resultados con números:

![Resultados](../capturas/azure/25-resultados.png)

## Errores típicos

| Error | Causa | Solución |
|---|---|---|
| Mora del 40 % en un gráfico | se sumaron saldos de varias fechas | filtrar **una** fecha de corte (está en el comment de la Metric View) |
| Snapshot lento | join fecha × cuota de 16 meses de una vez | backfill por mes |

## Para entrevistas

> "El snapshot diario es un job con `INSERT REPLACE WHERE` sobre los últimos 7 días: idempotente y corrige
> reversos tardíos sin intervención. La mora vive en una Metric View con dueño, sinónimos y comentarios: el
> dashboard y Genie consumen la misma definición, así se terminaron los tres números distintos."
