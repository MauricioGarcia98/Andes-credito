# Caso 5 · "¿Las promesas de pago sirven? ¿Cuántos gestores necesitamos?"

**Quién pregunta:** la Gerencia de Cobranzas, para defender su presupuesto · **Cuesta plata porque:** el call center
es el costo más grande del área.

## La pregunta, como llega
> "Cuando un cliente promete pagar, paga el doble que el resto. Las gestiones funcionan: necesitamos más gente."

## Por qué es ambigua (y peligrosa)
- **Correlación no es causa**: el cliente que *ya iba a pagar* es el que acepta prometer. La promesa puede ser
  una **señal** (predice) y no una **causa** (no hace pagar).
- La comparación ingenua mezcla clientes con 5 días de atraso (pagan casi todos) con clientes con 90 días.
- "Sirven" puede ser "predicen quién paga" (útil para priorizar) o "hacen que paguen" (útil para decidir cuánta
  gente contratar). Son preguntas distintas.

## Resultado
**Comparación ingenua** (pagó algo en los 15 días siguientes a la gestión):

| Resultado de la gestión | Gestiones | Pagó en 15 días |
|---|---|---|
| PROMESA | 17.015 | **48,0 %** |
| NO_CONTESTA | 20.377 | 24,5 % |
| RECHAZA | 7.783 | 24,3 % |

**Comparando gestiones con el mismo atraso** (`gold.caso_gestiones_resultado`):

| Atraso al gestionar | Promesa | No contesta | Rechaza |
|---|---|---|---|
| 1-15 días | **73,0 %** | 38,6 % | 38,5 % |
| 16-30 días | **58,6 %** | 46,9 % | 46,3 % |
| 31-60 días | **35,0 %** | 18,8 % | 19,3 % |
| 61+ días | 10,6 % | 9,8 % | 9,4 % |

![](img/caso5-promesas.png)

## Qué decide la empresa
- La promesa **predice** el pago hasta 60 días de atraso; después de 60 días ya no distingue nada.
- **No se puede concluir que contratar más gestores aumente el cobro** con estos datos: quien promete puede ser
  quien igual iba a pagar.
- Decisión: correr un **experimento** de 6 semanas. Al azar, a un 20 % de los préstamos en 1-30 días no se los
  llama; se compara el cobro contra el 80 % llamado. El tamaño de muestra se calcula antes de empezar con la
  diferencia mínima que justificaría el costo de un gestor.
- Mientras tanto: concentrar la capacidad en **1-60 días**, donde las gestiones todavía distinguen.

## Qué contesta Genie
| Pregunta al agente Cobranzas | Esperado |
|---|---|
| "¿Las promesas sirven?" | Mostrar la tabla por tramo y **aclarar que es correlación**; sugerir el experimento. |
| "¿Cuál es la tasa de cumplimiento de promesas?" | `CUMPLIDA / (CUMPLIDA + INCUMPLIDA)` de `gold.promesas_pago` (definición en las instrucciones). |

Respuesta real de Genie: **pendiente** (workspace).
