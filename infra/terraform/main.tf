# =====================================================================
# Recursos de Azure. Todo vive en UN resource group: `terraform destroy` lo borra entero.
# El diagrama docs/arquitectura/img/12-plataforma-azure.png muestra cómo se conectan.
# =====================================================================

data "azurerm_client_config" "current" {}

locals {
  # Sufijo estable por suscripción: los nombres de Key Vault, storage y App Service son globales en Azure,
  # así que dos personas que despliegan el proyecto no chocan.
  suffix = substr(md5("${var.prefix}${data.azurerm_client_config.current.subscription_id}"), 0, 5)
  tags   = { proyecto = "andes-credito", gestionado_por = "terraform" }
}

resource "azurerm_resource_group" "main" {
  name     = "rg-${var.prefix}"
  location = var.location
  tags     = local.tags
}

# ---------------------------------------------------------------- secretos generados
# Claves internas de la API (firma de webhooks, tokens, OAuth de cobranzas, API key del buró).
# Se generan una vez y quedan en el estado y en Key Vault: un nuevo `apply` no las cambia.
resource "random_password" "api" {
  for_each = toset(["jwt-secret", "webhook-secret", "admin-token", "cobranzas-client-secret", "bureau-api-key"])
  length   = 32
  special  = false
}

# ---------------------------------------------------------------- Event Hubs (pagos en tiempo real)
resource "azurerm_eventhub_namespace" "main" {
  name                = "ehns-${var.prefix}-${local.suffix}"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  sku                 = "Basic" # alcanza para 1 hub; habla protocolo Kafka, que Databricks lee nativo
  tags                = local.tags
}

resource "azurerm_eventhub" "pagos" {
  name              = "pagos"
  namespace_id      = azurerm_eventhub_namespace.main.id
  partition_count   = 2
  message_retention = 1
}

# Dos permisos separados (mínimo privilegio): la API solo publica, Databricks solo lee.
resource "azurerm_eventhub_authorization_rule" "api_send" {
  name                = "api-send"
  namespace_name      = azurerm_eventhub_namespace.main.name
  eventhub_name       = azurerm_eventhub.pagos.name
  resource_group_name = azurerm_resource_group.main.name
  send                = true
}

resource "azurerm_eventhub_authorization_rule" "databricks_listen" {
  name                = "databricks-listen"
  namespace_name      = azurerm_eventhub_namespace.main.name
  eventhub_name       = azurerm_eventhub.pagos.name
  resource_group_name = azurerm_resource_group.main.name
  listen              = true
}

# ---------------------------------------------------------------- App Service (API de la empresa)
resource "azurerm_service_plan" "main" {
  name                = "asp-${var.prefix}"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  os_type             = "Linux"
  sku_name            = var.app_service_sku # F1 gratis por defecto; B1 si la suscripción tiene cuota
  tags                = local.tags
}

resource "azurerm_linux_web_app" "api" {
  name                = "app-${var.prefix}-${local.suffix}"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  service_plan_id     = azurerm_service_plan.main.id
  https_only          = true
  tags                = local.tags

  site_config {
    always_on        = false
    app_command_line = "gunicorn -w 2 -k uvicorn.workers.UvicornWorker source_apis.app.main:app --timeout 60"
    application_stack {
      python_version = "3.12"
    }
  }

  app_settings = {
    SCM_DO_BUILD_DURING_DEPLOYMENT = "true"
    PG_DSN                         = var.pg_dsn
    JWT_SECRET                     = random_password.api["jwt-secret"].result
    WEBHOOK_SECRET                 = random_password.api["webhook-secret"].result
    ADMIN_TOKEN                    = random_password.api["admin-token"].result
    EVENTHUB_CONNECTION_STRING     = azurerm_eventhub_authorization_rule.api_send.primary_connection_string
    EVENTHUB_NAME                  = azurerm_eventhub.pagos.name
    OAUTH_CLIENTS                  = jsonencode({ "databricks-ingesta" = random_password.api["cobranzas-client-secret"].result })
    BUREAU_API_KEYS                = jsonencode({ (random_password.api["bureau-api-key"].result) = "andescredito" })
  }
}

# ---------------------------------------------------------------- Key Vault (única fuente de secretos)
resource "azurerm_key_vault" "main" {
  name                       = "kv-${var.prefix}-${local.suffix}"
  location                   = azurerm_resource_group.main.location
  resource_group_name        = azurerm_resource_group.main.name
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  sku_name                   = "standard"
  soft_delete_retention_days = 7
  purge_protection_enabled   = false # para poder borrarlo del todo con `down`
  tags                       = local.tags

  # Quien despliega (el service principal de GitHub) puede leer y escribir secretos.
  access_policy {
    tenant_id          = data.azurerm_client_config.current.tenant_id
    object_id          = data.azurerm_client_config.current.object_id
    secret_permissions = ["Get", "List", "Set", "Delete", "Purge", "Recover"]
  }
}

locals {
  kv_secrets = {
    "pg-core-dsn"                = var.pg_dsn
    "api-base-url"               = "https://${azurerm_linux_web_app.api.default_hostname}"
    "cobranzas-client-id"        = "databricks-ingesta"
    "cobranzas-client-secret"    = random_password.api["cobranzas-client-secret"].result
    "bureau-api-key"             = random_password.api["bureau-api-key"].result
    "eventhub-connection-string" = azurerm_eventhub_authorization_rule.databricks_listen.primary_connection_string
    "webhook-secret"             = random_password.api["webhook-secret"].result
    "admin-token"                = random_password.api["admin-token"].result
  }
}

resource "azurerm_key_vault_secret" "main" {
  # nonsensitive solo en las CLAVES del mapa (los nombres); los valores siguen siendo secretos.
  for_each     = nonsensitive(toset(keys(local.kv_secrets)))
  name         = each.key
  value        = local.kv_secrets[each.key]
  key_vault_id = azurerm_key_vault.main.id
}

# ---------------------------------------------------------------- Storage del lakehouse + identidad
# Las tablas de Unity Catalog viven en NUESTRO storage (ADLS Gen2). Databricks entra con la identidad
# administrada del Access Connector: no hay claves de storage en ningún lado.
resource "azurerm_storage_account" "lake" {
  name                            = "st${var.prefix}${local.suffix}"
  location                        = azurerm_resource_group.main.location
  resource_group_name             = azurerm_resource_group.main.name
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  account_kind                    = "StorageV2"
  is_hns_enabled                  = true # ADLS Gen2: carpetas reales, lo que pide Unity Catalog
  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = false
  tags                            = local.tags
}

resource "azurerm_storage_container" "lakehouse" {
  name               = "lakehouse"
  storage_account_id = azurerm_storage_account.lake.id
}

resource "azurerm_databricks_access_connector" "main" {
  name                = "ac-${var.prefix}"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  tags                = local.tags
  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_role_assignment" "connector_storage" {
  scope                = azurerm_storage_account.lake.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_databricks_access_connector.main.identity[0].principal_id
}

# ---------------------------------------------------------------- Azure Databricks
resource "azurerm_databricks_workspace" "main" {
  name                        = "dbw-${var.prefix}"
  location                    = azurerm_resource_group.main.location
  resource_group_name         = azurerm_resource_group.main.name
  sku                         = var.databricks_sku
  managed_resource_group_name = "databricks-rg-${var.prefix}" # lo administra Azure; se borra con el workspace
  tags                        = local.tags
}

# ---------------------------------------------------------------- Presupuesto (opcional)
resource "azurerm_consumption_budget_resource_group" "main" {
  count             = var.budget_email == "" ? 0 : 1
  name              = "budget-${var.prefix}"
  resource_group_id = azurerm_resource_group.main.id
  amount            = var.budget_usd
  time_grain        = "Monthly"

  time_period {
    start_date = formatdate("YYYY-MM-01'T'00:00:00Z", timestamp())
  }

  notification {
    enabled        = true
    operator       = "GreaterThan"
    threshold      = 80
    contact_emails = [var.budget_email]
  }

  lifecycle {
    ignore_changes = [time_period] # timestamp() cambia en cada corrida
  }
}
