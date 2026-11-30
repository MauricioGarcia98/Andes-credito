# 07 · Calidad e incidentes

## Qué vas a construir

Un job de controles ([`src/jobs/quality_checks.py`](../../src/jobs/quality_checks.py)) que corre al final de cada
corrida, guarda los resultados en `ops.data_quality_results` y **hace fallar el job** si algo está en `FAIL`.
Más 6 incidentes provocados con su postmortem y runbook.

## Los controles

| Control | Qué compara | OK / WARN / FAIL | Detecta |
|---|---|---|---|
| `conciliacion_filas` | filas en el core (archivo de control) vs. silver | 0 / <0,1 % / más | filas perdidas, borrados no aplicados |
| `conciliacion_montos` | sumas monetarias core vs. silver | 0 / <0,1 % (1 % pagos en tránsito) / más | montos en float, cargas parciales |
| `unicidad` | `payment_id` repetidos en silver | 0 / – / >0 | rotura de la idempotencia |
| `entregas_duplicadas_24h` | reenvíos en bronze | <10 % / ≥10 % | procesador reenviando de más |
| `frescura` | horas desde el último dato vs. SLA | ≤SLA / ≤2×SLA / más | extracción caída |
| `rescued_data_24h` | filas con `_rescued_data` | 0 / >0 | cambio de esquema en la fuente |
| `expectation` | expectations fallidas del pipeline (event log) | 0 / >0 | datos fuera de contrato |
| `costo_buro_hoy` | costo estimado del buró vs. presupuesto | ≤presup. / ≤2× / más | reintentos descontrolados |
| `snapshot_mora_creible` | mora del último snapshot | entre 0,5 % y 30 % / – / fuera | snapshot roto |

```python
status = "OK" if d == 0 else "WARN" if d < 0.001 else "FAIL"
...
if fails:
    raise RuntimeError(f"{len(fails)} controles en FAIL: " + ...)   # el job falla y avisa por mail
```

**Por qué tres niveles**: todo en rojo = nadie mira. WARN se ve en el dashboard y en Genie DataOps; FAIL frena.

## Los 6 incidentes provocados

Cada uno tiene un script en [`generators/chaos/`](../../generators/chaos/), un
[postmortem](../postmortems/) (formato sin culpables) y un [runbook](../runbooks/):

| # | Incidente | Qué se rompió | Cómo se detectó | Arreglo |
|---|---|---|---|---|
| 1 | Webhooks reenviados | cuotas pagadas dos veces → mora artificialmente baja | `unicidad` + duplicados | agrupar por `payment_id` |
| 2 | Reverso tardío | pagos revertidos días después seguían "pagados" | conciliación de pagos | estado final en MV + lookback del snapshot |
| 3 | Montos en double | diferencias de centavos que suman miles | `conciliacion_montos` | strings en JSON, `DECIMAL(18,2)` |
| 4 | Costo del buró x3 | reintentos automáticos de timeouts | `costo_buro_hoy` | `max_retries: 0`, presupuesto, cache de DNIs |
| 5 | Hard delete | préstamos anulados seguían en la cartera | `conciliacion_filas` | outbox + `APPLY AS DELETE` |
| 6 | Genie con mora incorrecta | Genie contaba préstamos en vez de saldos | evaluación de Genie | Metric View + instrucciones + benchmark |

El ciclo que se practica en cada uno: **detectar → investigar → reproducir en dev → test que falla → arreglo →
deploy → reprocesar → postmortem**.

## Qué tenés que ver

![Calidad](../capturas/azure/22-calidad.png)

Y la IA usando esos controles: Genie DataOps respondiendo "¿Qué falló en las últimas 24 horas?":

![Genie DataOps](../capturas/azure/43-ui-genie.png)

Detectó un aviso real: una tasa alta de entregas duplicadas en `bronze.payment_events`. Silver las absorbe (la
unicidad dio OK), pero el control existe justamente para que alguien investigue por qué el volumen de reenvíos subió.

## Construilo vos, paso a paso

1. **Tabla de resultados** `ops.data_quality_results` (run_id, run_ts, check_name, target, status, observed, expected, details) en el DDL.
2. **`src/jobs/quality_checks.py`**: una función por control que devuelve `Result(...)`; empezá por conciliación de filas y montos (lee `ops.conciliacion_core`, que arma el pipeline desde los archivos de control), después unicidad, duplicados, frescura (SLA por tabla), `_rescued_data`, expectations (del *event log* del pipeline), costo del buró y credibilidad del snapshot.
3. **Guardar todo y fallar al final**: `INSERT` de todos los resultados y `raise` si hay algún FAIL (así queda registrado aunque falle).
   ✅ Forzá un FAIL (por ejemplo, borrá una fila de silver en dev) y verificá que el job falla y manda mail.
4. **Por cada incidente**, en este orden: script de caos en `generators/chaos/incNN_*.py` → reproducirlo en dev → ver qué control salta → **test que falla** → arreglo → test en verde → deploy → reproceso (job `andes_credito_reprocess_snapshot`) → postmortem en `docs/postmortems/NN-*.md` (sin culpables: qué pasó, impacto, causa raíz, detección, arreglo, qué cambia) → runbook en `docs/runbooks/`.

## Para entrevistas

> "Cada corrida termina con controles de conciliación contra la fuente, unicidad, frescura, esquema y costo.
> Tres niveles para no generar fatiga de alertas. Provoqué seis incidentes reales, cada uno con su test,
> postmortem sin culpables y runbook."
