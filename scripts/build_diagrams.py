"""Genera los diagramas Excalidraw de docs/arquitectura (abrilos en excalidraw.com o con la extensión de VS Code).

    python scripts/build_diagrams.py
"""

import json
import random
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "docs" / "arquitectura"
COLORS = {"fuente": "#ffec99", "azure": "#a5d8ff", "dbx": "#ffc9c9", "gold": "#b2f2bb", "consumo": "#d0bfff",
          "ops": "#e9ecef"}


class Diagram:
    def __init__(self):
        self.elements = []
        self.ids = {}

    def _base(self, kind, x, y, w, h, **kw):
        eid = f"e{len(self.elements)}"
        el = {"id": eid, "type": kind, "x": x, "y": y, "width": w, "height": h, "angle": 0, "strokeColor": "#1e1e1e",
              "backgroundColor": "transparent", "fillStyle": "solid", "strokeWidth": 1, "strokeStyle": "solid",
              "roughness": 1, "opacity": 100, "groupIds": [], "frameId": None, "roundness": None,
              "seed": random.randint(1, 10**9), "version": 1, "versionNonce": random.randint(1, 10**9),
              "isDeleted": False, "boundElements": [], "updated": 1, "link": None, "locked": False, **kw}
        self.elements.append(el)
        return el

    def box(self, key, label, x, y, w=220, h=70, color="fuente"):
        rect = self._base("rectangle", x, y, w, h, backgroundColor=COLORS[color], roundness={"type": 3})
        text = self._base("text", x + 8, y + 8, w - 16, h - 16, text=label, fontSize=15, fontFamily=2,
                          textAlign="center", verticalAlign="middle", containerId=rect["id"], originalText=label,
                          lineHeight=1.25, autoResize=True)
        rect["boundElements"].append({"type": "text", "id": text["id"]})
        self.ids[key] = rect
        return rect

    def title(self, label, x, y, size=28):
        self._base("text", x, y, 900, size + 10, text=label, fontSize=size, fontFamily=2, textAlign="left",
                   verticalAlign="top", containerId=None, originalText=label, lineHeight=1.25, autoResize=True)

    def arrow(self, a, b, label=None):
        ra, rb = self.ids[a], self.ids[b]
        x1, y1 = ra["x"] + ra["width"], ra["y"] + ra["height"] / 2
        x2, y2 = rb["x"], rb["y"] + rb["height"] / 2
        if rb["x"] <= ra["x"] + ra["width"]:  # flecha vertical
            x1, y1 = ra["x"] + ra["width"] / 2, ra["y"] + ra["height"]
            x2, y2 = rb["x"] + rb["width"] / 2, rb["y"]
        arr = self._base("arrow", x1, y1, x2 - x1, y2 - y1, points=[[0, 0], [x2 - x1, y2 - y1]],
                         startBinding={"elementId": ra["id"], "focus": 0, "gap": 4},
                         endBinding={"elementId": rb["id"], "focus": 0, "gap": 4},
                         startArrowhead=None, endArrowhead="arrow", lastCommittedPoint=None, roundness={"type": 2})
        ra["boundElements"].append({"type": "arrow", "id": arr["id"]})
        rb["boundElements"].append({"type": "arrow", "id": arr["id"]})
        if label:
            self._base("text", (x1 + x2) / 2 - 60, (y1 + y2) / 2 - 22, 120, 18, text=label, fontSize=12, fontFamily=2,
                       textAlign="center", verticalAlign="top", containerId=None, originalText=label, lineHeight=1.25,
                       autoResize=True)

    def save(self, name):
        OUT.mkdir(parents=True, exist_ok=True)
        doc = {"type": "excalidraw", "version": 2, "source": "https://excalidraw.com", "elements": self.elements,
               "appState": {"viewBackgroundColor": "#ffffff", "gridSize": None}, "files": {}}
        (OUT / name).write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")


def general():
    d = Diagram()
    d.title("AndesCrédito — arquitectura general", 40, 10)
    d.box("app", "App de clientes\n(solicitudes, préstamos)", 40, 90)
    d.box("proc", "Procesador de pagos\n(webhooks)", 40, 200)
    d.box("cc", "Call center\n(gestiones)", 40, 310)
    d.box("buro", "Buró de crédito\n(API paga)", 40, 420)
    d.box("neon", "Core de préstamos\nPostgres (Neon)", 330, 90, color="azure")
    d.box("api", "API de la empresa\nAzure App Service", 330, 255, color="azure")
    d.box("eh", "Azure Event Hubs\n'pagos'", 330, 420, color="azure")
    d.box("lake", "Azure Databricks\nUnity Catalog\nbronze → silver → gold", 640, 220, 260, 120, color="dbx")
    d.box("mv", "Metric View\n'mora oficial'", 980, 120, color="gold")
    d.box("dash", "Dashboard\nDirectorio", 980, 240, color="consumo")
    d.box("genie", "Genie Agents\nRiesgo · Cobranzas · DataOps", 980, 360, color="consumo")
    d.arrow("app", "neon")
    d.arrow("proc", "api", "HMAC")
    d.arrow("cc", "api")
    d.arrow("buro", "api")
    d.arrow("api", "eh")
    d.arrow("neon", "lake", "incremental")
    d.arrow("api", "lake", "REST")
    d.arrow("eh", "lake", "Kafka")
    d.arrow("lake", "mv")
    d.arrow("lake", "dash")
    d.arrow("lake", "genie")
    d.save("01-general.excalidraw")


def detallado():
    d = Diagram()
    d.title("AndesCrédito — detalle de la plataforma de datos", 40, 10)
    y0 = 90
    d.box("j_core", "extract_core\nupdated_at + outbox DELETE\n+ archivo de control", 40, y0, 240, 80, "azure")
    d.box("j_col", "extract_collections\nOAuth2 · cursor · 429\nX-Total-Count", 40, y0 + 110, 240, 80, "azure")
    d.box("j_buro", "extract_bureau\ncaché 180 d · 2 intentos\npresupuesto por corrida", 40, y0 + 220, 240, 80, "azure")
    d.box("eh", "Event Hubs 'pagos'\n(at-least-once)", 40, y0 + 330, 240, 70, "azure")
    d.box("vol", "Volume raw.landing\ncore/ collections/ bureau/\npayments/backfill ops/tickets", 340, y0 + 110, 250, 90, "ops")
    d.box("bronze", "BRONZE (streaming tables)\nesquema explícito = contrato\n_rescued_data + expectations", 650, y0 + 110, 260, 90, "dbx")
    d.box("silver", "SILVER\nAUTO CDC (SCD1/SCD2, DELETE)\npayments por payment_id\nai_extract de promesas", 970, y0 + 110, 270, 100, "dbx")
    d.box("gold_p", "GOLD (pipeline)\ndim_prestamos · pagos_diarios\npromesas_pago · costos_buro", 970, y0 + 270, 270, 90, "gold")
    d.box("snap", "gold.portfolio_snapshot\nREPLACE WHERE (7 días)\nreconstruido desde eventos", 650, y0 + 270, 260, 90, "gold")
    d.box("views", "Vistas: roll_rates · cosechas\npriorizacion_cobranza\nMetric View mv_cartera", 650, y0 + 400, 260, 90, "gold")
    d.box("qa", "quality_checks\nconciliación · frescura\nunicidad · costo · expectations", 970, y0 + 400, 270, 90, "ops")
    d.box("cons", "Dashboard · Alertas SQL\nGenie Riesgo / Cobranzas\nGenie DataOps (system tables + UC functions)", 1300, y0 + 270, 300, 100, "consumo")
    for a in ["j_core", "j_col", "j_buro"]:
        d.arrow(a, "vol")
    d.arrow("eh", "bronze", "Kafka")
    d.arrow("vol", "bronze", "Auto Loader")
    d.arrow("bronze", "silver")
    d.arrow("silver", "gold_p")
    d.arrow("silver", "snap")
    d.arrow("snap", "views")
    d.arrow("views", "qa")
    d.arrow("gold_p", "cons")
    d.save("02-detallado.excalidraw")


if __name__ == "__main__":
    random.seed(7)
    general()
    detallado()
    print(f"diagramas en {OUT}")
