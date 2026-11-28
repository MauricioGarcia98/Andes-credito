# Análisis ciego y revelación

## Cómo se hizo (el protocolo)

1. El simulador sorteó en secreto qué le pasó "por dentro" a la empresa (entre 2 y 4 causas de un catálogo de 6,
   con fechas y fuerzas al azar) y publicó solo el **hash SHA-256** del escenario:
   `5cb5879460d44cd2a7473dbc8d8e741df9b4f15ea55d6f4b3b77ae035886d93a` (`escenario_sellado.json`).
2. Encima de eso, el riesgo de cada cliente se movió con la **economía real** (actividad de su rubro y salario real,
   INDEC), que nadie controla.
3. El análisis se hizo **solo con los datos**, como lo haría el equipo de datos de una empresa que no sabe la
   respuesta. Las conclusiones de abajo se escribieron y commitearon **antes** de abrir el escenario
   (ver el historial de git de este archivo).
4. Después se reveló el escenario y se comparó.

---

## Parte A · Conclusiones del análisis (escritas ANTES de revelar)

**Pregunta del directorio:** "¿Por qué subió la mora?" — de **5,79 %** (31/07/2026) a **9,24 %** (28/11/2026), +3,45 puntos.

### Lo que encontramos (de más a menos peso)

| # | Causa | Evidencia | Peso estimado |
|---|---|---|---|
| 1 | **Política de originación más laxa desde abril 2026** (score mínimo bajó de 580 a **500**, monto máximo subió a **$1,2 M**) | Score promedio al originar cae de 685 a 655 en abril y el volumen sube 35 %. En la **misma época** y con las mismas condiciones de cobranza y economía, los préstamos que solo entran con la política nueva (score 500-579) tienen **29,4 %** de mora a los 5+ meses contra **11,6 %** de los que la política vieja también aprobaba. | **Alto** (≈1,5-2 puntos, y sigue creciendo porque esas cosechas recién maduran) |
| 2 | **Recorte en cobranzas desde febrero 2026** | Las gestiones por préstamo en atraso caen de **5,0 a 2,2** de un mes a otro y se quedan en ~1,7. Mirando solo préstamos de la política vieja (para no mezclar con la 1), la "cura" del tramo 31-60 baja de ~15-16 % a ~9-10 % y empeora con el tiempo. | **Medio** (≈1 punto) |
| 3 | **Maduración de la cartera** después del salto de volumen | La descomposición por antigüedad da +1,35 puntos de "mezcla": los préstamos del boom de abril tienen hoy 4-7 meses, la edad en que aparece la mora. No es una causa independiente: es la forma en que la causa 1 se ve en el tiempo. | (parte de la 1) |
| 4 | **Economía real** (salario real −3 % interanual, comercio e industria cayendo) | Todos los rubros empeoran parecido (+2,4 a +4,4 puntos), y entre rubros la mora **no** sigue a la actividad de su sector (correlación 0,25: gastronomía crece +2,4 % y su mora sube igual que comercio, que cae). El salario real cae a la vez que sube la mora (correlación −0,57), pero eso pasa también con cualquier serie que tenga tendencia: con 16 meses **no se puede separar** del resto. | **Bajo a medio, no medible con precisión** (viento en contra común a todos) |

### Hipótesis descartadas (con datos, no con opinión)

| Hipótesis | Por qué se descarta |
|---|---|
| Un banco falla con el débito automático | **Cero** rechazos por `ERROR_ARCHIVO_DEBITO` en todo el período; los rechazos por falta de fondos son parejos entre bancos (4,5-5,1 %). |
| Comercial subió las tasas | La tasa promedio sube en abril, pero **dentro de cada banda de score es plana** (86,6-86,8 %, 81,4-81,6 %, 74,0-74,3 %). La suba es solo porque entran clientes más riesgosos, que pagan más tasa. Trampa de mezcla. |
| Fraude por un canal (partner) | La participación del canal partner no cambia (~12 %) y los que no pagan ni la primera cuota son parecidos a los otros canales. |
| Se empujaron préstamos más largos | El % a 18 meses se mantiene en ~20 % todo el período. |

### Lo que predecimos que tiene el escenario secreto

- `politica_laxa` desde **2026-04**, score mínimo **500**, monto máximo **1.200.000**.
- `recorte_cobranzas` desde **2026-02**.
- Ninguna de: `falla_debito_banco`, `suba_de_tasa`, `fraude_partner`, `mezcla_plazos` con efecto visible.

### Qué le recomendamos al directorio

1. **Subir el score mínimo a 540** (no volver a 580): el caso 3 muestra que la banda < 540 pierde plata (margen esperado −0,5 % del capital, con fondeo a BADLAR real de 22,4 %); 540-599 sigue ganando (+10,8 %).
2. **Revertir el recorte de cobranzas en el tramo temprano (1-60 días)**: es donde la gestión cambia el resultado y donde más cayó la cura.
3. **Medir el efecto de las gestiones con un experimento** (caso 5) antes de decidir cuánta gente poner.
4. **Separar la economía** con más historia o con un grupo de control externo (mora del sistema financiero del BCRA por tipo de crédito) antes de atribuirle la suba.

---

## Parte B · Revelación

> Se completa al correr `python -m generators.escenario revelar` (después de commitear la Parte A).
