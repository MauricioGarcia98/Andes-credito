# 12 · CI/CD y GitOps

## Qué vas a construir

Tres workflows de GitHub Actions:

| Workflow | Cuándo | Qué hace |
|---|---|---|
| [`ci.yml`](../../.github/workflows/ci.yml) | cada PR y push a main | lint, tests (Spark local + Postgres), dashboard generado = commiteado, búsqueda de secretos, wheel, `terraform validate`, `bundle validate` |
| [`deploy.yml`](../../.github/workflows/deploy.yml) | merge a main (dev) / manual con aprobación (prod) | bundle deploy, vistas y permisos idempotentes, Genie como código + evaluación |
| [`plataforma.yml`](../../.github/workflows/plataforma.yml) | botón o cambio de `infra/estado.yml` | **up / capturas / diagnóstico / down** de toda la plataforma |

![CI/CD](../arquitectura/img/06-cicd-y-entornos.png)
![Up/down](../arquitectura/img/14-reproducible-up-down.png)

## Decisiones técnicas

| Decisión | Opciones | Elegido | Por qué |
|---|---|---|---|
| Tests de SQL | probar en Databricks | **Spark local en la CI** | segundos en vez de minutos y sin costo; atrapa errores de sintaxis y de lógica |
| Integración | mocks | **Postgres real como servicio de la CI** | los extractores se prueban contra la base de verdad |
| Prod | automático | **manual con aprobación** (environment con reviewers) | un error en dev es barato, en prod no |
| Disparar la plataforma | solo botón | **botón + GitOps** (`infra/estado.yml`) | el archivo dice cómo tiene que estar la plataforma; el historial de git es el historial de operaciones |
| Datos de cada `up` | aleatorios | **determinísticos** (semilla + `SIM_NOW` fijos) | mismas capturas, mismos números, comparables entre corridas |

## La plataforma con un botón

```yaml
on:
  workflow_dispatch:
    inputs:
      accion: { type: choice, options: [up, capturas, diagnostico, down], default: up }
  push:
    paths: [infra/estado.yml]          # GitOps: cambiar el archivo = cambiar la plataforma
permissions:
  id-token: write                      # token OIDC para Azure
  contents: write                      # commitear las capturas de vuelta al repo
concurrency: plataforma                # nunca dos corridas a la vez
```

Pasos de `up` (con tiempos reales):

| # | Paso | Tiempo |
|---|---|---|
| 1 | Neon: crear el proyecto por API | 2 s |
| 2 | Core: 16 meses de historia (determinística) | ~3 min |
| 3 | Terraform: toda Azure (dos pasadas + imagen Docker) | ~8 min |
| 4 | Esperar a que la API responda | <1 min |
| 5 | Databricks: warehouse, storage credential, catálogo, secretos, grupos, usuario de capturas | ~1 min |
| 6 | Bundle deploy | ~1 min |
| 7 | Carga completa (bootstrap) | ~10 min |
| 8 | Empresa en vivo (webhooks → API → Event Hubs) + corrida horaria | ~6 min |
| 9 | Genie: deploy + evaluación + preguntas ambiguas | ~7 min |
| 10 | Capturas (interfaz de Databricks, portal de Azure, API, Terraform) | ~10 min |

`down`: catálogo y credenciales de Unity Catalog + usuario de capturas → `terraform destroy` (≈27 min, el workspace
es lo más lento) → Neon. Si algo falla en `up`, un paso de **diagnóstico** imprime los errores reales de las tareas
y del pipeline en Databricks (no hay que entrar a la interfaz para saber qué pasó).

## Qué tenés que ver

![Corrida de GitHub Actions](../capturas/guia/g04-github-corrida.png)

## Construilo vos, paso a paso

1. **`ci.yml`**: en `pull_request` y `push` a main; servicio Postgres; pasos: checkout → Java 17 → uv → instalar → `ruff check` → dashboard generado = commiteado → `pytest` → búsqueda de secretos con `git grep` → `uv build`. Job aparte para `terraform validate` y otro para `bundle validate` (solo si hay credenciales de Databricks).
2. **`deploy.yml`**: en push a main → `bundle deploy -t dev`; con `workflow_dispatch` y environment `prod` con *required reviewers* → `bundle deploy -t prod`; después vistas/permisos idempotentes y Genie (deploy + evaluación).
3. **`plataforma.yml`**: `workflow_dispatch` con la acción + `push` con `paths: [infra/estado.yml]`; `permissions: id-token: write, contents: write`; `concurrency: plataforma`; paso "Qué hacer" que decide la acción; `azure/login@v2` con OIDC; los pasos de up/down con `if:` según la acción; paso de diagnóstico `if: failure()`; paso que commitea las capturas con `git pull --rebase` + reintentos.
4. **`infra/estado.yml`** con `accion: up|capturas|diagnostico|down`.
   ✅ Cambiá `accion: diagnostico`, hacé push y mirá que se dispare solo.

## Para entrevistas

> "La CI corre tests de SQL con Spark local y de integración con Postgres real, valida Terraform y el bundle.
> Dev se despliega al mergear; prod pide aprobación. Y toda la plataforma se levanta o se borra con un botón o
> cambiando un archivo de estado (GitOps), con datos determinísticos para que cada corrida sea comparable."
