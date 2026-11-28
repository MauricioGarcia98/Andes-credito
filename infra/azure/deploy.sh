#!/usr/bin/env bash
# =====================================================================
# Infraestructura Azure de AndesCrédito. Todo en UN resource group: se borra entero con destroy.sh.
#   - Event Hubs (Basic) con el hub "pagos"            → pagos en vivo (streaming)
#   - App Service (Linux B1) con la API de la empresa   → webhooks del procesador, buró y cobranzas
#   - Key Vault con los secretos                       → fuente única de secretos
#   - Storage ADLS Gen2 + Access Connector (identidad)  → almacenamiento del catálogo de Unity Catalog
#   - Azure Databricks (trial = Premium gratis 14 días) → lakehouse, Unity Catalog, Genie
#   - Presupuesto con alerta (si se define BUDGET_EMAIL)
# Lo corre GitHub Actions (.github/workflows/plataforma.yml) o vos con `az login`. Idempotente: si lo corrés
# dos veces reusa todo, incluidos los secretos guardados en Key Vault.
# Requisitos: PG_DSN (Neon). Salida: variables en $AZ_OUT (default infra/azure/.outputs.env, fuera de git).
# =====================================================================
set -euo pipefail

PREFIX="${PREFIX:-andescredito}"
LOCATION="${LOCATION:-eastus2}"
RG="${RG:-rg-${PREFIX}}"
SUB_ID=$(az account show --query id -o tsv)
SUFFIX="${SUFFIX:-$(echo -n "$PREFIX$SUB_ID" | md5sum | cut -c1-5)}"
EH_NS="ehns-${PREFIX}-${SUFFIX}"
APP_PLAN="asp-${PREFIX}"
APP="app-${PREFIX}-${SUFFIX}"
KV="kv-${PREFIX}-${SUFFIX}"
SA="st${PREFIX}${SUFFIX}"
AC="ac-${PREFIX}"
DBX="dbw-${PREFIX}"
DBX_SKU="${DBX_SKU:-trial}"
BUDGET_USD="${BUDGET_USD:-30}"
AZ_OUT="${AZ_OUT:-infra/azure/.outputs.env}"
: "${PG_DSN:?Definí PG_DSN (connection string de Neon, con sslmode=require)}"

rand() { python3 -c "import secrets; print(secrets.token_urlsafe(24))"; }
mask() { [ -n "${GITHUB_ACTIONS:-}" ] && echo "::add-mask::$1" || true; }

echo "==> Resource group $RG ($LOCATION)"
az group create -n "$RG" -l "$LOCATION" --tags proyecto=andes-credito -o none

echo "==> Key Vault $KV (los secretos se reusan si ya existen)"
az keyvault show -n "$KV" -o none 2>/dev/null || \
  az keyvault create -g "$RG" -n "$KV" -l "$LOCATION" --enable-rbac-authorization false -o none
# object id de quien corre el script (usuario o service principal de CI), sacado del propio token: un service
# principal no puede leer el directorio de Entra ID sin permisos extra.
ME_OID=$(az account get-access-token --query accessToken -o tsv | python3 -c \
  "import sys,json,base64; p=sys.stdin.read().split('.')[1]; print(json.loads(base64.urlsafe_b64decode(p+'='*(-len(p)%4)))['oid'])")
az keyvault set-policy -n "$KV" --object-id "$ME_OID" --secret-permissions get list set delete -o none
kv_get() { az keyvault secret show --vault-name "$KV" -n "$1" --query value -o tsv 2>/dev/null || true; }
kv_get_or_new() { local v; v=$(kv_get "$1"); [ -z "$v" ] && v=$(rand); mask "$v"; echo "$v"; }
JWT_SECRET=$(kv_get_or_new jwt-secret); WEBHOOK_SECRET=$(kv_get_or_new webhook-secret)
ADMIN_TOKEN=$(kv_get_or_new admin-token); COBRANZAS_SECRET=$(kv_get_or_new cobranzas-client-secret)
BUREAU_KEY=$(kv_get_or_new bureau-api-key)

echo "==> Event Hubs $EH_NS / pagos"
az eventhubs namespace show -g "$RG" -n "$EH_NS" -o none 2>/dev/null || \
  az eventhubs namespace create -g "$RG" -n "$EH_NS" -l "$LOCATION" --sku Basic -o none
az eventhubs eventhub show -g "$RG" --namespace-name "$EH_NS" -n pagos -o none 2>/dev/null || \
  az eventhubs eventhub create -g "$RG" --namespace-name "$EH_NS" -n pagos --partition-count 2 --retention-time 1 \
    --cleanup-policy Delete -o none
for rule in "api-send Send" "databricks-listen Listen"; do
  set -- $rule
  az eventhubs eventhub authorization-rule show -g "$RG" --namespace-name "$EH_NS" --eventhub-name pagos -n "$1" -o none 2>/dev/null || \
    az eventhubs eventhub authorization-rule create -g "$RG" --namespace-name "$EH_NS" --eventhub-name pagos -n "$1" --rights "$2" -o none
done
EH_SEND=$(az eventhubs eventhub authorization-rule keys list -g "$RG" --namespace-name "$EH_NS" --eventhub-name pagos -n api-send --query primaryConnectionString -o tsv)
EH_LISTEN=$(az eventhubs eventhub authorization-rule keys list -g "$RG" --namespace-name "$EH_NS" --eventhub-name pagos -n databricks-listen --query primaryConnectionString -o tsv)
mask "$EH_SEND"; mask "$EH_LISTEN"

echo "==> App Service $APP"
az appservice plan show -g "$RG" -n "$APP_PLAN" -o none 2>/dev/null || \
  az appservice plan create -g "$RG" -n "$APP_PLAN" -l "$LOCATION" --is-linux --sku B1 -o none
az webapp show -g "$RG" -n "$APP" -o none 2>/dev/null || \
  az webapp create -g "$RG" -p "$APP_PLAN" -n "$APP" --runtime "PYTHON:3.12" -o none
az webapp config set -g "$RG" -n "$APP" --startup-file \
  "gunicorn -w 2 -k uvicorn.workers.UvicornWorker source_apis.app.main:app --timeout 60" -o none
az webapp config appsettings set -g "$RG" -n "$APP" -o none --settings \
  SCM_DO_BUILD_DURING_DEPLOYMENT=true PG_DSN="$PG_DSN" JWT_SECRET="$JWT_SECRET" WEBHOOK_SECRET="$WEBHOOK_SECRET" \
  ADMIN_TOKEN="$ADMIN_TOKEN" EVENTHUB_CONNECTION_STRING="$EH_SEND" EVENTHUB_NAME=pagos \
  OAUTH_CLIENTS="{\"databricks-ingesta\": \"$COBRANZAS_SECRET\"}" BUREAU_API_KEYS="{\"$BUREAU_KEY\": \"andescredito\"}"
az webapp update -g "$RG" -n "$APP" --https-only true -o none
API_URL="https://${APP}.azurewebsites.net"

echo "==> Secretos en Key Vault"
for kv in "pg-core-dsn=$PG_DSN" "api-base-url=$API_URL" "cobranzas-client-id=databricks-ingesta" \
          "cobranzas-client-secret=$COBRANZAS_SECRET" "bureau-api-key=$BUREAU_KEY" "eventhub-connection-string=$EH_LISTEN" \
          "jwt-secret=$JWT_SECRET" "webhook-secret=$WEBHOOK_SECRET" "admin-token=$ADMIN_TOKEN"; do
  az keyvault secret set --vault-name "$KV" -n "${kv%%=*}" --value "${kv#*=}" -o none
done

echo "==> Storage ADLS Gen2 $SA + Access Connector $AC (identidad de Databricks sobre el storage)"
az storage account show -g "$RG" -n "$SA" -o none 2>/dev/null || \
  az storage account create -g "$RG" -n "$SA" -l "$LOCATION" --sku Standard_LRS --kind StorageV2 \
    --hns true --min-tls-version TLS1_2 --allow-blob-public-access false -o none
az storage container create --account-name "$SA" -n lakehouse --auth-mode login -o none 2>/dev/null || \
  az storage fs create --account-name "$SA" -n lakehouse --auth-mode key -o none 2>/dev/null || true
az extension add -n databricks -y -o none 2>/dev/null || true
az databricks access-connector show -g "$RG" -n "$AC" -o none 2>/dev/null || \
  az databricks access-connector create -g "$RG" -n "$AC" -l "$LOCATION" --identity-type SystemAssigned -o none
AC_ID=$(az databricks access-connector show -g "$RG" -n "$AC" --query id -o tsv)
AC_PRINCIPAL=$(az databricks access-connector show -g "$RG" -n "$AC" --query identity.principalId -o tsv)
SA_ID=$(az storage account show -g "$RG" -n "$SA" --query id -o tsv)
az role assignment create --assignee-object-id "$AC_PRINCIPAL" --assignee-principal-type ServicePrincipal \
  --role "Storage Blob Data Contributor" --scope "$SA_ID" -o none 2>/dev/null || true

echo "==> Azure Databricks $DBX ($DBX_SKU)"
az databricks workspace show -g "$RG" -n "$DBX" -o none 2>/dev/null || \
  az databricks workspace create -g "$RG" -n "$DBX" -l "$LOCATION" --sku "$DBX_SKU" -o none
DBX_URL="https://$(az databricks workspace show -g "$RG" -n "$DBX" --query workspaceUrl -o tsv)"
DBX_ID=$(az databricks workspace show -g "$RG" -n "$DBX" --query id -o tsv)

if [ -n "${BUDGET_EMAIL:-}" ]; then
  echo "==> Presupuesto de ${BUDGET_USD} USD con alerta al 80 %"
  az consumption budget create --budget-name "budget-${PREFIX}" --amount "$BUDGET_USD" --category cost --time-grain monthly \
    --start-date "$(date +%Y-%m-01)" --end-date "$(date -d '+1 year' +%Y-%m-01)" --resource-group "$RG" \
    --notifications "{\"al80\":{\"enabled\":true,\"operator\":\"GreaterThan\",\"threshold\":80,\"contactEmails\":[\"$BUDGET_EMAIL\"]}}" -o none \
    || echo "   (no se pudo crear el presupuesto por CLI: crealo en Cost Management)"
fi

# Solo valores NO secretos: los secretos quedan en Key Vault.
cat > "$AZ_OUT" <<OUT
RG=$RG
LOCATION=$LOCATION
APP=$APP
API_URL=$API_URL
KEY_VAULT=$KV
EVENTHUBS_NAMESPACE=$EH_NS
STORAGE_ACCOUNT=$SA
ACCESS_CONNECTOR_ID=$AC_ID
DATABRICKS_HOST=$DBX_URL
DATABRICKS_AZURE_RESOURCE_ID=$DBX_ID
OUT
[ -n "${GITHUB_ENV:-}" ] && cat "$AZ_OUT" >> "$GITHUB_ENV"
echo; echo "Listo:"; cat "$AZ_OUT"
