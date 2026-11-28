"""Job: ejecuta archivos .sql versionados (con parámetros ${...}) en orden.

    run_sql.py --catalog andes_credito_dev --files sql/setup/00_ddl.sql sql/ops/functions.sql
"""

import argparse
import logging
from pathlib import Path

from andes_credito import sqlfile

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("run_sql")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", required=True)
    ap.add_argument("--base-dir", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--files", nargs="+", required=True)
    ap.add_argument("--param", action="append", default=[], help="clave=valor extra")
    a = ap.parse_args()

    from databricks.sdk.runtime import spark  # type: ignore

    params = {"catalog": a.catalog, **dict(p.split("=", 1) for p in a.param)}
    for f in a.files:
        stmts = sqlfile.load(Path(a.base_dir) / f, params)
        log.info("%s: %s sentencias", f, len(stmts))
        for i, stmt in enumerate(stmts, 1):
            first = " ".join(stmt.split())[:110]
            log.info("  [%s/%s] %s", i, len(stmts), first)
            spark.sql(stmt)
