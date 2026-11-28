# Caso 8 · "¿La mora es por la economía?"

**Quién pregunta:** el Directorio (y cualquiera que lea el diario) · **Cuesta plata porque:** si es la economía, la
empresa no puede hacer mucho; si no lo es, hay que actuar.

## La pregunta, como llega
> "Con la caída del salario y del consumo, es lógico que la mora suba. No es culpa nuestra."

## Por qué es ambigua
- Es la única parte del proyecto con **datos reales**: salario real, inflación y actividad de cada sector (INDEC) y
  tasas (BCRA). Son independientes de la simulación.
- **Dos series con tendencia siempre "correlacionan"**: la mora de una cartera joven sube mes a mes, y el salario real
  viene cayendo. La correlación en el tiempo no prueba nada.
- Una forma de controlar: comparar **rubros entre sí** en el mismo período. Si fuera la economía, los rubros cuya
  actividad cae deberían empeorar más.

## Resultado (`gold.caso_mora_vs_macro`, datos reales hasta 2026-08)
- En el tiempo: mora vs. salario real (2 meses antes) → correlación **−0,57**. Mora vs. actividad del rubro → **−0,28**.
- **Entre rubros** (cambio de mora en 4 meses vs. actividad promedio del sector):

| Rubro | Actividad real del sector | Cambio de la mora |
|---|---|---|
| Gastronomía (EMAE hoteles y restaurantes) | **+2,4 %** | +3,2 puntos |
| Comercio | −1,8 % | +3,5 puntos |
| Industria (textil) | −2,9 % | +2,4 puntos |
| Construcción (oficios) | −0,5 % | +4,3 puntos |
| Transporte | −0,6 % | +4,4 puntos |
| Servicios (EMAE general) | 0,0 % | +3,6 puntos |

Correlación entre rubros: **0,25** (sin relación clara).

![](img/caso8-macro.png)

## Qué decide la empresa
- **La economía no explica la suba**: todos los rubros empeoran parecido, crezca o caiga su sector. Gastronomía
  crece y su mora sube igual que comercio, que cae. La explicación principal es interna (caso 1).
- El salario real cayendo es un **viento en contra común** que no se puede medir con 16 meses de una sola empresa.
  Para medirlo: comparar contra la mora del sistema financiero que publica el BCRA (siguiente fuente a agregar).
- Lo confirmó el laboratorio: sin la economía real la mora de hoy sería solo **0,4 puntos** menor
  ([análisis ciego](09-analisis-ciego-y-revelacion.md)).

## Qué contesta Genie
| Pregunta al agente Riesgo | Esperado |
|---|---|
| "¿La mora sube por la inflación?" | Mostrar `silver.macro_mensual` y la mora, **advertir que correlación en el tiempo no es causa**, y mostrar la comparación entre rubros. |
| "¿Cuál fue la inflación de octubre?" | Dato real de `silver.macro_mensual` (BCRA / INDEC). |

Respuesta real de Genie: **pendiente** (workspace).
