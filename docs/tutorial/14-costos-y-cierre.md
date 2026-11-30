# 14 · Costos, operación y cierre

## Cuánto cuesta

| Recurso | Costo aproximado mientras está prendido | Nota |
|---|---|---|
| Event Hubs Standard (1 TU) | ~USD 0,75/día | el más caro de lo fijo |
| Container Apps (1 réplica mínima) | ~USD 0,3-0,6/día | `min_replicas = 1` para los webhooks |
| Container Registry Basic | ~USD 0,17/día | |
| Key Vault, storage, Access Connector | centavos | |
| Databricks (serverless) | DBUs gratis en el trial de 14 días; después por uso | jobs y pipeline triggered, schedules pausados en dev |
| Neon | gratis | *scale to zero* |
| **Un `up` completo + capturas + `down`** | **~USD 1-3** | |

**Regla**: `down` siempre al terminar. El presupuesto del resource group manda mail al 50/80/100 %.

## Qué mirar cada día (operación)

1. ¿Corrió la horaria? (Jobs → `andes_credito_hourly`, mail si falla).
2. `ops.data_quality_results`: ¿hay FAIL o WARN nuevos? (o preguntarle a Genie DataOps).
3. Costo del buró del día (control `costo_buro_hoy`).
4. Frescura de las tablas clave.
5. Si algo falla: el runbook correspondiente en [`docs/runbooks/`](../runbooks/).

## Checklist final del proyecto

- [ ] `make test` en verde y la CI en verde.
- [ ] `up` termina sin errores y deja las capturas en `docs/capturas/azure/`.
- [ ] Mora oficial = 9,2 % en el dashboard, en la Metric View y en Genie (los tres iguales).
- [ ] Controles de calidad sin FAIL.
- [ ] Genie pide aclaración en las preguntas ambiguas.
- [ ] `down` deja la suscripción en cero (resource groups borrados, Neon borrado).

## Ejercicios para practicar (y para la entrevista)

1. **Agregá una fuente**: un CSV diario de "refinanciaciones" → bronze con contrato → silver con AUTO CDC → que
   aparezca en la Metric View como dimensión.
2. **Provocá el incidente #1** (`python -m generators.chaos.inc01_webhooks_duplicados`), mirá qué control salta y
   escribí el postmortem con tu evidencia.
3. **Cambiá la definición de mora** a 60 días solo para Cobranzas sin romper la oficial (pista: otra medida en la
   Metric View, no otra tabla).
4. **Agregá una pregunta al benchmark de Genie** que hoy conteste mal y mejorá las instrucciones hasta que acierte.
5. **Hacé el `plan` de Terraform** de agregar un segundo hub de Event Hubs y explicá el diff.

## Siguiente paso

- Decisiones en profundidad y qué cambiaría a 10x: [decisiones-tecnicas.md](../decisiones-tecnicas.md).
- Preguntas de entrevista: [entrevista-100-preguntas.md](../entrevista-100-preguntas.md).

## Construilo vos, paso a paso

1. Antes del primer `up`: presupuesto en Cost Management (USD 30/mes, alerta 50 %).
2. Después de cada `up`: revisá **Cost Management → Análisis de costos**, agrupado por **Recurso**: Event Hubs y Container Apps tienen que ser lo más caro.
3. Corré `down` y verificá que los resource groups desaparecieron.
4. Una vez por semana (si lo dejás prendido): mirá `ops.data_quality_results` y el costo del buró.
