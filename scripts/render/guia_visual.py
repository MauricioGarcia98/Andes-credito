"""Guía visual paso a paso para levantar AndesCrédito: una imagen por paso → docs/capturas/guia/.

Fuentes:
- Salidas REALES: la consola de Azure (bootstrap OIDC), la corrida de GitHub Actions (pasos y tiempos, leídos de
  la API de GitHub) y Terraform (extracto del log). Se guardan en data/guia/ y se dibujan como ventanas.
- ILUSTRACIONES (marcadas como tales): pantallas que piden login personal (GitHub Settings, consola de cuenta de
  Databricks). Muestran dónde hacer clic; no son capturas.

    python scripts/render/guia_visual.py && node scripts/render/screenshot.js docs/capturas/guia/html/*.html
"""

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "guia"
OUT = ROOT / "docs" / "capturas" / "guia" / "html"

BASE = """body{margin:0;background:#eef1f5;font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;padding:28px}
.win{max-width:1180px;margin:auto;border-radius:12px;overflow:hidden;box-shadow:0 18px 50px rgba(0,0,0,.2);background:#fff}
.tag{display:inline-block;font-size:12px;border-radius:20px;padding:2px 10px;margin:0 0 10px;font-weight:600}
.real{background:#e3f6ea;color:#1a7f37}.ilus{background:#fff4d6;color:#9a6700}
.paso{font-size:13px;color:#5b6470;margin-bottom:6px}"""

TERM = """.bar{background:#2b2b3c;padding:10px 14px;display:flex;align-items:center;gap:8px}
.dot{width:12px;height:12px;border-radius:50%}.r{background:#ff5f57}.y{background:#febc2e}.g{background:#28c840}
.title{color:#cdd6f4;font-size:13px;margin-left:12px;opacity:.85}
pre{margin:0;padding:18px 20px;background:#1e1e2e;color:#cdd6f4;font:13.5px/1.5 Menlo,Consolas,monospace;white-space:pre-wrap}
.p{color:#a6e3a1}.c{color:#f9e2af}.ok{color:#a6e3a1}.dim{color:#7f849c}.hi{color:#89b4fa}"""


def save(name: str, body: str, css: str = "") -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.html").write_text(
        f"<!doctype html><html><head><meta charset='utf-8'><style>{BASE}{css}</style></head><body>"
        # contenedor externo .win: screenshot.js recorta el primer .win, así entran la etiqueta y la ventana
        f"<div class='win' style='background:#eef1f5;box-shadow:none;padding:6px 10px 14px'>{body}</div></body></html>",
        encoding="utf-8")
    print("ok", name)


def esc(s) -> str:
    return html.escape(str(s))


def encabezado(paso: str, real: bool) -> str:
    tag = ("<span class='tag real'>Salida real</span>" if real
           else "<span class='tag ilus'>Ilustración: la pantalla real pide tu login</span>")
    return f"<div style='max-width:1180px;margin:0 auto 10px'><div class='paso'>{esc(paso)}</div>{tag}</div>"


def terminal(name: str, paso: str, titulo: str, lineas: list[str]) -> None:
    def color(linea: str) -> str:
        s = esc(linea)
        if linea.startswith("$ "):
            return f"<span class='p'>$</span> <span class='c'>{esc(linea[2:])}</span>"
        if linea.startswith("==>") or "Apply complete" in linea or "Creation complete" in linea:
            return f"<span class='ok'>{s}</span>"
        if linea.startswith("#"):
            return f"<span class='dim'>{s}</span>"
        return s
    body = (encabezado(paso, True) + "<div class='win'><div class='bar'><span class='dot r'></span><span class='dot y'>"
            f"</span><span class='dot g'></span><span class='title'>{esc(titulo)}</span></div><pre>"
            + "\n".join(color(x) for x in lineas) + "</pre></div>")
    save(name, body, TERM)


def mascara(v: str) -> str:
    """Muestra solo el principio de un identificador (no son secretos, pero no hace falta publicarlos enteros)."""
    return v[:8] + "-…" if len(v) > 12 else v


# ---------------------------------------------------------------- 1. Cloud Shell
def g01() -> None:
    ids = json.loads((DATA / "ids.json").read_text())
    terminal("g01-azure-cloudshell", "Paso 1 · Azure Cloud Shell: crear la identidad para GitHub (una sola vez)",
             "Azure Cloud Shell (Bash)", [
                 "$ cat > bootstrap.sh <<'EOF' … EOF   # pegar el script de infra/azure/bootstrap_github_oidc.sh",
                 "$ bash bootstrap.sh MauricioGarcia98/Andes-credito",
                 "==> Proveedores",
                 "==> App gh-andes-credito",
                 "==> Credencial federada",
                 "==> Roles",
                 "==> Permiso Graph (usuario temporal de capturas)",
                 "",
                 f"AZURE_CLIENT_ID={mascara(ids['client'])}",
                 f"AZURE_TENANT_ID={mascara(ids['tenant'])}",
                 f"AZURE_SUBSCRIPTION_ID={mascara(ids['subscription'])}",
                 f"AZURE_DOMAIN={ids['domain'].split('.')[0][:6]}….onmicrosoft.com",
                 "",
                 "# Estos 4 valores NO son secretos: sin el token que GitHub emite para este repo no sirven.",
             ])


# ---------------------------------------------------------------- 2. GitHub (ilustración)
def g02() -> None:
    css = """.gh{display:grid;grid-template-columns:240px 1fr;min-height:520px}.side{background:#f6f8fa;border-right:1px solid #d0d7de;padding:16px}
.side div{padding:6px 10px;border-radius:6px;font-size:14px;color:#24292f}.side .on{background:#ddf4ff;font-weight:600}
.main{padding:22px 28px}.main h2{margin:0 0 4px;font-size:20px}.muted{color:#57606a;font-size:13px}
.box{border:1px solid #d0d7de;border-radius:8px;margin-top:16px}.box h3{margin:0;padding:12px 16px;border-bottom:1px solid #d0d7de;font-size:15px;background:#f6f8fa}
.row{display:flex;justify-content:space-between;padding:12px 16px;border-bottom:1px solid #eaeef2;font:13px Menlo,monospace}
.btn{background:#1f883d;color:#fff;border-radius:6px;padding:6px 14px;font-size:13px;font-weight:600;display:inline-block}
.n{display:inline-grid;place-items:center;width:22px;height:22px;border-radius:50%;background:#cf222e;color:#fff;font-size:12px;font-weight:700;margin-right:6px}"""
    body = (encabezado("Paso 2 · GitHub: guardar la clave de Neon como secreto del environment 'azure'", False) +
            "<div class='win'><div class='gh'><div class='side'><div>General</div><div>Collaborators</div>"
            "<div><span class='n'>1</span>Environments</div><div>Secrets and variables</div><div>Actions</div></div>"
            "<div class='main'><div class='muted'>Settings › Environments › <b>azure</b></div><h2>Environment: azure</h2>"
            "<div class='muted'>Lo creó la primera corrida del workflow. Solo este environment puede pedir el token de Azure.</div>"
            "<div class='box'><h3><span class='n'>2</span>Environment secrets</h3>"
            "<div class='row'><span>NEON_API_KEY &nbsp;<span class='muted'>(o NEON)</span></span><span class='muted'>••••••••</span></div>"
            "<div class='row' style='border:0'><span class='muted'>La clave se pega acá y nunca en un chat.</span>"
            "<span class='btn'><span class='n' style='background:#fff;color:#1f883d'>3</span>Add environment secret</span></div></div>"
            "<div class='box'><h3>Environment variables (opcionales)</h3>"
            "<div class='row' style='border:0'><span>BUDGET_EMAIL</span><span class='muted'>tu mail para la alerta de costos</span></div>"
            "</div></div></div></div>")
    save("g02-github-secreto", body, css)


# ---------------------------------------------------------------- 3. Databricks (ilustración)
def g03() -> None:
    css = """.two{display:grid;grid-template-columns:1fr 1fr;gap:0}.pane{padding:22px 26px}.pane+.pane{border-left:1px solid #e3e7ec}
.az{background:#0f6cbd;color:#fff;padding:10px 16px;font-weight:600}.db{background:#1b3139;color:#fff;padding:10px 16px;font-weight:600}
.btn{display:inline-block;border-radius:4px;padding:8px 16px;font-weight:600;font-size:14px;margin-top:12px}
.blue{background:#0f6cbd;color:#fff}.red{background:#ff3621;color:#fff}
.n{display:inline-grid;place-items:center;width:22px;height:22px;border-radius:50%;background:#cf222e;color:#fff;font-size:12px;font-weight:700;margin-right:6px}
p{font-size:14px;color:#30363d;line-height:1.5}"""
    body = (encabezado("Paso 3 · Databricks: activar la cuenta una sola vez (Administrador Global)", False) +
            "<div class='win'><div class='two'><div><div class='az'>Microsoft Azure · dbw-andescredito</div><div class='pane'>"
            "<p><span class='n'>1</span>En portal.azure.com buscá <b>dbw-andescredito</b> (lo creó Terraform).</p>"
            "<p><span class='n'>2</span>Apretá el botón:</p><span class='btn blue'>Launch Workspace</span>"
            "<p>Iniciá sesión y cerrá la pestaña cuando veas Databricks.</p></div></div>"
            "<div><div class='db'>accounts.azuredatabricks.net</div><div class='pane'>"
            "<p><span class='n'>3</span>Entrá a la consola de la cuenta y apretá:</p><span class='btn red'>Sign in with Microsoft Entra ID</span>"
            "<p><span class='n'>4</span>Cuando veas la lista de workspaces, Databricks ya te hizo <b>account admin</b>. "
            "Sin esto la API responde <code>Did not find workspace with specified org ID</code>.</p></div></div></div></div>")
    save("g03-databricks-cuenta", body, css)


# ---------------------------------------------------------------- 4. Corrida de GitHub Actions (real)
def g04() -> None:
    run = json.loads((DATA / "run.json").read_text())
    css = """.top{background:#24292f;color:#fff;padding:12px 18px;font-weight:600}.st{padding:8px 18px}
.s{display:flex;align-items:center;gap:10px;padding:7px 4px;border-bottom:1px solid #eaeef2;font-size:14px}
.ic{width:18px;height:18px;border-radius:50%;display:grid;place-items:center;color:#fff;font-size:11px;font-weight:700}
.ok{background:#1f883d}.skip{background:#afb8c1}.fail{background:#cf222e}.t{margin-left:auto;color:#57606a;font:12px Menlo,monospace}"""
    filas = ""
    from datetime import datetime
    for st in run["steps"]:
        if st["name"].startswith(("Post ", "Set up", "Complete", "Run actions", "Run astral", "Run databricks",
                                  "Run hashicorp", "Down:")):
            continue
        c = st.get("conclusion") or ""
        cls, ch = {"success": ("ok", "✓"), "skipped": ("skip", "–"), "failure": ("fail", "✗")}.get(c, ("skip", "·"))
        try:
            a = datetime.fromisoformat(st["started_at"].replace("Z", "+00:00"))
            b = datetime.fromisoformat(st["completed_at"].replace("Z", "+00:00"))
            secs = int((b - a).total_seconds())
            dur = f"{secs // 60}m {secs % 60:02d}s"
        except (KeyError, TypeError, ValueError):
            dur = ""
        filas += f"<div class='s'><span class='ic {cls}'>{ch}</span>{esc(st['name'])}<span class='t'>{dur}</span></div>"
    body = (encabezado("Paso 4 · GitHub Actions: workflow 'plataforma' con accion: up (una corrida real)", True) +
            f"<div class='win'><div class='top'>plataforma · corrida #{esc(run.get('run_number', ''))} · up</div>"
            f"<div class='st'>{filas}</div></div>")
    save("g04-github-corrida", body, css)


# ---------------------------------------------------------------- 5. Terraform (real)
def g05() -> None:
    lineas = (DATA / "terraform.txt").read_text().splitlines()
    terminal("g05-terraform", "Paso 5 · Terraform crea Azure (extracto de los logs reales de las corridas; tiempos reales)",
             "bash infra/terraform/tf.sh apply", lineas)


if __name__ == "__main__":
    for fn in (g01, g02, g03, g04, g05):
        try:
            fn()
        except FileNotFoundError as exc:
            print("falta", exc.filename)
