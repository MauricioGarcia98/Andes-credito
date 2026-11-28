# Post de LinkedIn

## Versión principal (para publicar)

¿Por qué subió la mora del 6 % al 9 % en cuatro meses?

Esa fue la pregunta que me puse para mi último proyecto de portfolio: **AndesCrédito**, una fintech de microcréditos
inventada, con problemas de datos que pasan de verdad.

La construí de punta a punta en Azure + Databricks:

🏦 Una empresa "viva": un simulador en Python genera 16 meses de historia (44.000 préstamos, 490.000 cuotas,
240.000 eventos de pago) y después sigue operando cada 5 minutos.

🔌 Cuatro fuentes, cuatro problemas distintos:
• Core en Postgres → extracción incremental + outbox para los borrados físicos
• Pagos por webhooks → Event Hubs, con entrega "al menos una vez" (llegan duplicados y reversos tarde)
• API de cobranzas con OAuth2, cursor y rate limit
• Un buró de crédito que cobra cada consulta → caché y presupuesto por corrida

🥉🥈🥇 Lakeflow Declarative Pipelines (bronze → silver → gold): AUTO CDC, pagos idempotentes por payment_id,
máscaras de PII en Unity Catalog y ai_extract para sacar promesas de pago del texto libre del call center.

📊 Snapshot diario de cartera, roll rates, curvas de cosecha y una **Metric View con la mora oficial**, porque
Riesgo y Cobranzas calculaban la mora distinto.

🤖 Tres Genie Agents (Riesgo, Cobranzas y DataOps) definidos como código, con preguntas de evaluación que
bloquean el deploy a prod si una respuesta da mal.

💥 Seis incidentes de producción provocados a propósito: webhooks duplicados, un reverso que llega 3 días tarde,
montos en double, un buró que triplica la factura, hard deletes y… Genie diciendo "12 %" cuando el dashboard
decía "9 %". Cada uno con ticket, fix, test y postmortem.

Lo que más aprendí:
1️⃣ El peor bug no es el que rompe el pipeline: es el que lo deja en verde con los números mal.
2️⃣ Cuando la IA responde mal, casi nunca se arregla con un prompt más largo. Se arregla gobernando la métrica.
3️⃣ Sacar capturas de lo que hacés también es testear: una captura me mostró que el cliente pedía un token
OAuth nuevo en cada request. Ahora hay un test para eso.

🎲 Y para que no sea "datos inventados con respuesta conocida": el simulador sorteó en secreto qué le pasó a la
empresa y guardó la respuesta con un hash. La resolví solo con los datos, como en una empresa real: acerté las dos
causas (política de crédito más laxa y recorte del call center), con fechas y valores exactos, y descarté cuatro
hipótesis con evidencia. También documenté en qué me equivoqué: no separé la maduración natural de una cartera joven.

🇦🇷 Una parte del riesgo sale de datos reales de INDEC y BCRA (salario real, actividad por sector, BADLAR).
Spoiler: la economía explicaba mucho menos de lo que todos suponían.

Repo con código, diagramas, tests y postmortems 👉 github.com/MauricioGarcia98/Andes-credito

#DataEngineering #Databricks #Azure #Lakehouse #GenAI #Python #DataQuality #Fintech

---

## Imágenes sugeridas (carrusel, en este orden)

1. `docs/arquitectura/img/01-general.png` — la arquitectura completa
2. `docs/casos/img/caso1-linea-de-tiempo.png` — el análisis "detective" del escenario ciego
3. `docs/casos/img/caso3-margen-score.png` — una decisión con plata: el score mínimo rentable
4. `docs/arquitectura/img/11-casos-y-escenario-ciego.png` — cómo se garantizó que el análisis no estuviera "arreglado"
5. `docs/arquitectura/img/03-medallion.png` — todas las tablas y sus técnicas
6. `docs/arquitectura/img/08-incidentes.png` — el ciclo de incidentes
7. `docs/arquitectura/img/05-genie-e-ia.png` — Genie + evaluación

> Cuando el bundle esté desplegado en Databricks, sumá capturas del pipeline, del dashboard y de Genie
> respondiendo (antes y después del incidente #6): son las que más interacción generan.

## Versión corta (alternativa)

Construí la plataforma de datos de una fintech de microcréditos (inventada) en Azure + Databricks para responder
una pregunta: ¿por qué subió la mora del 6 % al 9 %?

Postgres, webhooks por Event Hubs, una API con OAuth2 y un buró pago → Lakeflow Declarative Pipelines → snapshot de
cartera, cosechas y una Metric View con la mora oficial → dashboard + 3 Genie Agents evaluados en CI.

Le provoqué 6 incidentes de producción (duplicados, reversos tardíos, hard deletes, Genie respondiendo mal…) y
documenté cada uno con su postmortem.

La lección: el peor bug es el que deja el pipeline en verde con los números mal.

👉 github.com/MauricioGarcia98/Andes-credito

#DataEngineering #Databricks #Azure #GenAI
