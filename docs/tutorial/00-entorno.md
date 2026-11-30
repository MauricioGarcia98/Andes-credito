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

## Para entrevistas

> "El proyecto corre entero en local con Docker y Spark local; la CI corre exactamente los mismos comandos del
> Makefile. La nube se usa solo para lo que no se puede simular, y se levanta y borra con un botón."
