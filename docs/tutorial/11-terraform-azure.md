# 11 · Azure con Terraform

## Qué vas a construir

Toda la infraestructura de Azure en [`infra/terraform/`](../../infra/terraform/), en **un solo resource group**
(`rg-andescredito`) para que `terraform destroy` borre todo:

| Recurso | Para qué | Decisión clave |
|---|---|---|
| Event Hubs namespace + hub `pagos` | recibir pagos en tiempo real | **Standard**: el plan más barato que habla Kafka |
| 2 reglas de acceso del hub | la API publica, Databricks lee | mínimo privilegio: `send` y `listen` separados |
| Container Registry + Container App | la API de la empresa | identidad administrada con `AcrPull`, sin usuario/clave del registro |
| Key Vault + 9 secretos | fuente de verdad de secretos | los genera Terraform (`random_password`), nadie los ve |
| Storage ADLS Gen2 + contenedor | los datos del lakehouse | storage **nuestro**, jerárquico (HNS) |
| Access Connector + rol `Storage Blob Data Contributor` | cómo entra Databricks al storage | identidad administrada, sin claves |
| Databricks workspace | el lakehouse | SKU premium/trial (Unity Catalog, Genie) |
| Presupuesto del resource group | aviso de costo | mail al 50/80/100 % |

![Plataforma Azure](../arquitectura/img/12-plataforma-azure.png)

## Decisiones técnicas

| Decisión | Opciones | Elegido | Por qué |
|---|---|---|---|
| IaC | portal, scripts `az`, Bicep, Terraform | **Terraform** | estándar de la industria, estado explícito (sabe qué creó y qué borrar), `plan` antes de cambiar, sirve en cualquier nube |
| Estado | local, remoto | **remoto en un storage aparte** | cualquier corrida de CI sabe qué existe; `down` puede borrarlo aunque la corrida que lo creó ya no esté |
| Login de CI | service principal con secreto | **OIDC (federated credential)** | GitHub pide un token de corta vida por corrida; no hay secreto que se filtre ni que rotar |
| Nombres globales | fijos | **sufijo `md5(prefijo+suscripción)`** | Key Vault, storage y ACR tienen nombre global: dos personas pueden desplegar sin chocar |
| Imagen de la API | otro pipeline | **dos pasadas** (ACR → `docker build/push` → resto) | la Container App necesita una imagen que exista al crearse |

## Extractos

[`infra/terraform/main.tf`](../../infra/terraform/main.tf):

```hcl
locals {
  # Sufijo estable por suscripción: los nombres de Key Vault, storage y ACR son globales en Azure.
  suffix = substr(md5("${var.prefix}${data.azurerm_client_config.current.subscription_id}"), 0, 5)
  tags   = { proyecto = "andes-credito", gestionado_por = "terraform" }
}

resource "azurerm_eventhub_namespace" "main" {
  name = "ehns-${var.prefix}-${local.suffix}"
  # Standard: es el plan más barato que habla el protocolo Kafka (Basic no lo soporta).
  sku      = "Standard"
  capacity = 1
}

# Dos permisos separados (mínimo privilegio): la API solo publica, Databricks solo lee.
resource "azurerm_eventhub_authorization_rule" "api_send"          { send = true ... }
resource "azurerm_eventhub_authorization_rule" "databricks_listen" { listen = true ... }

resource "azurerm_container_app" "api" {
  count = var.api_image == "" ? 0 : 1      # se crea en la 2.ª pasada, cuando la imagen existe
  registry {
    server   = azurerm_container_registry.main.login_server
    identity = azurerm_user_assigned_identity.api.id   # AcrPull por identidad, sin clave
  }
  template { min_replicas = 1 }            # siempre prendida: los webhooks no esperan un arranque en frío
}

resource "azurerm_role_assignment" "connector_storage" {
  scope                = azurerm_storage_account.lake.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_databricks_access_connector.main.identity[0].principal_id
}
```

[`infra/terraform/tf.sh`](../../infra/terraform/tf.sh) envuelve Terraform: registra los *resource providers*
(una suscripción nueva los trae sin registrar), crea el storage del estado si falta, hace las dos pasadas
(construye y sube la imagen Docker de `source_apis/`) y exporta las salidas (nombres, URLs; ningún secreto) a
`$GITHUB_ENV` para los pasos siguientes. `destroy` borra todo y después el storage del estado.

## La identidad de GitHub (una sola vez)

[`infra/azure/bootstrap_github_oidc.sh`](../../infra/azure/bootstrap_github_oidc.sh), en Cloud Shell:

```bash
bash bootstrap_github_oidc.sh <OWNER>/<REPO>
```

Crea la app `gh-andes-credito` con una **credencial federada** que solo acepta tokens de GitHub para **ese repo y
su environment `azure`**, le da `Contributor` + `Role Based Access Control Administrator` en la suscripción y el
permiso de Graph para crear el usuario temporal de capturas. GitHub cambió el *subject* del token a un formato con
IDs (`repo:Owner@id/Repo@id:environment:azure`): el script registra los dos formatos.

## Qué tenés que ver

La salida real de `terraform apply` de la corrida y los recursos que maneja Terraform:

![terraform apply](../capturas/azure/37-terraform-apply.png)
![terraform state list](../capturas/azure/38-terraform-state.png)

Y en el portal de Azure (capturas reales con un usuario de solo lectura):

![Resource group](../capturas/azure/50-portal-resource-group.png)
![Databricks](../capturas/azure/51-portal-databricks.png)
![Event Hubs](../capturas/azure/52-portal-eventhubs.png)
![Key Vault](../capturas/azure/55-portal-key-vault.png)

## Errores típicos (reales)

| Error | Causa | Solución |
|---|---|---|
| `AADSTS700213` en el login de GitHub | formato nuevo del subject OIDC | registrar ambos formatos en la credencial federada |
| App Service: cuota 0 | suscripción nueva | Container Apps |
| `MissingSubscriptionRegistration` | providers sin registrar | `az provider register` en `tf.sh` |
| `Did not find workspace with specified org ID` | cuenta de Databricks sin dueño | un Administrador Global entra una vez a la consola de cuenta |
| Key Vault "ya existe" al recrear | *soft delete* de Key Vault | nombre con sufijo / purga al destruir |

## Construilo vos, paso a paso

1. **`versions.tf`**: `required_providers` (azurerm ~> 4.x, random) y `provider "azurerm" { features {} }`.
2. **`backend.tf`**: `backend "azurerm" {}` vacío (los datos los pasa `tf.sh` con `-backend-config`).
3. **`variables.tf`**: `prefix`, `location`, `pg_dsn` (sensible), `api_image`, `budget_email`.
4. **`main.tf`** en este orden (cada bloque, `terraform plan` para ver que suma): resource group → `random_password` → Event Hubs (namespace Standard, hub `pagos`, reglas send/listen) → ACR + identidad + `AcrPull` → entorno y Container App (con `count` según `api_image`) → Key Vault + secretos → storage ADLS Gen2 (`is_hns_enabled = true`) + contenedor → Access Connector + rol sobre el storage → workspace de Databricks → presupuesto.
5. **`outputs.tf`**: nombres y URLs (ningún secreto).
6. **`tf.sh`**: registrar providers, crear el storage del estado si falta, `init` con backend, primera pasada (`-target` del ACR), `docker build/push` de la API, segunda pasada con `TF_VAR_api_image`, exportar salidas a `$GITHUB_ENV`.
   ✅ En local: `az login && export PG_DSN=... && bash infra/terraform/tf.sh plan` muestra `Plan: 25 to add` sin crear nada.
7. **CI**: `terraform fmt -check && terraform init -backend=false && terraform validate` en `ci.yml` (sin conectarse a Azure).

## Para entrevistas

> "Toda Azure es Terraform en un solo resource group, con estado remoto y login de CI por OIDC sin secretos.
> Cada recurso tiene una decisión de costo o seguridad: Event Hubs Standard porque es el más barato con Kafka,
> permisos send/listen separados, Databricks entra al storage con identidad administrada, la API saca su imagen
> del registro por identidad. `destroy` deja la suscripción en cero."
