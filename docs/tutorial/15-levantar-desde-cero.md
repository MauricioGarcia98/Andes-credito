# 15 · Levantar todo desde cero, paso a paso (detallado)

Esta es la guía para **reproducir el proyecto completo en tu propia cuenta**, empezando sin nada: sin cuenta de
Azure, sin repo, sin Databricks. Cada paso dice **dónde hacer clic**, **qué escribir**, **qué tenés que ver** si
salió bien y **qué hacer si sale mal** (con los errores reales que aparecieron construyendo el proyecto).

| Parte | Qué hacés | Tiempo |
|---|---|---|
| A | Crear las cuentas (GitHub, Azure, Neon) | 20 min |
| B | Copiar el repo a tu cuenta | 3 min |
| C | Crear la identidad de GitHub en Azure (sin contraseñas) | 10 min |
| D | Configurar GitHub (environment, variables, secreto, permisos) | 10 min |
| E | Primer `up` y activación de la cuenta de Databricks | 15 min tuyos + ~60 min solos |
| F | Recorrer lo que se creó (qué mirar y dónde) | 20 min |
| G | Borrar todo (`down`) y verificar que no quede nada cobrando | 5 min tuyos + ~30 min solos |

> Si solo querés verlo funcionar **sin nube**, saltá a la [Parte H: todo en local](#parte-h--todo-en-local-sin-nube).

---

## Parte A · Cuentas

### A1. GitHub

1. Entrá a [github.com/signup](https://github.com/signup) y creá una cuenta (gratis).
2. Activá la verificación en dos pasos (Settings → Password and authentication): GitHub la exige para usar Actions
   con environments.

### A2. Azure (suscripción)

1. Entrá a [azure.microsoft.com/free](https://azure.microsoft.com/free) → **Empezar gratis**. Necesitás una
   tarjeta (no cobra si no pasás el crédito gratis; después es *pay-as-you-go*).
2. Al terminar, entrá a [portal.azure.com](https://portal.azure.com). Arriba, buscá **Suscripciones** y
   verificá que aparezca una con estado **Activo**. Anotá su nombre.
3. **Tenés que ser Administrador Global** del directorio (Entra ID). Si creaste la cuenta vos, ya lo sos. Para
   verificarlo: buscá **Microsoft Entra ID** → **Roles y administradores** → **Administrador global** → tu
   usuario tiene que estar en la lista. (Hace falta para dar un permiso a la identidad de GitHub y para activar la
   cuenta de Databricks.)
4. Recomendado: **Cost Management → Presupuestos → Agregar** con USD 30/mes y alerta al 50 % por mail.

### A3. Neon (Postgres del core)

1. Entrá a [console.neon.tech](https://console.neon.tech) → registrate con GitHub (gratis).
2. **No** crees un proyecto: lo crea la plataforma por API.
3. Clic en tu avatar (arriba a la derecha) → **Account settings** → **API keys** → **Create new API key** →
   nombre `andes-credito` → **Create**. **Copiá la clave ahora** (no se vuelve a mostrar) y guardala en un lugar
   seguro. **Nunca la pegues en un chat, un issue ni en el código.**

---

## Parte B · Copiar el repo a tu cuenta

1. En el repo original → botón **Use this template** o **Fork** (o *Import repository* en
   [github.com/new/import](https://github.com/new/import) si querés uno independiente).
2. Elegí **Private** (recomendado mientras experimentás).
3. Anotá `TU_USUARIO/TU_REPO`: lo vas a usar en la Parte C.

> El workflow tiene como valores por defecto los IDs de Azure del autor original. **No te preocupes**: en la Parte D
> creás variables con tus IDs y esas tienen prioridad.

---

## Parte C · Identidad de GitHub en Azure (OIDC, sin contraseñas)

**Qué vas a crear:** una "app" en Entra ID (`gh-andes-credito`) que representa a GitHub Actions, con una
**credencial federada**: Azure va a aceptar tokens de GitHub **solo** si vienen de tu repo y de su environment
`azure`. No hay ninguna contraseña que guardar ni rotar.

### C1. Abrir Cloud Shell

1. En [portal.azure.com](https://portal.azure.com), clic en el ícono **`>_`** de la barra de arriba.
2. La primera vez pregunta **Bash o PowerShell** → **Bash**.
3. Si pregunta por almacenamiento → **No se requiere una cuenta de almacenamiento** (o creá una; da igual) →
   elegí tu suscripción → **Aplicar**.
4. Tenés que ver un prompt tipo `tu_nombre [ ~ ]$`.

### C2. Correr el script

Si tu repo es **público**:

```bash
curl -sL https://raw.githubusercontent.com/TU_USUARIO/TU_REPO/main/infra/azure/bootstrap_github_oidc.sh \
  | bash -s -- TU_USUARIO/TU_REPO
```

Si tu repo es **privado**, el `curl` da 404 (GitHub no deja leer archivos de un repo privado sin login). Hacelo así:

1. Abrí [`infra/azure/bootstrap_github_oidc.sh`](../../infra/azure/bootstrap_github_oidc.sh) en GitHub → botón
   **Raw** → copiá todo.
2. En Cloud Shell: `cat > bootstrap.sh` + Enter, pegá (clic derecho → pegar), Enter, y `Ctrl+D`.
3. `bash bootstrap.sh TU_USUARIO/TU_REPO`

### C3. Qué tenés que ver

```
==> Resource providers
==> App registration gh-andes-credito
==> Credenciales federadas (formato clásico y formato nuevo con IDs de GitHub)
   repo:TU_USUARIO/TU_REPO:environment:azure
==> Roles en la suscripción
==> Microsoft Graph: User.ReadWrite.All (usuario temporal para las capturas)

Listo. En GitHub → ... creá:
  AZURE_CLIENT_ID       = 6c7b....
  AZURE_TENANT_ID       = c651....
  AZURE_SUBSCRIPTION_ID = a81d....
  AZURE_DOMAIN          = tuusuario.onmicrosoft.com
```

![Cloud Shell](../capturas/guia/g01-azure-cloudshell.png)

**Copiá los 4 valores.** No son secretos (sin el token que GitHub firma solo para tu repo no sirven).

### C4. Verificar el consentimiento de Graph

Si el script dijo `no se pudo dar el consentimiento`:

1. Portal → **Microsoft Entra ID** → **Registros de aplicaciones** → pestaña **Todas las aplicaciones** →
   `gh-andes-credito`.
2. **Permisos de API** → tiene que figurar `User.ReadWrite.All` (Microsoft Graph, Aplicación).
3. Clic en **Conceder consentimiento de administrador para <tu directorio>** → **Sí**. El estado pasa a ✅.

(Sin esto, todo funciona salvo las capturas de la interfaz web.)

### C5. Qué hizo el script (para entenderlo)

| Qué | Para qué |
|---|---|
| Registró *resource providers* (Databricks, EventHub, KeyVault, Storage…) | una suscripción nueva los trae apagados y Terraform falla con `MissingSubscriptionRegistration` |
| App `gh-andes-credito` + service principal | la identidad de GitHub en Azure |
| 2 credenciales federadas (formato clásico y nuevo con IDs) | GitHub migró el formato del token; sin el nuevo el login falla con `AADSTS700213` |
| Rol **Contributor** en la suscripción | crear recursos |
| Rol **Role Based Access Control Administrator** | dar permisos (Databricks → storage, API → registro de imágenes, lector para el usuario de capturas) |
| Permiso Graph `User.ReadWrite.All` | crear y borrar el usuario temporal que saca las capturas |

---

## Parte D · Configurar GitHub

### D1. Permitir que el workflow escriba en el repo (para commitear las capturas)

Tu repo → **Settings** → **Actions** → **General** → al final, **Workflow permissions** → **Read and write
permissions** → **Save**.

### D2. Crear el environment `azure`

**Settings** → **Environments** → **New environment** → nombre exacto `azure` → **Configure environment**.
(El nombre importa: la credencial federada solo acepta tokens de este environment.)

### D3. Variables y secreto

Dentro del environment `azure`:

1. **Environment variables** → **Add variable**, una por una:

| Nombre | Valor |
|---|---|
| `AZURE_CLIENT_ID` | el de C3 |
| `AZURE_TENANT_ID` | el de C3 |
| `AZURE_SUBSCRIPTION_ID` | el de C3 |
| `AZURE_DOMAIN` | el de C3 (ej. `tuusuario.onmicrosoft.com`) |
| `BUDGET_EMAIL` (opcional) | tu mail: alerta de presupuesto y fallas de jobs |

2. **Environment secrets** → **Add secret** → nombre `NEON_API_KEY` → valor: la clave de Neon (A3).

![Secreto en GitHub](../capturas/guia/g02-github-secreto.png)

### D4. Habilitar Actions

Pestaña **Actions** del repo → si aparece "Workflows aren't being run on this forked repository" → **I understand
my workflows, go ahead and enable them**.

---

## Parte E · Primer `up`

### E1. Lanzarlo

**Actions** → en la izquierda **plataforma** → **Run workflow** → rama `main` → acción `up` → **Run workflow**.
(Alternativa GitOps: editar [`infra/estado.yml`](../../infra/estado.yml), poner `accion: up` y commitear.)

Hacé clic en la corrida → en el job **plataforma**: cada paso se ve en vivo.

![Corrida](../capturas/guia/g04-github-corrida.png)

### E2. Qué hace cada paso y qué tenés que ver

| Paso | Tiempo | Qué tenés que ver en el log si salió bien |
|---|---|---|
| Login a Azure | 5 s | `Login successful.` |
| 1. Neon | 2 s | `PG_DSN=***` (el DSN enmascarado) |
| 2. Core | ~3 min | conteos: ~47.000 clientes, ~45.000 préstamos, ~500.000 cuotas; `sello verificado` |
| 3. Terraform | ~8 min | `Plan: 25 to add` … `Apply complete! Resources: 25 added` |
| 4. API | <1 min | `{"status":"ok"}` del `/health` |
| 5. Databricks | ~1 min | `warehouse …`, `catálogo andes_credito_dev`, `secret scope …`, `grupos …` |
| 6. Bundle | ~1 min | `Deployment complete!` |
| 7. Carga completa | ~10 min | `andes_credito_bootstrap` con las 7 tareas `SUCCESS` |
| 8. Empresa en vivo | ~6 min | 3 ticks de webhooks y la corrida horaria `SUCCESS` |
| 9. Genie | ~7 min | `deploy: AndesCrédito · Riesgo / Cobranzas / DataOps`, resultados de la evaluación y las respuestas |
| 10. Capturas | ~15 min | `login ok` y una línea `ok …png` por captura |
| Guardar capturas | 5 s | un commit nuevo en tu repo con `docs/capturas/azure/*` |

### E3. La primera vez, el paso 5 falla (y es normal)

Error esperado: **`Did not find workspace with specified org ID`**.

**Por qué:** el primer workspace de Azure Databricks de tu organización crea una **cuenta de Databricks** que
queda sin dueño hasta que un Administrador Global entra una vez. Es una regla de seguridad de Databricks y **no se
puede hacer por código**.

**Qué hacer (una sola vez en la vida de tu directorio):**

1. Portal → buscá **dbw-andescredito** (Azure Databricks) → **Iniciar área de trabajo** (*Launch Workspace*).
   Esperá a que cargue Databricks y cerrá la pestaña.
2. Entrá a [accounts.azuredatabricks.net](https://accounts.azuredatabricks.net) → **Sign in with Microsoft
   Entra ID** con tu usuario administrador. Tenés que ver la consola de la cuenta (Workspaces, User management…).
   Con eso quedás como *account admin*.
3. Volvé a GitHub → **Re-run all jobs** (o lanzá `up` de nuevo). El workflow es **idempotente**: reusa lo que
   ya existe (Neon, Azure, secretos) y sigue.

![Cuenta de Databricks](../capturas/guia/g03-databricks-cuenta.png)

### E4. Si falla otro paso

| Síntoma (en el log) | Causa | Qué hacer |
|---|---|---|
| `AADSTS700213` en el login | formato nuevo del token de GitHub | el error muestra el *subject* exacto: corré el script de la Parte C con ese valor como 2.º argumento |
| `AADSTS70021` / `No matching federated identity` | el environment no se llama `azure` o el repo no coincide | revisá D2 y que corriste el script con tu `USUARIO/REPO` |
| Falta `NEON_API_KEY` (el workflow termina sin hacer nada) | secreto no cargado o en otro lugar | D3: tiene que estar en el environment `azure` |
| Neon: región inválida | Neon dejó de ofrecer regiones de Azure | ya está resuelto (`aws-us-east-1`); si cambia otra vez, `NEON_REGION` |
| `MissingSubscriptionRegistration` | providers sin registrar | correr de nuevo el script de la Parte C |
| Cuota 0 para Container Apps o Databricks | suscripción nueva o región sin cuota | portal → **Cuotas** → pedir aumento, o cambiar `LOCATION` (por defecto `eastus2`) |
| `Kafka protocol is supported for Standard...` | Event Hubs en Basic | ya está en Standard; no lo cambies |
| Paso 10 sin capturas de la interfaz | sin consentimiento de Graph (C4) | hacer C4 y lanzar `capturas` |
| Algo falló en Databricks (paso 7/8) | ver el error real | lanzá la acción `diagnostico`: imprime el error y la traza de cada tarea fallida |

---

## Parte F · Recorrer lo que se creó

### F1. En Azure

Portal → **Grupos de recursos** → `rg-andescredito`: Event Hubs, Container Apps, registro de imágenes, Key Vault,
storage, Access Connector y el workspace de Databricks (y un `rg-andescredito-tfstate` con el estado de Terraform).

![Resource group](../capturas/azure/50-portal-resource-group.png)

### F2. En Databricks

Portal → `dbw-andescredito` → **Iniciar área de trabajo**. Recorré en este orden:

1. **Jobs & Pipelines**: `andes_credito_bootstrap`, `andes_credito_hourly`, el pipeline y el reproceso.
   ![Jobs](../capturas/azure/30-ui-jobs.png)
2. Clic en **andes_credito_pipeline**: el grafo bronze → silver → gold y las expectations.
3. **Catalog** → `andes_credito_dev` → `gold` → `portfolio_snapshot` → pestaña **Lineage**.
4. **Dashboards** → *AndesCrédito · Cartera y mora*: mora 9,2 %.
5. **Genie Agents** → *AndesCrédito · Riesgo* → preguntá "¿Cuál es la mora?" → tiene que decir **9,2 %**.
6. **SQL Editor**: `SELECT * FROM andes_credito_dev.ops.data_quality_results ORDER BY run_ts DESC` (controles).
7. `SELECT * FROM andes_credito_dev.silver.macro_mensual ORDER BY mes DESC` (datos reales de INDEC/BCRA).

### F3. En el repo

El workflow commiteó `docs/capturas/azure/*.png` y `docs/casos/genie_respuestas/azure/*.json` con lo que
contestó Genie.

---

## Parte G · Borrar todo

1. **Actions** → **plataforma** → **Run workflow** → `down` (o `accion: down` en `infra/estado.yml`).
2. Tarda ~30 min (el workspace de Databricks es lo lento). Pasos: catálogo y credenciales de Unity Catalog +
   usuario de capturas → `terraform destroy` → Neon.
3. **Verificá** que no quede nada:
   - Portal → **Grupos de recursos**: no tiene que estar `rg-andescredito` ni `rg-andescredito-tfstate`.
     (Puede quedar un `databricks-rg-…` unos minutos: lo borra Azure solo.)
   - Neon → la lista de proyectos vacía.
4. **Cuánto gastaste:** portal → **Cost Management** → **Análisis de costos** → tu suscripción → el rango de días
   del `up`. Azure tarda hasta 24 h en mostrar lo último.

Para volver a levantarlo: `up` de nuevo. Las partes A-D y la activación de Databricks **no se repiten**.

Si querés borrar también la identidad de GitHub: en Cloud Shell, `bash bootstrap.sh TU_USUARIO/TU_REPO --remove`.

---

## Parte H · Todo en local (sin nube)

```bash
git clone https://github.com/TU_USUARIO/TU_REPO && cd TU_REPO
uv venv -p 3.12 && uv pip install -e '.[dev,generators,api]'      # o: make install
docker compose up -d postgres                                       # Postgres 16 local
cp .env.example .env && set -a && . ./.env && set +a
make seed                       # 16 meses de historia (≈3 min)
make api &                      # API en http://localhost:8000/docs
make live                       # la empresa viva (Ctrl+C para cortar)
make extract                    # extractores → ./data/landing
make test                       # tests (Spark local + Postgres)
make analysis                   # el SQL del pipeline con Spark local → gráfico de hallazgos
```

Qué tenés que ver: las capturas [`01-seed`](../capturas/01-seed.png), [`02-live`](../capturas/02-live.png),
[`05-api`](../capturas/05-api.png), [`10-tests`](../capturas/10-tests.png) y
[`11-analisis-local`](../capturas/11-analisis-local.png).
