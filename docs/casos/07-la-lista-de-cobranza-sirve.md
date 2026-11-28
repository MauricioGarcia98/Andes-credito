# Caso 7 · "¿La lista de cobranza sirve?"

**Quién pregunta:** los supervisores del call center ("la lista nos manda a llamar a gente que no paga") ·
**Cuesta plata porque:** el orden de llamado define cuánto se recupera con la misma gente.

## La pregunta, como llega
> "La lista prioriza mal: llamamos a los primeros y muchos no pagan."

## Por qué es ambigua
- **¿Qué es "servir"?** La lista ordena por **recupero esperado en $** (monto vencido × probabilidad de pago), no por
  probabilidad. Puede tener razón el supervisor (el primero de la lista no siempre paga) y la lista igual servir
  (los primeros traen más plata).
- Evaluar la lista con datos de hoy es trampa: hay que **reconstruir la lista que existía cada día** y mirar qué
  pasó después (backtest).

## Cómo se resolvió (`gold.caso_backtest_priorizacion`)
A cada cierre de mes se arma la lista **con lo que se sabía ese día** (atraso, historial de pagos hasta esa fecha) y
se mira quién pagó en los 30 días siguientes.

## Resultado
- Por **recupero**: el 20 % de arriba de la lista trae el **37,6 %** de lo cobrado (al azar sería 20 %).
- Por **probabilidad**: el decil 1 paga en **77,8 %** de los casos y el decil 10 en **15,8 %**, pero el orden no es
  limpio en el medio (deciles 6 a 9 saltan).

![](img/caso7-backtest.png)

## Qué decide la empresa
- La lista **sirve para lo que fue diseñada** (traer más plata con la misma gente): casi duplica al azar.
- El supervisor también tiene razón: la probabilidad de pago es una fórmula simple y **ordena mal en el medio**.
  Siguiente paso: reemplazarla por un modelo entrenado (regresión logística / gradient boosting con MLflow),
  validado con este mismo backtest antes de ponerlo en producción.

## Qué contesta Genie
| Pregunta al agente Cobranzas | Esperado |
|---|---|
| "¿A quién llamo primero?" | `gold.priorizacion_cobranza` por `prioridad`. |
| "¿La lista funciona?" | Explicar que ordena por recupero en $ y mostrar el backtest. |

Respuesta real de Genie: **pendiente** (workspace).
