"""Job: ejecuta archivos .sql versionados (con parámetros ${...}) en orden.

    run_sql.py --catalog andes_credito_dev --files sql/setup/00_ddl.sql sql/ops/functions.sql
"""

import argparse
import logging
import sys
from pathlib import Path

from andes_credito import sqlfile

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("run_sql")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", required=True)
    ap.add_argument("--base-dir", default=str(Path(globals().get("__file__", sys.argv[0])).resolve().parents[1]))
    ap.add_argument("--files", nargs="+", required=True)
    ap.add_argument("--param", action="append", default=[], help="clave=valor extra")
    ap.add_argument("--best-effort", nargs="*", default=[],
                    help="archivos cuyos errores se registran pero no frenan (ej. permisos a grupos que no existen)")
    a = ap.parse_args()

    from databricks.sdk.runtime import spark  # type: ignore

    params = {"catalog": a.catalog, **dict(p.split("=", 1) for p in a.param)}
    for f in a.files:
        stmts = sqlfile.load(Path(a.base_dir) / f, params)
        log.info("%s: %s sentencias", f, len(stmts))
        fallas = 0
        for i, stmt in enumerate(stmts, 1):
            first = " ".join(stmt.split())[:110]
            log.info("  [%s/%s] %s", i, len(stmts), first)
            try:
                spark.sql(stmt)
            except Exception as exc:
                if f not in a.best_effort:
                    raise
                fallas += 1
                log.warning("    no se aplicó (best effort): %s", str(exc).splitlines()[0][:200])
        if fallas:
            log.warning("%s: %s de %s sentencias no se aplicaron. En Databricks Free Edition los grupos del workspace "
                        "no son principales de Unity Catalog (hacen falta grupos de cuenta).", f, fallas, len(stmts))
