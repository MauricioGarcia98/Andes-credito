"""Construye todos los diagramas de docs/arquitectura.

    python scripts/diagrams/build.py && node scripts/render/render_excalidraw.js
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from diagrams.kit import HAND, MONO, SANS, THEMES, C, Diagram  # noqa: E402

BUILD = Path(__file__).resolve().parent / "build"
ALL: list = []


def diagram(fn):
    ALL.append(fn)
    return fn


# =============================================================================== 01 general
@diagram
def general():
    d = Diagram("01-general", "AndesCrédito · arquitectura general",
                "Fintech de microcréditos: de los sistemas de la empresa a las decisiones del directorio")
    x = 42
    for s, th in [("~35.000 préstamos activos", "blue"), ("mora 6 % → 9 % en 4 meses", "red"),
                  ("5 fuentes simuladas + datos reales INDEC/BCRA", "yellow"), ("6 incidentes de producción", "orange"),
                  ("3 Genie Agents", "violet"), ("dev + prod con CI/CD", "green")]:
        x += d.chip(x, 112, s, th, size=16, h=34) + 14

    # Zona 1: el negocio
    d.zone(40, 180, 340, 960, "La empresa", "yellow", "people", "quién genera los datos")
    app = d.card(60, 260, 300, 110, "App de clientes", "solicitudes y\npréstamos", "yellow", "phone")
    proc = d.card(60, 420, 300, 110, "Procesador de pagos", "débitos y transferencias\n(webhooks)", "yellow", "card")
    cc = d.card(60, 580, 300, 110, "Call center", "gestiones de cobranza\n(notas en texto libre)", "yellow", "headset")
    buro = d.card(60, 740, 300, 110, "Buró de crédito", "API externa\n$350 por consulta", "yellow", "bank")
    d.note(60, 900, 300, 200, "Simulador en Python\n(generators/)\n\n• 16 meses de historia\n• modo en vivo cada 5 min\n"
           "• scripts de caos para\n  los 6 incidentes", "yellow")

    # Zona 2: sistemas operacionales
    d.zone(420, 180, 400, 960, "Sistemas de la empresa", "blue", "server", "Neon + Azure")
    core = d.card(440, 260, 360, 120, "Core de préstamos", "Postgres en Neon\nclientes · préstamos · cuotas", "blue", "db")
    api = d.card(440, 440, 360, 150, "API de la empresa", "FastAPI en Azure App Service\n/oauth · /cobranzas\n/buro · /webhooks/pagos",
                 "cyan", "api")
    eh = d.card(440, 650, 360, 110, "Azure Event Hubs", "hub 'pagos' (protocolo Kafka)\nentrega al menos una vez", "blue",
                "stream")
    d.card(440, 820, 360, 110, "Azure Key Vault", "secretos → secret scope\nde Databricks", "yellow", "key")
    d.chip(450, 970, "presupuesto: alerta a USD 20", "red", size=14)
    d.chip(450, 1010, "un resource group: se borra entero", "gray", size=14)

    # Zona 3: Databricks
    d.zone(860, 180, 1040, 960, "Azure Databricks · Unity Catalog", "red", "databricks",
           "catálogos andes_credito_dev / andes_credito_prod")
    jobs = d.card(890, 260, 300, 130, "Extractores (Jobs)", "extract_core\nextract_collections\nextract_bureau",
                  "gray", "gear")
    vol = d.card(890, 440, 300, 110, "Volume raw.landing", "JSONL atómicos\n(replay-ables)", "yellow", "folder")
    d.rect(1230, 262, 650, 140, C["red"], "#ffffff", sw=1, dashed=True, rough=0)
    d.i_layers(1250, 282, 90, "gray")
    d.text(1360, 290, "Lakeflow Declarative Pipeline", 22, C["ink"], HAND)
    d.text(1360, 330, "serverless · lo dispara el job cada hora\nexpectations de calidad nativas", 15, C["gray"])
    br = d.card(1240, 440, 190, 110, "Bronze", "tal cual llega\n+ contrato", "bronze", None)
    sv = d.card(1460, 440, 190, 110, "Silver", "idempotente\nAUTO CDC", "silver", None)
    gd = d.card(1680, 440, 200, 110, "Gold", "dims · pagos\npromesas", "gold", None)
    snap = d.card(1240, 600, 300, 120, "Snapshot diario", "reconstruido desde eventos\nreproceso: últimos 7 días",
                  "gold", "calendar")
    mv = d.card(1580, 600, 300, 120, "Metric View 'mora'", "una sola definición oficial\ndueño: Riesgo", "green", "chart")
    qa = d.card(1240, 760, 300, 110, "Controles de calidad", "conciliación · frescura\nduplicados · costo", "teal",
                "shield")
    ai = d.card(1580, 760, 300, 110, "IA en el pipeline", "ai_extract: promesas\nde pago (texto libre)", "violet",
                "sparkle")
    d.card(890, 760, 300, 110, "Gobierno", "máscaras de PII\npermisos por grupo", "green", "lock")
    d.card(890, 910, 300, 110, "System tables", "system.lakeflow.*\nsystem.billing.*", "gray", "table")
    d.card(1240, 910, 640, 110, "Funciones de Unity Catalog", "prob_pago() · ultimas_fallas_de_job() · tareas_fallidas()\n"
                "frescura_de_tablas() · controles_fallidos() · costo_dbu_por_job()", "gray", "gear")
    d.text(890, 1060, "Todo definido como código: databricks.yml + resources/*.yml (Declarative Automation Bundles)", 17,
           C["red"], HAND)

    # Zona 4: consumo
    d.zone(1940, 180, 420, 960, "Quién lo usa", "violet", "people", "decisiones de negocio")
    targets = []
    for i, (t, b, th, ic) in enumerate([("Dashboard Directorio", "mora, cosechas, débitos\nlista de cobranza", "violet", "chart"),
                                        ("Genie · Riesgo", "\"¿qué cosechas se deterioran?\"", "violet", "robot"),
                                        ("Genie · Cobranzas", "\"¿a quién llamo primero?\"", "violet", "robot"),
                                        ("Genie · DataOps", "\"¿qué falló anoche?\"", "violet", "robot"),
                                        ("Alertas SQL", "frescura · costo del buró\nsalto de mora", "orange", "bolt")]):
        y = 260 + i * 160
        d.card(1975, y, 365, 110, t, b, th, ic)
        targets.append(y + 55)
    bus = 1925
    d.line([(bus, targets[0]), (bus, targets[-1])], C["violet"], sw=4, rough=0)
    for y in targets:
        d.arrow([(bus, y), (1967, y)], stroke=C["violet"], sw=2)
    for src_y, x_from in [(495, 1888), (660, 1888), (965, 1888), (815, 1548)]:
        if x_from == 1548:
            d.arrow([(1548, 815), (1565, 815), (1565, 880), (bus, 880)], stroke=C["teal"], head=None)
        else:
            d.arrow([(x_from, src_y), (bus, src_y)], stroke=C["violet"], head=None)

    g = C["gray"]
    for a, b in [(app, core), (proc, api), (cc, api), (buro, api), (api, eh), (jobs, vol), (vol, br), (br, sv),
                 (sv, gd), (snap, mv), (qa, ai)]:
        if (a, b) == (qa, ai):
            continue
        d.arrow(start=a, end=b, stroke=g)
    d.arrow([(1555, 558), (1555, 580), (1390, 580), (1390, 592)], stroke=g)          # silver → snapshot
    d.arrow([(808, 320), (882, 320)], stroke=C["blue"], label="SQL")                  # core → extractores
    d.arrow([(808, 500), (838, 500), (838, 360), (882, 360)], stroke=C["cyan"])       # api → extractores
    d.arrow([(808, 875), (852, 875), (852, 375), (882, 375)], stroke=C["yellow"], dashed=True)  # key vault
    d.arrow([(808, 705), (1215, 705), (1215, 520), (1232, 520)], stroke=C["blue"], label="Kafka")  # EH → bronze
    d.text(860, 1010, "", 10)

    # Banda CI/CD
    d.zone(40, 1180, 2320, 150, "Entrega continua", "green", "git", None)
    x = 330
    for s, th in [("Codespaces", "gray"), ("Pull request", "orange"), ("ci.yml: lint + tests + bundle validate", "blue"),
                  ("merge → deploy dev", "green"), ("aprobación manual", "yellow"),
                  ("deploy prod + evaluación de Genie", "violet")]:
        w = d.chip(x, 1240, s, th, size=16, h=40)
        if x > 330:
            d.arrow([(x - 34, 1260), (x - 4, 1260)], stroke=C["gray"])
        x += w + 40
    d.footer(40, 1360)
    return d


# =============================================================================== 02 ingesta
@diagram
def ingesta():
    d = Diagram("02-ingesta", "Ingesta: cuatro fuentes, cuatro problemas distintos",
                "Cada fuente llega como llega en la vida real. Los controles en verde son los que evitan perder o duplicar datos.")
    lanes = [
        ("Core de préstamos", "Postgres (Neon)", "db", "blue"),
        ("Pagos", "procesador → webhooks", "card", "orange"),
        ("Cobranzas", "API del call center", "headset", "pink"),
        ("Buró de crédito", "API externa paga", "bank", "gray"),
    ]
    y0, lh = 140, 270
    for i, (t, s, ic, th) in enumerate(lanes):
        y = y0 + i * lh
        st, bg, soft = THEMES[th]
        d.rect(40, y, 2120, lh - 20, st, soft, sw=1, dashed=True, rough=0)
        d.card(60, y + 30, 260, 110, t, s, th, ic)
        d.arrow([(328, y + 85), (372, y + 85)], stroke=st, sw=2)
    # Volume a la derecha
    d.zone(2200, 140, 420, 1060, "Volume raw.landing", "yellow", "folder", "/Volumes/<catálogo>/raw/landing")
    d.note(2220, 230, 380, 430,
           "core/\n  clients/  applications/\n  loans/  installments/\n  _control/   ← conteos y sumas\n"
           "payments/\n  backfill/  ← export histórico\n  live/      ← Free Edition\ncollections/actions/\n"
           "bureau/reports/  bureau/runs/\nops/tickets/\n_state/      ← watermarks", "yellow", size=17)
    d.arrow([(2410, 668), (2410, 950)], stroke=C["bronze"], sw=3, label="Auto Loader")
    d.text(2430, 720, "Escritura atómica:\narchivo .tmp + rename\n→ Auto Loader nunca lee\nun archivo a medias", 17,
           C["gray"], HAND)
    d.card(2220, 960, 380, 120, "Bronze (Auto Loader)", "esquema explícito = contrato\n_rescued_data si algo no encaja",
                "bronze", "table")

    def step(x, y, title, body, th, icon, w=300, h=110):
        return d.card(x, y, w, h, title, body, th, icon, title_size=18, body_size=14, icon_size=42)

    def chips(x, y, items):
        for k, s in enumerate(items):
            d.chip(x, y + k * 36, "✓ " + s, "green", size=14)

    # Lane 1: core
    y = y0
    a = step(380, y + 30, "extract_core", "SELECT * WHERE\nupdated_at > watermark − 10 min", "gray", "gear", 330)
    b = step(760, y + 30, "Outbox de borrados", "trigger AFTER DELETE →\ncore.deleted_records", "red", "warning", 320)
    c = step(1130, y + 30, "Archivo de control", "count + sum por tabla\nen cada extracción", "teal", "doc", 300)
    chips(1480, y + 26, ["solapamiento 10 min (duplicar > perder)", "hard delete → _op = DELETE",
                         "montos como string (nunca float)", "watermark en _state/ (reanudable)"])
    d.arrow(start=a, end=b, stroke=C["gray"])
    d.arrow(start=b, end=c, stroke=C["gray"])
    d.arrow([(1430, y + 190), (2200, y + 190)], stroke=C["blue"], label="landing/core/<tabla>/*.jsonl")

    # Lane 2: pagos
    y = y0 + lh
    a = step(380, y + 30, "Webhook firmado", "POST /webhooks/pagos\nX-Andes-Signature (HMAC)", "cyan", "webhook", 330)
    b = step(760, y + 30, "Event Hubs 'pagos'", "Basic · 2 particiones\nretiene 1 día", "blue", "stream", 320)
    c = step(1130, y + 30, "Export histórico", "16 meses de eventos\npayments/backfill/", "yellow", "folder", 300)
    chips(1480, y + 26, ["entrega AL MENOS UNA VEZ (event_id)", "reversos que llegan días después",
                         "2 append flows → 1 tabla (no UNION)", "la API no deduplica: lo hace silver"])
    d.arrow(start=a, end=b, stroke=C["gray"])
    d.arrow([(1080, y + 205), (2180, y + 205), (2180, 1020), (2212, 1020)], stroke=C["orange"],
            label="Kafka (SASL_SSL) directo a bronze.payment_events")
    d.arrow([(1430, y + 160), (2200, y + 160)], stroke=C["orange"], dashed=True, label="Auto Loader")

    # Lane 3: cobranzas
    y = y0 + 2 * lh
    a = step(380, y + 30, "OAuth2", "client-credentials\nrenueva el token tras 401", "pink", "key", 330)
    b = step(760, y + 30, "Paginación por cursor", "next_cursor opaco\nupdated_since = wm − 10 min", "pink", "api", 320)
    c = step(1130, y + 30, "Valida el total", "leídas == X-Total-Count\nsi no: no avanza el watermark", "teal",
             "check", 300)
    chips(1480, y + 26, ["429 → respeta Retry-After", "backoff exponencial + jitter, con tope",
                         "cambio de paginación = error explícito", "notas en texto libre → ai_extract"])
    d.arrow(start=a, end=b, stroke=C["gray"])
    d.arrow(start=b, end=c, stroke=C["gray"])
    d.arrow([(1430, y + 190), (2200, y + 190)], stroke=C["pink"], label="landing/collections/actions/")

    # Lane 4: buró
    y = y0 + 3 * lh
    a = step(380, y + 30, "¿A quién consultar?", "clientes sin informe\nen los últimos 180 días", "gray", "search", 330)
    b = step(760, y + 30, "BureauClient", "timeout 5 s · máx. 2 intentos\npresupuesto por corrida", "gray", "coin", 320)
    c = step(1130, y + 30, "Registro de costo", "consultas, intentos, fallas\ny $ por corrida", "teal", "chart", 300)
    chips(1480, y + 26, ["caché: nunca 2 veces el mismo DNI", "BudgetExceeded corta sin perder pendientes",
                         "tarea del job con max_retries = 0", "alerta si el costo del día > presupuesto"])
    d.arrow(start=a, end=b, stroke=C["gray"])
    d.arrow(start=b, end=c, stroke=C["gray"])
    d.arrow([(1430, y + 190), (2200, y + 190)], stroke=C["gray"], label="landing/bureau/")
    d.footer(40, 1240)
    return d


# =============================================================================== 03 medallion
@diagram
def medallion():
    d = Diagram("03-medallion", "Pipeline medallion (Lakeflow Declarative Pipelines)",
                "Un solo pipeline serverless publica en tres esquemas. Las tablas de la misma fila son la misma entidad.")
    cols = [(40, "Bronze", "bronze", "streaming tables · esquema explícito"),
            (560, "Silver", "silver", "AUTO CDC · idempotencia · máscaras"),
            (1100, "Gold", "gold", "materialized views + snapshot (job)"),
            (1640, "Vistas y métricas", "green", "lo que consultan dashboard y Genie")]
    top, rh = 230, 82
    for x, t, th, sub in cols:
        d.zone(x, 140, 500, 900, t, th, "layers" if th != "green" else "chart", sub)

    def tcard(col, row, name, tech, th, id_):
        x = cols[col][0] + 20
        y = top + row * rh
        st, bg, _ = THEMES[th]
        d.rect(x, y, 460, 64, st, bg, sw=2, id=id_)
        d.text(x + 14, y + 8, name, 17, C["ink"], MONO)
        d.text(x + 14, y + 36, tech, 13, C["gray"], SANS)
        return id_

    B = [("core_clients", "PII · CDC del core", "c"), ("core_applications", "solicitudes", "a"),
         ("core_loans", "UPSERT / DELETE", "l"), ("core_control", "conteos y sumas del core", "ctl"),
         ("core_installments", "cronograma de cuotas", "i"), ("payment_events", "2 flows: Event Hubs + archivos", "p"),
         ("collection_actions", "gestiones (API)", "ca"), ("bureau_runs", "costo por corrida", "br"),
         ("bureau_reports", "informes del buró", "b"), ("ticket_events", "tickets de negocio", "t")]
    for r, (n, t, k) in enumerate(B):
        tcard(0, r, "bronze." + n, t, "bronze", "B" + k)
    S = [("clients", "MASK sobre DNI, nombre, email, tel.", "c"), ("applications", "SCD1", "a"),
         ("loans", "SCD1 + APPLY AS DELETE", "l"), ("loans_history", "SCD2: historia de estados", "lh"),
         ("installments", "SCD1 + APPLY AS DELETE", "i"), ("payments", "MV agrupada por payment_id", "p"),
         ("collection_actions", "SCD1 por action_id", "ca"), ("payment_promises", "✨ ai_extract (fecha, monto)", "pp"),
         ("bureau_reports", "último informe por DNI (caché)", "b"), ("ops.tickets", "estado actual del ticket", "t")]
    for r, (n, t, k) in enumerate(S):
        tcard(1, r, ("silver." if "." not in n else "") + n, t, "violet" if k == "pp" else "silver", "S" + k)
    G = [(1, "dim_prestamos", "préstamo + originación + cliente sin PII", "dim", "gold"),
         (3, "ops.conciliacion_core", "core vs. silver (filas y $)", "conc", "teal"),
         (4, "portfolio_snapshot", "estado de cada préstamo a cada fecha", "snap", "gold"),
         (5, "pagos_diarios", "aprobados · rechazos · reversos", "pd", "gold"),
         (7, "promesas_pago", "¿se cumplió la promesa?", "prom", "gold"),
         (8, "costos_buro_diario", "intentos y $ por día", "cost", "gold")]
    for r, n, t, k, th in G:
        tcard(2, r, ("gold." if "." not in n else "") + n, t, th, "G" + k)
    V = [(3, "mv_cartera  (Metric View)", "mora oficial · saldo · buckets", "mv"),
         (4, "roll_rates", "transiciones entre buckets", "rr"),
         (5, "cosechas", "mora 30+ / originado por MOB", "co"),
         (6, "priorizacion_cobranza", "monto vencido × ops.prob_pago()", "pri"),
         (8, "legacy_mora_cobranzas", "NO USAR · solo para el postmortem #6", "leg")]
    for r, n, t, k in V:
        tcard(3, r, "gold." + n, t, "red" if k == "leg" else "green", "V" + k)

    g = C["gray"]
    for k in ["c", "a", "l", "i", "p", "ca", "b", "t"]:
        d.arrow(start="B" + k, end="S" + k, stroke=g)
    d.arrow(start="Bl", end="Slh", stroke=g)
    d.arrow(start="Bca", end="Spp", stroke=C["violet"])
    for k in ["c", "a", "l"]:
        d.arrow(start="S" + k, end="Gdim", stroke=g)
    d.arrow(start="Si", end="Gsnap", stroke=g)
    d.arrow(start="Sp", end="Gsnap", stroke=g)
    d.arrow(start="Sp", end="Gpd", stroke=g)
    d.arrow(start="Spp", end="Gprom", stroke=g)
    yr, yg = top + 7 * rh + 32, top + 8 * rh - 9
    d.arrow([(488, yr), (520, yr), (520, yg), (1085, yg), (1085, yg + 41), (1112, yg + 41)], stroke=C["gray"],
            dashed=True)
    d.arrow(start="Bctl", end="Gconc", stroke=C["teal"], dashed=True)
    for k in ["mv", "rr", "co", "pri"]:
        d.arrow(start="Gsnap", end="V" + k, stroke=g)
    d.arrow(start="Gprom", end="Vpri", stroke=g)

    # Pie: expectations y técnicas
    y = 1080
    d.text(40, y, "Calidad dentro del pipeline (expectations)", 24, C["ink"], HAND)
    x = 40
    for s, th in [("EXPECT … (warn): se registra", "yellow"), ("ON VIOLATION DROP ROW: sin clave no entra", "orange"),
                  ("_rescued_data IS NULL: detecta schema drift", "red"), ("monto_unico: un payment_id, un monto", "teal")]:
        x += d.chip(x, y + 44, s, th, size=15, h=34) + 14
    d.note(40, y + 100, 760, 110,
           "Incidente #1 — webhooks repetidos\nAntes: append + SUM de cada 'approved' → cuotas pagadas 2 veces.\n"
           "Ahora: silver.payments agrupa por payment_id. Llegue 1 o 5 veces, cuenta una.", "orange")
    d.note(830, y + 100, 760, 110,
           "Incidente #5 — hard delete en el core\nEl outbox emite _op = 'DELETE' y\nAUTO CDC … APPLY AS DELETE WHEN _op = 'DELETE'\n"
           "borra el préstamo y sus cuotas en silver.", "red")
    d.note(1620, y + 100, 520, 110,
           "✨ ai_extract sobre la nota del gestor:\n\"Promete pagar $45.300 el viernes 14/11\"\n"
           "→ {fecha_promesa: 14/11, monto: 45300}", "violet")
    d.footer(40, y + 240)
    return d


# =============================================================================== 04 snapshot
@diagram
def snapshot():
    d = Diagram("04-snapshot-y-metricas", "Snapshot de cartera y mora oficial",
                "Por qué el snapshot se reconstruye desde eventos, y cómo se define la mora (una sola vez, con dueño)")
    # Línea de tiempo
    d.zone(40, 140, 1240, 620, "Un reverso que llega 3 días tarde (incidente #2)", "orange", "clock")
    x0, y = 100, 330
    d.arrow([(x0, y), (1230, y)], stroke=C["ink"], sw=3)
    days = ["28/02", "01/03", "02/03", "03/03", "04/03", "05/03", "06/03", "07/03"]
    for i, day in enumerate(days):
        x = x0 + 40 + i * 140
        d.line([(x, y - 10), (x, y + 10)], C["ink"], sw=2, rough=0)
        d.text(x - 24, y + 18, day, 16, C["gray"])
    d.chip(x0 + 10, y - 60, "vence la cuota", "gray", size=14)
    d.chip(x0 + 130, y - 100, "pago aprobado", "green", size=14)
    d.line([(x0 + 180, y - 72), (x0 + 180, y - 10)], C["green"], sw=2, rough=0)
    d.chip(x0 + 600, y - 100, "event_ts del reverso: 04/03", "red", size=14)
    d.line([(x0 + 600, y - 72), (x0 + 600, y - 10)], C["red"], sw=2, rough=0)
    d.chip(x0 + 900, y - 60, "el evento LLEGA el 07/03", "red", size=14)
    d.arrow([(x0 + 940, y - 30), (x0 + 640, y - 30)], stroke=C["red"], dashed=True, curved=True)

    d.card(70, 420, 560, 140, "✗ Antes: snapshot con append", "Cada día se guardaba el estado del momento.\n"
           "Los días 04 a 06/03 quedaron 'al día' para siempre.\nEl cliente no entró a la lista de cobranza.", "red",
           "warning", body_size=15)
    d.card(670, 420, 580, 140, "✓ Ahora: reconstruido desde eventos", "cuota paga al corte D ⇔ aprobado antes del cierre de D\n"
           "y no revertido antes del cierre de D.\nCada hora: INSERT … REPLACE WHERE (últimos 7 días).", "green", "check",
           body_size=15)
    d.text(70, 600, "Resultado del reproceso:", 18, C["ink"], HAND)
    x = 300
    for day, dpd, th in [("02/03", "al día", "green"), ("03/03", "al día", "green"), ("04/03", "4 días", "red"),
                         ("05/03", "5 días", "red"), ("06/03", "6 días", "red")]:
        x += d.chip(x, 596, f"{day}: {dpd}", th, size=15) + 10
    d.text(70, 660, "test: tests/test_sql_spark.py::test_snapshot_reconstruye_el_pasado_con_reversos", 15, C["gray"], MONO)

    # Definiciones
    d.zone(1320, 140, 1000, 620, "Definiciones oficiales (dueño: Riesgo)", "green", "doc")
    d.card(1350, 220, 460, 110, "Saldo de capital", "capital de las cuotas no pagadas\na la fecha de corte", "gray",
           "coin", body_size=15)
    d.card(1830, 220, 460, 110, "Días de atraso (dpd)", "días desde el vencimiento impago\nmás antiguo (0 si vence hoy)",
           "gray", "calendar", body_size=15)
    d.text(1350, 360, "Buckets", 18, C["ink"], HAND)
    x = 1450
    for s, th in [("AL_DIA", "green"), ("1-30", "yellow"), ("31-60", "orange"), ("61-90", "red"), ("90+", "pink")]:
        x += d.chip(x, 356, s, th, size=16, w=110, h=32) + 12
    st, bg, _ = THEMES["green"]
    d.rect(1350, 420, 940, 120, C["green"], C["green_bg"], sw=3,
           label="MORA  =  saldo de capital con MÁS de 30 días de atraso  /  saldo de capital total", label_size=22,
           label_color=C["ink"])
    d.note(1350, 570, 460, 130, "Ejemplo del postmortem #6:\n1 préstamo grande al día ($900.000)\n3 chicos en mora ($100.000)\n"
           "por saldo: 8 %   ·   por cantidad: 50 %", "yellow")
    d.note(1830, 570, 460, 130, "Metric View gold.mv_cartera\nmedidas: Mora, Mora 90+, Saldo,\nSaldo en mora, Préstamos vigentes…\n"
           "Las medidas de saldo son STOCK:\nfiltrar una fecha de corte.", "green")

    # Roll rates y cosechas (esquemáticos)
    d.zone(40, 800, 1100, 520, "Roll rates (esquema)", "blue", "table", "de qué bucket a cuál pasa cada préstamo de un cierre de mes al siguiente")
    labs = ["AL_DIA", "1-30", "31-60", "61-90", "90+"]
    to = labs + ["CANCEL."]
    gx, gy, cw, ch = 220, 920, 130, 56
    for j, lab in enumerate(to):
        d.text(gx + j * cw + 20, gy - 32, lab, 15, C["gray"], MONO)
    for i, lab in enumerate(labs):
        d.text(80, gy + i * ch + 16, lab, 15, C["gray"], MONO)
        for j in range(len(to)):
            diag = (j == i + 1)
            stay = (j == i)
            color = C["red_bg"] if diag else C["green_bg"] if (stay and i == 0) else C["yellow_bg"] if stay else "#f8f9fa"
            d.rect(gx + j * cw, gy + i * ch, cw - 6, ch - 6, C["line"], color, sw=1, round_=False, rough=0)
    d.text(220, 1210, "rojo = empeora un bucket (lo que mira Riesgo) · 'desde' en filas, 'hacia' en columnas", 15,
           C["gray"])
    d.zone(1180, 800, 1140, 520, "Cosechas (esquema)", "violet", "chart", "mora 30+ sobre lo originado, por meses en libros (MOB)")
    ox, oy = 1260, 1240
    d.arrow([(ox, oy), (2260, oy)], stroke=C["ink"])
    d.arrow([(ox, oy), (ox, 900)], stroke=C["ink"])
    d.text(2150, oy + 10, "MOB →", 15, C["gray"])
    d.text(ox + 10, 900, "mora 30+", 15, C["gray"])
    d.line([(ox, oy), (ox + 250, oy - 40), (ox + 550, oy - 110), (ox + 950, oy - 160)], C["blue"], sw=4, curved=True)
    d.line([(ox, oy), (ox + 250, oy - 90), (ox + 550, oy - 230), (ox + 800, oy - 290)], C["red"], sw=4, curved=True)
    d.chip(ox + 960, oy - 180, "política v1", "blue", size=15)
    d.chip(ox + 810, oy - 320, "política v2 (desde jun-2026)", "red", size=15)
    d.text(ox + 40, 980, "Responde: \"¿los clientes nuevos son peores?\"\ncomparando cosechas al MISMO mes en libros", 17,
           C["gray"], HAND)
    d.footer(40, 1350)
    return d


# =============================================================================== 05 genie
@diagram
def genie():
    d = Diagram("05-genie-e-ia", "Genie Agents e IA",
                "El negocio pregunta en lenguaje natural sobre métricas gobernadas. Las respuestas se evalúan antes de ir a prod.")
    d.zone(40, 140, 380, 880, "Usuarios", "blue", "people")
    u = {}
    for i, (k, t, b) in enumerate([("dir", "Directorio", "\"¿cuál es la mora?\""), ("ri", "Analista de riesgo",
                                   "\"¿qué cosecha empeoró?\""), ("co", "Supervisor de cobranzas", "\"¿a quién llamo?\""),
                                  ("de", "Equipo de datos", "\"¿qué falló anoche?\"")]):
        u[k] = d.card(60, 230 + i * 190, 340, 120, t, b, "blue", "person")
    d.zone(460, 140, 700, 880, "Genie Agents (como código)", "violet", "robot", "src/genie/*.yml")
    ag = {}
    ag["r"] = d.card(490, 230, 640, 220, "AndesCrédito · Riesgo",
                     "• usa SIEMPRE MEASURE(`Mora`) de la Metric View\n• filtra UNA fecha de corte (saldos = stock)\n"
                     "• 'hoy' = última fecha, hora Argentina\n• 4 SQL de ejemplo · 5 preguntas de evaluación", "violet", "robot")
    ag["c"] = d.card(490, 490, 640, 200, "AndesCrédito · Cobranzas",
                     "• prioridad 1 = llamar primero (recupero esperado)\n• cumplimiento = CUMPLIDA / (CUMPLIDA + INCUMPLIDA)\n"
                     "• teléfonos enmascarados si no sos gestor", "violet", "robot")
    ag["o"] = d.card(490, 730, 640, 220, "AndesCrédito · DataOps",
                     "• tareas_fallidas(horas) · ultimas_fallas_de_job()\n• frescura_de_tablas() · controles_fallidos()\n"
                     "• tickets abiertos · costos (buró y DBUs)\n• responde causa probable + runbook", "violet", "robot")
    d.zone(1200, 140, 560, 880, "Fuentes gobernadas", "green", "shield")
    s = {}
    s["mv"] = d.card(1230, 230, 500, 120, "Metric View mv_cartera", "mora oficial con dueño y sinónimos\n(morosidad, NPL, tasa de mora…)",
                     "green", "chart")
    s["gv"] = d.card(1230, 390, 500, 120, "Vistas gold", "cosechas · roll_rates · priorización\npromesas_pago · pagos_diarios",
                     "gold", "table")
    s["ops"] = d.card(1230, 550, 500, 120, "ops.*", "data_quality_results · tickets\nconciliacion_core", "teal", "shield")
    s["sys"] = d.card(1230, 710, 500, 120, "system.lakeflow.* / billing", "corridas, tareas, costos", "gray", "table")
    s["fn"] = d.card(1230, 870, 500, 120, "Funciones UC (herramientas)", "SQL gobernado y versionado\nque el agente puede invocar",
                     "gray", "gear")
    for k, a in [("dir", "r"), ("ri", "r"), ("co", "c"), ("de", "o")]:
        d.arrow(start=u[k], end=ag[a], stroke=C["blue"])
    for a, b in [("r", "mv"), ("r", "gv"), ("c", "gv"), ("c", "mv"), ("o", "ops"), ("o", "sys"), ("o", "fn")]:
        d.arrow(start=ag[a], end=s[b], stroke=C["gray"])

    # Ciclo de evaluación
    d.zone(1800, 140, 560, 880, "Evaluación continua", "red", "check", "cómo sé que Genie responde bien")
    steps = [("1. benchmark en el YAML", "pregunta + SQL correcto", "doc"),
             ("2. deploy_genie.py", "crea/actualiza el agente (API)", "gear"),
             ("3. genie_eval.py", "pregunta a Genie y compara\ncon el SQL esperado (±0,5 %)", "search"),
             ("4. ops.genie_eval_results", "historial de aciertos", "table"),
             ("5. gate en deploy a prod", "si una falla, no se promueve", "lock")]
    prev = None
    for i, (t, b, ic) in enumerate(steps):
        cid = d.card(1830, 220 + i * 155, 500, 120, t, b, "red" if i == 4 else "gray", ic)
        if prev:
            d.arrow(start=prev, end=cid, stroke=C["red"])
        prev = cid

    # Incidente 6
    d.zone(40, 1060, 2320, 300, "Incidente #6: \"Genie dice otra cosa que el dashboard\"", "orange", "warning")
    d.card(70, 1150, 700, 170, "✗ Agente roto", "tabla cruda del snapshot, sin instrucciones\n\"¿cuál es la mora?\" → contó préstamos\n"
           "≈ 12 %  (el dashboard decía ≈ 9 %)", "red", "robot")
    d.arrow([(790, 1235), (870, 1235)], stroke=C["ink"], sw=3)
    d.card(890, 1150, 700, 170, "✓ Arreglo de gobierno (no de prompt)", "1 definición acordada → Metric View con dueño\n"
           "instrucciones + ejemplos versionados\nbenchmark \"¿cuál es la mora?\" en CI", "green", "shield")
    d.arrow([(1610, 1235), (1690, 1235)], stroke=C["ink"], sw=3)
    d.card(1710, 1150, 620, 170, "Reproducible", "python -m generators.chaos.inc06_genie_mora\npython scripts/genie_eval.py --agent riesgo",
           "gray", "terminal", mono_body=True, body_size=14)
    d.footer(40, 1390)
    return d


# =============================================================================== 06 cicd
@diagram
def cicd():
    d = Diagram("06-cicd-y-entornos", "CI/CD y entornos",
                "Declarative Automation Bundles + GitHub Actions. Nada se configura a mano en el workspace.")
    flow = [("Codespaces", "devcontainer: Python, Java,\nAzure CLI, Databricks CLI", "gray", "terminal"),
            ("Rama + PR", "feature/… → pull request", "orange", "git"),
            ("ci.yml", "ruff · tests (Spark local\n+ Postgres) · bundle validate", "blue", "check"),
            ("merge a main", "deploy.yml → target dev", "green", "git"),
            ("Aprobación", "GitHub Environment 'prod'\n(required reviewers)", "yellow", "person"),
            ("Deploy a prod", "bundle deploy + Genie\n+ evaluación (gate)", "violet", "shield")]
    ids = []
    for i, (t, b, th, ic) in enumerate(flow):
        ids.append(d.card(40 + i * 395, 160, 360, 130, t, b, th, ic))
    for a, b in zip(ids, ids[1:], strict=False):
        d.arrow(start=a, end=b, stroke=C["gray"], sw=3)

    d.zone(40, 340, 1150, 560, "Qué corre la CI en cada PR", "blue", "check")
    for i, (t, b) in enumerate([("Lint", "ruff (pyflakes, isort, bugbear, pyupgrade)"),
                                ("Unitarios", "reglas de mora, clientes HTTP con MockTransport"),
                                ("SQL real con Spark local", "el SQL del repo: pagos, snapshot, prob_pago"),
                                ("Integración con Postgres", "seed → API → extractores → hard delete"),
                                ("Archivos del proyecto", "bundle, dashboard, Genie, contratos, postmortems"),
                                ("Sin secretos", "git grep de claves y connection strings"),
                                ("bundle validate", "dev y prod (si hay workspace configurado)")]):
        d.chip(70, 420 + i * 64, t, "blue", size=16, w=300, h=44)
        d.text(390, 430 + i * 64, b, 16, C["gray"])

    d.zone(1230, 340, 1150, 560, "Un bundle, dos entornos", "green", "layers", "databricks.yml · targets")
    hdr = ["", "dev", "prod"]
    rows = [("catálogo", "andes_credito_dev", "andes_credito_prod"), ("modo", "development", "production"),
            ("schedule", "PAUSED", "UNPAUSED (cada hora)"), ("pagos en vivo", "archivos", "Event Hubs"),
            ("corre como", "tu usuario", "service principal"), ("Genie", "deploy", "deploy + evaluación"),
            ("root_path", "~/.bundle/…", "/Shared/.bundle/…")]
    cx = [1260, 1520, 1930]
    for j, h in enumerate(hdr):
        if h:
            d.chip(cx[j], 420, h, "green" if h == "dev" else "violet", size=17, w=380, h=40)
    for i, r in enumerate(rows):
        y = 480 + i * 56
        d.line([(1260, y - 6), (2350, y - 6)], C["line"], sw=1, rough=0)
        d.text(cx[0], y + 8, r[0], 16, C["gray"], SANS)
        d.text(cx[1] + 10, y + 8, r[1], 16, C["ink"], MONO)
        d.text(cx[2] + 10, y + 8, r[2], 16, C["ink"], MONO)

    d.zone(40, 940, 2340, 300, "Qué despliega el bundle", "red", "databricks")
    x = 70
    for t, b, ic, th in [("Esquemas + Volume", "raw · bronze · silver\ngold · ops", "folder", "yellow"),
                         ("Pipeline", "Lakeflow Declarative\nserverless", "layers", "bronze"),
                         ("3 Jobs", "hourly · bootstrap\nreprocess_snapshot", "gear", "gray"),
                         ("Dashboard", "AI/BI · Directorio", "chart", "violet"),
                         ("3 Alertas SQL", "frescura · costo\nsalto de mora", "bolt", "orange"),
                         ("Wheel", "andes_credito\n(uv build)", "doc", "blue")]:
        d.card(x, 1020, 360, 130, t, b, th, ic)
        x += 385
    d.footer(40, 1270)
    return d


# =============================================================================== 07 gobierno
@diagram
def gobierno():
    d = Diagram("07-gobierno-y-seguridad", "Gobierno y seguridad",
                "Unity Catalog: quién ve qué. PII enmascarada por columna. Ningún secreto en el código.")
    d.zone(40, 140, 1180, 640, "Permisos por grupo", "green", "lock")
    groups = ["data_engineers", "riesgo_analistas", "cobranzas_gestores", "directorio"]
    schemas = [("raw / bronze", ["✓", "", "", ""]), ("silver (PII)", ["✓", "", "", ""]),
               ("gold", ["✓", "✓", "✓", "mv · cosechas\nroll_rates"]), ("ops", ["✓", "prob_pago()", "prob_pago()", ""])]
    x0, y0, cw, rh = 300, 250, 225, 110
    for j, g in enumerate(groups):
        d.chip(x0 + j * cw, y0 - 50, g, "blue", size=14, w=cw - 10, h=36)
    for i, (sch, vals) in enumerate(schemas):
        y = y0 + i * rh
        d.chip(70, y + 30, sch, "gray", size=15, w=210, h=40)
        for j, v in enumerate(vals):
            color = C["green_bg"] if v else "#f8f9fa"
            d.rect(x0 + j * cw, y, cw - 10, rh - 12, C["line"], color, sw=1, rough=0, label=v or "—", label_size=16 if v == "✓" else 13,
                   label_color=C["green"] if v else C["muted"])
    d.text(70, 710, "Las vistas gold usan permisos del dueño: el analista consulta gold sin acceso a silver.", 16, C["gray"])

    d.zone(1260, 140, 1100, 640, "Máscara de columna sobre PII", "pink", "mask", "silver.clients: dni, full_name, email, phone")
    d.card(1290, 230, 1040, 110, "ops.mask_pii(valor)", "CASE WHEN is_account_group_member('pii_readers')\n"
           "       OR is_account_group_member('cobranzas_gestores') THEN valor ELSE '***' || right(valor, 3) END",
           "pink", "gear", mono_body=True, body_size=14)
    d.text(1290, 370, "La misma fila, dos usuarios:", 20, C["ink"], HAND)
    for i, (who, th, vals) in enumerate([("analista de riesgo", "gray", ["***678", "***rez", "***com", "***321"]),
                                          ("gestor de cobranzas", "green", ["31245678", "Ana Pérez", "ana.perez@mail.com",
                                                                            "+54 9 11 4567-4321"])]):
        y = 420 + i * 170
        d.i_person(1290, y, 70, th)
        d.text(1370, y + 20, who, 18, C["ink"])
        for j, v in enumerate(vals):
            d.chip(1290 + j * 260, y + 90, v, th, size=15, w=245, h=40, font=MONO)
    d.text(1290, 740, "datos simulados (Faker) · la identidad del job del buró está en pii_readers", 15, C["muted"])

    d.zone(40, 820, 2320, 400, "Secretos: de Azure Key Vault al job, sin pasar por el código", "yellow", "key")
    cards = [("deploy.sh", "genera secretos aleatorios\ny los guarda en Key Vault", "terminal", "gray"),
             ("Azure Key Vault", "pg-core-dsn · api-base-url\ncobranzas-* · bureau-api-key\neventhub-connection-string", "key", "yellow"),
             ("Secret scope", "andes-credito\n(respaldado por Key Vault)", "lock", "red"),
             ("Jobs y pipeline", "dbutils.secrets.get(…)\nen local: variables de entorno", "gear", "gray"),
             ("CI/CD", "service principal OAuth\nsecrets de GitHub", "git", "orange")]
    prev = None
    for i, (t, b, ic, th) in enumerate(cards):
        cid = d.card(70 + i * 460, 920, 420, 150, t, b, th, ic)
        if prev:
            d.arrow(start=prev, end=cid, stroke=C["yellow"], sw=3)
        prev = cid
    d.text(70, 1110, "CI bloquea el PR si encuentra connection strings, SharedAccessKey o tokens dapi… en el repo. .env está en .gitignore.",
           16, C["gray"])
    d.footer(40, 1250)
    return d


# =============================================================================== 08 incidentes
@diagram
def incidentes():
    d = Diagram("08-incidentes", "Ciclo de un incidente y los 6 incidentes provocados",
                "Lo más real: el pipeline NO falla pero los números están mal. Así se detecta, se arregla y no vuelve.")
    import math
    cx, cy, rx, ry = 690, 740, 540, 420
    steps = [("Caos", "script de generators/chaos", "terminal", "gray"),
             ("Síntoma", "falla, o peor: datos mal", "warning", "red"),
             ("Ticket", "ops.tickets: \"los números\nde ayer están raros\"", "ticket", "orange"),
             ("Investigar", "Genie DataOps · system tables\nexpectations · linaje", "search", "blue"),
             ("Reproducir", "en dev con la muestra\nque rompió", "terminal", "cyan"),
             ("Arreglar + test", "el test que lo habría\ndetectado · PR · CI", "check", "green"),
             ("Reprocesar", "reprocess_snapshot\n(idempotente)", "calendar", "teal"),
             ("Postmortem", "docs/postmortems/\nsin culpables", "doc", "violet")]
    ids = []
    for i, (t, b, ic, th) in enumerate(steps):
        a = -math.pi / 2 + i * 2 * math.pi / len(steps)
        x, y = cx + rx * math.cos(a) - 140, cy + ry * math.sin(a) - 55
        ids.append(d.card(x, y, 280, 110, t, b, th, ic, title_size=19, body_size=14, icon_size=42))
        d.badge(x - 14, y - 14, i + 1, th if th != "gray" else "red", r=36)
    for a, b in zip(ids, ids[1:] + ids[:1], strict=False):
        d.arrow(start=a, end=b, stroke=C["gray"], sw=3)
    d.ellipse(cx - 130, cy - 70, 260, 140, C["red"], C["red_soft"], label="incidente", label_size=26, font=HAND)

    inc = [(1, "Webhooks reenviados", "mora baja de golpe", "pagos por payment_id", "test_pagos_idempotentes", "card"),
           (2, "Reverso 3 días tarde", "cliente 'al día' que no lo está", "snapshot desde eventos + 7 días",
            "test_snapshot_reconstruye_…", "clock"),
           (3, "Montos en double", "no cierra por centavos", "DECIMAL(18,2) + conciliación", "test_float_no_concilia", "coin"),
           (4, "Buró lento + reintentos", "factura x3", "caché · 2 intentos · presupuesto", "test_buro_cache_presupuesto…",
            "bank"),
           (5, "Hard delete en el core", "préstamos fantasma", "outbox + APPLY AS DELETE", "test_…hard_delete", "warning"),
           (6, "Genie responde mal", "12 % vs 9 %", "Metric View + benchmarks", "genie_eval.py en CI", "robot")]
    for i, (n, t, sym, fix, test, ic) in enumerate(inc):
        y = 160 + i * 200
        d.rect(1420, y, 1080, 175, C["orange"], C["orange_soft"], sw=2)
        d.badge(1400, y - 12, n, "orange", r=44)
        getattr(d, f"i_{ic}")(1450, y + 20, 56, "orange")
        d.text(1530, y + 18, t, 22, C["ink"])
        d.text(1530, y + 56, "síntoma:  " + sym, 16, C["red"])
        d.text(1530, y + 86, "fix:  " + fix, 16, C["green"])
        d.text(1530, y + 118, "test:  " + test, 15, C["gray"], MONO)
        d.chip(2300, y + 20, f"postmortem 0{n}", "violet", size=14)
    d.footer(40, 1380)
    return d


# =============================================================================== 09 modelo
@diagram
def modelo():
    d = Diagram("09-modelo-de-datos", "Modelo de datos",
                "Core transaccional (Postgres) → eventos de pago → snapshot diario. Montos siempre DECIMAL(18,2).")

    def entity(x, y, w, title, cols, th, id_):
        h = 52 + 26 * len(cols)
        st, bg, _ = THEMES[th]
        d.rect(x, y, w, h, st, "#ffffff", sw=2, id=id_)
        d.rect(x, y, w, 46, st, bg, sw=2, label=title, label_size=18, label_color=C["ink"], font=MONO)
        for i, c in enumerate(cols):
            color = C["red"] if c.startswith("PK") else C["blue"] if c.startswith("FK") else C["ink"]
            d.text(x + 14, y + 56 + i * 26, c, 15, color, MONO)
        return id_

    entity(40, 150, 420, "core.clients", ["PK client_id", "dni  (PII)", "full_name  (PII)", "email, phone  (PII)",
                                          "province · segment · activity", "updated_at"], "blue", "E_cl")
    entity(540, 150, 440, "core.applications", ["PK application_id", "FK client_id", "requested_amount", "term_months",
                                                "policy_version  v1 | v2", "bureau_score · decision"], "blue", "E_ap")
    entity(1060, 150, 440, "core.loans", ["PK loan_id", "FK application_id", "FK client_id", "principal · annual_rate",
                                          "disbursed_at · status", "collection_channel · bank"], "blue", "E_lo")
    entity(1580, 150, 440, "core.installments", ["PK installment_id", "FK loan_id", "installment_number · due_date",
                                                 "principal + interest = total", "paid_amount · status", "updated_at"], "blue",
           "E_in")
    entity(1580, 560, 440, "payment_events", ["event_id  (una entrega)", "payment_id  (un pago)", "FK installment_id",
                                              "event_type  approved | rejected | reversed", "amount · channel · bank",
                                              "event_ts · sent_at · received_at"], "orange", "E_pe")
    entity(1060, 560, 440, "cobranzas.actions", ["PK action_id", "FK loan_id", "collector_id · channel", "result  PROMESA | …",
                                                 "notes  (texto libre)", "updated_at"], "pink", "E_ac")
    entity(540, 560, 440, "core.deleted_records", ["PK id  (incremental)", "table_name", "record_id", "deleted_at",
                                                   "← trigger AFTER DELETE"], "red", "E_del")
    entity(40, 560, 420, "buro (API)", ["dni", "score 300-900", "situacion_bcra", "deuda_total", "_query_cost  $350"], "gray",
           "E_bu")
    entity(540, 960, 900, "gold.portfolio_snapshot   (grano: snapshot_date × loan_id)",
           ["snapshot_date · loan_id · client_id · cosecha · months_on_book",
            "principal · outstanding_principal · overdue_amount · overdue_installments",
            "dpd · bucket · en_mora (dpd > 30)",
            "collection_channel · bank · policy_version · score_band · segment · activity · province"], "gold", "E_sn")
    entity(1580, 960, 440, "gold.mv_cartera  (Metric View)", ["Mora = Saldo en mora / Saldo", "Mora 90+", "Saldo de capital",
                                                              "Préstamos vigentes / en mora", "15 dimensiones"], "green",
           "E_mv")
    for a, b, lab in [("E_cl", "E_ap", "1:N"), ("E_ap", "E_lo", "1:1"), ("E_lo", "E_in", "1:N"), ("E_in", "E_pe", "1:N"),
                      ("E_lo", "E_ac", "1:N"), ("E_lo", "E_del", "DELETE"), ("E_cl", "E_bu", "dni"), ("E_pe", "E_sn", None),
                      ("E_sn", "E_mv", None)]:
        d.arrow(start=a, end=b, label=lab, stroke=C["gray"])
    d.arrow([(2028, 300), (2070, 300), (2070, 900), (1300, 900), (1300, 952)], stroke=C["gray"], dashed=True,
            label="cuotas")
    d.footer(40, 1220)
    return d


# =============================================================================== 10 orquestación
@diagram
def orquestacion():
    d = Diagram("10-orquestacion", "Orquestación (Lakeflow Jobs)",
                "Tres jobs definidos en resources/jobs.yml. Serverless, con la librería andes_credito como wheel.")
    d.zone(40, 140, 2320, 520, "andes_credito_hourly", "blue", "clock", "cada hora a los :07 (hora Argentina) · max_concurrent_runs = 1")
    t = {}
    t["c"] = d.card(80, 240, 360, 120, "extract_core", "2 reintentos · 1 min", "gray", "db")
    t["k"] = d.card(80, 420, 360, 120, "extract_collections", "2 reintentos · 1 min", "gray", "api")
    t["p"] = d.card(560, 330, 360, 120, "pipeline", "Lakeflow Declarative\n(bronze → silver → gold)", "red", "layers")
    t["b"] = d.card(1040, 240, 360, 120, "extract_bureau", "max_retries = 0 (cuesta $)", "orange", "coin")
    t["s"] = d.card(1040, 420, 360, 120, "snapshot", "REPLACE WHERE últimos 7 días", "gold", "calendar")
    t["q"] = d.card(1520, 420, 360, 120, "quality_checks", "falla si algún control = FAIL", "teal", "shield")
    t["n"] = d.card(1990, 330, 340, 120, "Notificación", "mail on_failure\n+ alertas SQL", "orange", "mail")
    for a, b in [("c", "p"), ("k", "p"), ("p", "b"), ("p", "s"), ("s", "q"), ("q", "n")]:
        d.arrow(start=t[a], end=t[b], stroke=C["gray"], sw=3)
    d.text(1040, 580, "los informes del buró que trae esta corrida entran al pipeline en la siguiente", 15, C["gray"], HAND)

    d.zone(40, 700, 1400, 460, "andes_credito_bootstrap", "green", "gear", "una vez por entorno (y tras cambios de DDL)")
    prev = None
    for i, (n, b) in enumerate([("ddl", "funciones UC\ntablas ops / snapshot"), ("extract_core --full", "carga completa"),
                                ("pipeline", "primer refresh"), ("snapshot_backfill", "desde 2025-08-01\n(por mes)"),
                                ("gold_views_and_grants", "vistas · Metric View\npermisos")]):
        x, y = 70 + i * 270, 820
        cid = d.card(x, y, 240, 150, n, b, "green", None, title_size=17)
        if prev:
            d.arrow(start=prev, end=cid, stroke=C["green"], sw=2)
        prev = cid

    d.zone(1480, 700, 880, 460, "andes_credito_reprocess_snapshot", "violet", "calendar", "manual · parámetros start_date / end_date")
    d.card(1510, 790, 820, 130, "snapshot (idempotente)", "databricks bundle run andes_credito_reprocess_snapshot\n"
           "  --params start_date=2026-11-01,end_date=2026-11-28", "violet", "terminal", mono_body=True, body_size=14)
    d.note(1510, 960, 820, 120, "Cuándo usarlo:\n• un reverso o un borrado más viejo que la ventana de 7 días\n"
           "• un cambio en la regla de días de atraso → desde 2025-08-01\n• después de arreglar un incidente (paso 7 del ciclo)", "violet")
    d.footer(40, 1190)
    return d


# =============================================================================== 11 casos
@diagram
def casos():
    d = Diagram("11-casos-y-escenario-ciego", "Casos de negocio, escenario ciego y datos reales",
                "Cómo se garantiza que las respuestas no estén 'arregladas' por quien inventó los datos")
    # Escenario ciego
    d.zone(40, 140, 1140, 560, "1 · Escenario ciego", "violet", "lock", "nadie sabe la respuesta hasta el final")
    cat = d.card(70, 230, 330, 300, "Catálogo de causas", "política más laxa\nfalla de débito de un banco\nsuba de tasa\n"
                 "recorte de cobranzas\nfraude por un partner\nmás préstamos a 18 meses", "gray", "doc", body_size=15)
    sor = d.card(450, 230, 300, 130, "Sorteo secreto", "2 a 4 causas, fechas\ny fuerzas al azar", "violet", "sparkle")
    sel = d.card(450, 400, 300, 130, "Sello SHA-256", "se publica solo el hash\n(el detalle queda fuera del repo)", "violet",
                 "lock")
    sim = d.card(800, 230, 350, 130, "Simulador de la empresa", "16 meses de préstamos, pagos,\ngestiones y rechazos", "blue",
                 "gear")
    rev = d.card(800, 400, 350, 130, "Revelar al final", "python -m generators.escenario revelar\n(el hash tiene que coincidir)",
                 "red", "check", mono_body=False)
    d.arrow(start=cat, end=sor, stroke=C["gray"])
    d.arrow(start=sor, end=sim, stroke=C["violet"])
    d.arrow(start=sor, end=sel, stroke=C["violet"])
    d.arrow(start=sel, end=rev, stroke=C["violet"], dashed=True)
    d.note(70, 570, 1080, 100, "Las conclusiones del análisis se commitean ANTES de revelar: el historial de git es la prueba.\n"
           "Resultado: 2 de 2 causas, fechas y parámetros exactos · 4 de 4 descartes · error: no separó la maduración de la cartera.",
           "violet", size=16)

    # Datos reales
    d.zone(1220, 140, 1140, 560, "2 · Datos reales de Argentina", "cyan", "bank", "la única fuente no simulada")
    ind = d.card(1250, 230, 330, 140, "INDEC (datos.gob.ar)", "IPC · índice de salarios\nEMAE por sector", "cyan", "chart")
    bcra = d.card(1250, 420, 330, 140, "BCRA (API pública)", "BADLAR · préstamos personales\ninflación · tipo de cambio",
                  "cyan", "bank")
    mac = d.card(1640, 230, 330, 140, "Riesgo por rubro", "actividad del sector y salario\nreal mueven la mora simulada",
                 "orange", "bolt")
    sil = d.card(1640, 420, 330, 140, "silver.macro_mensual", "en el lakehouse, para cruzar\ncon la mora y para Genie", "silver",
                 "table")
    hall = d.card(2020, 230, 310, 330, "Lo que dicen", "• salario real: de +14 %\n  (2025) a −3 % (2026)\n"
                  "• comercio e industria\n  caen; gastronomía crece\n• BADLAR 22,4 % =\n  costo de fondeo (caso 3)",
                  "yellow", "search", body_size=15)
    d.arrow(start=ind, end=mac, stroke=C["cyan"])
    d.arrow(start=ind, end=sil, stroke=C["cyan"])
    d.arrow(start=bcra, end=sil, stroke=C["cyan"])
    d.arrow(start=mac, end=hall, stroke=C["gray"], dashed=True)
    d.note(1250, 600, 1080, 70, "Snapshot versionado en generators/data/macro_real.json (reproducible) + job extract_public_data en vivo.",
           "cyan", size=16)

    # Método
    d.zone(40, 740, 2320, 330, "3 · Método de cada caso (como en una empresa)", "green", "check")
    steps = [("Pregunta", "como llega:\nvaga y urgente", "person"), ("Ambigüedad", "¿qué período, qué\ndefinición, qué grupo?", "warning"),
             ("Aclarar", "preguntas al área\ny supuestos", "headset"), ("Definir", "una definición\nescrita y con dueño", "doc"),
             ("Analizar", "vistas gold.caso_*\n+ controles de mezcla", "table"), ("Decidir", "qué hace la empresa\ny cuánta plata", "coin"),
             ("Genie", "qué debe responder\n+ benchmark en CI", "robot")]
    prev = None
    for i, (t, b, ic) in enumerate(steps):
        cid = d.card(70 + i * 325, 840, 295, 130, t, b, "green" if i not in (1, 6) else ("orange" if i == 1 else "violet"), ic,
                     body_size=14, icon_size=44)
        if prev:
            d.arrow(start=prev, end=cid, stroke=C["green"], sw=3)
        prev = cid
    d.text(70, 1000, "8 casos: ¿por qué subió la mora? · ¿cuál es la mora? · ¿conviene prestar a scores bajos? · ¿banco o clientes? · "
           "¿sirven las promesas? · ¿cuánto vamos a perder? · ¿sirve la lista? · ¿es la economía?", 16, C["gray"])

    # Laboratorio
    d.zone(40, 1110, 2320, 260, "4 · Verdad de laboratorio: aporte real de cada causa (contrafactuales con la misma semilla)",
           "red", "search")
    x = 70
    for s_, th in [("mora real: 5,4 % → 9,2 %", "gray"), ("sin recorte de cobranzas: −0,9 pts hoy", "pink"),
                   ("sin política laxa: −0,65 pts hoy / −1,2 de la suba", "violet"), ("sin economía real: −0,4 pts hoy", "cyan"),
                   ("sin causas internas: igual sube 2,3 (maduración)", "orange")]:
        x += d.chip(x, 1210, s_, th, size=17, h=48) + 22
    d.text(70, 1290, "Lección: '¿cuánto explica cada causa?' depende de si se pregunta por la suba o por el nivel; "
           "y una cartera joven sube de mora aunque no pase nada.", 17, C["red"], HAND)
    d.footer(40, 1400)
    return d


if __name__ == "__main__":
    BUILD.mkdir(parents=True, exist_ok=True)
    only = sys.argv[1:]
    for fn in ALL:
        if not only or any(o in fn.__name__ for o in only):
            print("skeleton", fn().save(BUILD).name)
