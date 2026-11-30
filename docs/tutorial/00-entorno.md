# 00 · Preparar el entorno

## Qué vas a construir

Un entorno de trabajo reproducible donde corre **todo el proyecto en local** (sin pagar nube): Postgres, la API,
el generador de datos, los tests y una versión local del lakehouse con Spark. La nube (Azure + Databricks) se
usa recién al final, y se levanta y se borra con un botón.

## Decisiones técnicas

| Decisión | Opciones | Elegido | Por qué |
|---|---|---|---|
| Entorno | máquina propia, Docker, Codespaces | **Codespaces + devcontainer** | cualquiera abre el repo y tiene lo mismo (Python 3.12, Java 17 para Spark, Node, Terraform, Databricks CLI); no "en mi máquina anda" |
| Gestor de Python | pip, poetry, uv | **uv** | 10-100x más rápido que pip, un solo binario, lockfile, crea el venv y construye el wheel del bundle |
| Comandos | README con comandos sueltos | **Makefile** | `make test`, `make seed`, `make api`: los mismos comandos que corre la CI |
| Base local | SQLite, Postgres en Docker | **Postgres 16 en docker-compose** | el core real es Postgres (Neon); probar contra SQLite escondería diferencias (tipos NUMERIC, `ON CONFLICT`, triggers) |
| Configuración | archivos de config, variables | **variables de entorno (`.env`)** | 12-factor: el mismo código corre en local, en CI y en Databricks cambiando solo el entorno; `.env` nunca se commitea |

## Paso a paso

```bash
# 1. Abrir el repo en Codespaces (Code → Codespaces → Create codespace). El devcontainer instala todo.
#    En tu máquina: instalá uv, Docker, Java 17 y Node 20.

# 2. Dependencias de Python (crea .venv con las extras de desarrollo, generadores y API)
uv venv -p 3.12 && uv pip install -e '.[dev,generators,api]'

# 3. Navegador para capturas y Spark local
npm install && npx playwright install chromium

# 4. Configuración local
cp .env.example .env
set -a && . ./.env && set +a       # cargar variables en la terminal (repetir en cada terminal nueva)

# 5. Postgres local
docker compose up -d postgres

# 6. Verificar que todo anda
make test                          # unitarios + SQL con Spark local + integración con Postgres
```

## Qué tenés que ver

![Tests](../capturas/10-tests.png)

Todos los tests en verde. Los tests de SQL levantan **Spark en local** y ejecutan el mismo SQL del pipeline sobre
datos chicos: así un error de SQL se detecta en segundos y no después de 10 minutos de deploy en Databricks.

## Archivos clave

- [`pyproject.toml`](../../pyproject.toml): dependencias por "extra" (`dev`, `generators`, `api`). El wheel de
  `src/andes_credito` es lo que se sube a Databricks.
- [`Makefile`](../../Makefile): atajos (`make seed`, `make live`, `make api`, `make test`).
- [`.devcontainer/devcontainer.json`](../../.devcontainer/devcontainer.json): la imagen del entorno.
- [`docker-compose.yml`](../../docker-compose.yml): Postgres local.
- [`.env.example`](../../.env.example): todas las variables, documentadas, sin valores secretos.

## Errores típicos

| Error | Causa | Solución |
|---|---|---|
| `JAVA_HOME is not set` en los tests de SQL | Spark necesita Java | instalar Java 17 (el devcontainer ya lo trae) |
| `connection refused :5432` | Postgres no levantó | `docker compose up -d postgres` y esperar el healthcheck |
| Variables vacías | `.env` no cargado en esa terminal | `set -a && . ./.env && set +a` |

## Construilo vos, paso a paso

1. **Creá el repo vacío** en GitHub (`andes-credito`, privado) y clonalo: `git clone https://github.com/<vos>/andes-credito && cd andes-credito`.
2. **Estructura de carpetas** (vacía por ahora): `mkdir -p generators source_apis/app infra/postgres infra/terraform src/andes_credito src/jobs src/pipelines/transformations/{bronze,silver,gold} src/sql resources tests docs scripts`.
3. **`pyproject.toml`**: nombre del paquete `andes-credito`, `requires-python = ">=3.12"`, el código en `src/andes_credito`, y *extras*:
   `dev` (pytest, ruff, pyspark, delta-spark), `generators` (faker, psycopg[binary], httpx, azure-eventhub), `api` (fastapi, uvicorn, psycopg_pool).
   ✅ Checkpoint: `uv venv -p 3.12 && uv pip install -e '.[dev,generators,api]'` termina sin errores.
4. **`docker-compose.yml`** con un servicio `postgres:16` (usuario/clave/base `andes`, puerto 5432, *healthcheck* con `pg_isready`).
   ✅ `docker compose up -d postgres && docker compose ps` → `healthy`.
5. **`.env.example`** con todas las variables y sin valores secretos (`PG_DSN=postgresql://andes:andes@localhost:5432/andes`, `API_URL=http://localhost:8000`, etc.). Copiala a `.env` y agregá `.env` al `.gitignore` **antes** del primer commit.
6. **`Makefile`** con los objetivos que vas a usar siempre: `install`, `test`, `seed`, `live`, `api`, `extract`. Que cada objetivo sea el mismo comando que va a correr la CI.
7. **`tests/test_smoke.py`** con un test trivial y `make test`. ✅ 1 test en verde.
8. **`.devcontainer/devcontainer.json`** (imagen de Python 3.12 + *features* de Java 17, Node 20, Terraform, Docker-in-Docker; `postCreateCommand: make install`). Abrí el repo en Codespaces y verificá que `make test` anda sin instalar nada a mano.
9. Primer commit: `git add -A && git commit -m "Entorno" && git push`.

## Para entrevistas

> "El proyecto corre entero en local con Docker y Spark local; la CI corre exactamente los mismos comandos del
> Makefile. La nube se usa solo para lo que no se puede simular, y se levanta y borra con un botón."
