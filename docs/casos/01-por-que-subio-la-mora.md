# Caso 1 · "¿Por qué subió la mora?"

**Quién pregunta:** el Directorio · **Cuándo:** antes de la reunión mensual · **Cuesta plata porque:** cada punto de
mora sobre ~$10.400 millones de saldo son ~$104 millones en riesgo.

## La pregunta, como llega
> "La mora pasó de 6 % a 9 % en cuatro meses. ¿Es por los clientes nuevos, por cobranzas o por la economía?
> Necesito una respuesta para el jueves."

## Por qué es ambigua
- **"Subió" respecto de qué**: ¿del mes pasado, de hace 4 meses, de la misma época del año pasado?
- **"Explicar" es dos preguntas distintas**: ¿por qué *subió* (la variación) o por qué *está alta hoy* (el nivel)?
  La respuesta cambia (ver el final del caso y el [análisis ciego](09-analisis-ciego-y-revelacion.md)).
- **Las causas se mezclan en el tiempo**: la política nueva, el recorte de cobranzas, la economía y la maduración
  de la cartera pasan *a la vez*. Una comparación directa "antes vs. después" las suma todas.
- **"Clientes nuevos"** puede ser "originados con la política nueva" o "con pocos meses en la cartera".

## Preguntas que hace el equipo de datos (y lo que se acordó)
| Pregunta | Respuesta del área |
|---|---|
| ¿Qué mora? | La oficial: saldo con más de 30 días / saldo total (ver caso 2). |
| ¿Entre qué fechas? | Cierre de julio (31/07/2026) vs. último dato (28/11/2026). |
| ¿Qué cambió en la empresa en el año? | "Nada importante"… (después la línea de tiempo mostró dos cambios grandes). |
| ¿Qué decisión depende de esto? | Si se vuelve a la política vieja y si se reabren puestos en cobranzas. |

## Cómo se resolvió
1. **Descomposición mezcla / tasa** (`gold.caso_mora_descomposicion`): para cada dimensión, cuánto de la suba es
   porque un segmento pesa más (mezcla) y cuánto porque empeoró (tasa).
2. **Línea de tiempo de la empresa** (`gold.caso_linea_tiempo_originacion`, `gold.caso_intensidad_cobranza`):
   qué cambió mes a mes en cómo se origina y cómo se cobra.
3. **Controles para no confundir causas**:
   - tasa por banda de score (`gold.caso_tna_por_banda`) → ¿subió el precio o cambió el tipo de cliente?
   - política nueva separada en "también entraba con la vieja" vs. "solo entra con la nueva", en la **misma época**
     (`gold.caso_politica_misma_epoca`);
   - cura solo de préstamos de la política vieja (`gold.caso_cura_por_politica`).

![](img/caso1-descomposicion.png)
![](img/caso1-linea-de-tiempo.png)

## Resultado
- Mora oficial **5,79 % → 9,24 %** (+3,45 puntos).
- Todos los rubros, canales, bancos y plazos empeoran parecido: **no es un segmento puntual**.
- La línea de tiempo muestra **dos cambios internos**:
  - **abril 2026**: el score promedio al originar cae de 685 a 655 y el volumen sube 35 % → política nueva
    (score mínimo **500**, monto máximo **$1,2 M**, salen del dato);
  - **febrero 2026**: las gestiones por préstamo en atraso caen de 5,0 a 2,2 → recorte en cobranzas.
- La tasa promedio sube en abril pero **dentro de cada banda de score es plana**: no hubo suba de precio.
- En la misma época, los que solo entran con la política nueva tienen **29,4 %** de mora a los 5+ meses vs.
  **11,6 %** de los que también entraban con la vieja.
- Con la misma política (v1), la cura del tramo 31-60 baja de ~15-16 % a ~9-10 % tras el recorte.

## Qué decide la empresa
- Ajustar la política (score mínimo **540**, ver caso 3) en lugar de volver a la vieja (perdería el volumen que sí
  es rentable).
- Reabrir capacidad de cobranza en el tramo **1-60 días**, medir con un experimento (caso 5).
- Comparar las cosechas contra una **curva de maduración de referencia** para no confundir "la cartera envejece"
  con "la cartera empeora" (la lección del análisis ciego).

## Qué contesta Genie
| Pregunta al agente Riesgo | Comportamiento esperado |
|---|---|
| "¿Por qué subió la mora?" | Aclarar el período (por defecto: últimos 4 cierres), usar `gold.caso_mora_descomposicion` y la línea de tiempo, y **decir que no puede atribuir causalidad** solo con correlaciones; proponer los controles. |
| "¿Es culpa de los clientes nuevos?" | Preguntar si "nuevos" es política v2 o antigüedad; responder con `gold.caso_politica_misma_epoca`. |
| "¿Subimos las tasas?" | Mostrar `gold.caso_tna_por_banda` y explicar el efecto mezcla. |

Respuesta real de Genie: **pendiente** de correr en el workspace (se pega acá con captura y SQL generado).

## Limitaciones
- 16 meses de historia: no alcanza para separar la economía de la maduración natural de la cartera.
- El grupo de control "v2 con score ≥ 580" resultó contaminado (la política también los afectó).
- Ver la comparación contra la verdad del laboratorio en el [análisis ciego](09-analisis-ciego-y-revelacion.md).
