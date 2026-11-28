"""Borra lo que AndesCrédito creó en un workspace de Databricks Free Edition (no toca otros catálogos ni espacios).

    DATABRICKS_HOST=... DATABRICKS_TOKEN=... python scripts/plataforma/free_edition_down.py --warehouse-id <id>

Orden: bundle destroy (jobs, pipeline, dashboard, alertas) → espacios de Genie de AndesCrédito → catálogo
andes_credito_dev (CASCADE: tablas, vistas, volume) → secret scope andes-credito.
"""

import argparse
import subprocess

from databricks.sdk import WorkspaceClient

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--warehouse-id", required=True)
    ap.add_argument("--catalog", default="andes_credito_dev")
    a = ap.parse_args()
    subprocess.run(["databricks", "bundle", "destroy", "-t", "dev", "--auto-approve",
                    "--var", f"warehouse_id={a.warehouse_id}"], check=False)
    w = WorkspaceClient()
    for s in w.api_client.do("GET", "/api/2.0/genie/spaces").get("spaces", []):
        if (s.get("title") or "").startswith("AndesCrédito"):
            w.api_client.do("DELETE", f"/api/2.0/genie/spaces/{s['space_id']}")
            print("Genie borrado:", s["title"])
    r = w.statement_execution.execute_statement(warehouse_id=a.warehouse_id, wait_timeout="50s",
                                                statement=f"DROP CATALOG IF EXISTS {a.catalog} CASCADE")
    print("catálogo:", r.status.state, r.status.error.message if r.status.error else "")
    try:
        w.secrets.delete_scope("andes-credito")
        print("secret scope andes-credito borrado")
    except Exception as exc:  # noqa: BLE001
        print("secret scope:", str(exc)[:120])
