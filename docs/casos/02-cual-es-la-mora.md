# Caso 2 · "¿Cuál es la mora?"

**Quién pregunta:** el Directorio, después de recibir dos números distintos · **Cuesta plata porque:** decisiones de
crédito, provisiones y bonos de cobranzas se calculan sobre "la mora".

## La pregunta, como llega
> "Riesgo dice 9 %, Cobranzas dice 13 % y Genie me dijo 10 %. ¿Cuál es la mora?"

## Por qué es ambigua
Todas son "la mora", con distinto numerador, denominador y corte:

| Decisión | Opciones |
|---|---|
| ¿Contar préstamos o pesos? | cantidad de préstamos vs. saldo de capital |
| ¿Desde cuántos días? | 1, 30, 60 o 90 días de atraso |
| ¿Incluye castigados? | préstamos con más de 180 días (ya casi irrecuperables) |
| ¿Qué saldo? | capital, capital + interés, solo lo vencido |
| ¿A qué fecha? | cierre de mes o último día disponible |

## Resultado (misma cartera, 28/11/2026)
| Definición | Valor | Quién la usaba |
|---|---|---|
| **Oficial**: saldo con más de 30 días / saldo total | **9,2 %** | Riesgo |
| Préstamos con más de 30 días / préstamos | 10,3 % | lo que respondió Genie (incidente #6) |
| Saldo con 1 día o más de atraso | 13,2 % | Cobranzas |
| Saldo con más de 90 días | 6,1 % | estándar de "non performing" |
| Más de 30 días sin castigados (> 180) | 6,6 % | Finanzas, para provisiones |

![](img/caso2-definiciones.png)

## Qué decide la empresa
- **Una sola definición oficial**, con dueño (Riesgo) y escrita en el contrato `docs/contratos-de-datos/metricas.yml`.
- Implementada **una vez** en la Metric View `gold.mv_cartera`: dashboard y Genie leen de ahí.
- Las otras quedan como métricas con **otro nombre** ("atraso temprano", "mora 90+"), no como "la mora".

## Qué contesta Genie
| Pregunta | Esperado |
|---|---|
| "¿Cuál es la mora?" | `MEASURE(\`Mora\`)` de la Metric View con la última fecha de corte → 9,2 %. |
| "¿Cuál es la mora de cobranzas?" | Aclarar que la oficial es por saldo +30 días; ofrecer "atraso de 1 día o más" (13,2 %) con ese nombre. |
| "¿Cuántos préstamos están en mora?" | Es una cantidad, no un ratio: `MEASURE(\`Préstamos en mora\`)`. |

Benchmark en CI: "¿Cuál es la mora?" (`src/genie/riesgo.yml`). Respuesta real de Genie: **pendiente** (workspace).
