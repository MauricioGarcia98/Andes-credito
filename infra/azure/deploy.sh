#!/usr/bin/env bash
# =====================================================================
# Infraestructura Azure de AndesCrédito (todo en UN resource group: se borra entero al terminar).
#   - Event Hubs (Basic) con el hub "pagos"
#   - App Service (Linux B1) con la API de la empresa
#   - Key Vault con los secretos (lo lee Databricks vía secret scope)
#   - Azure Databricks (Premium, para Unity Catalog)
#   - Alerta de presupuesto
# Requisitos: az login, y las variables de abajo. Idempotente.
# =====================================================================
set -euo pipefail

PREFIX="${PREFIX:-andescredito}"
LOCATION="${LOCATION:-brazilsouth}"
RG="${RG:-rg-${PREFIX}}"
SUFFIX="${SUFFIX:-$(echo -n "$PREFIX$(az account show --query id -o tsv)" | md5sum | cut -c1-5)}"
EH_NS="ehns-${PREFIX}-${SUFFIX}"
APP_PLAN="asp-${PREFIX}"
APP="app-${PREFIX}-${SUFFIX}"
KV="kv-${PREFIX}-${SUFFIX}"
DBX="dbw-${PREFIX}"
BUDGET_USD="${BUDGET_USD:-20}"
: "${PG_DSN:?Definí PG_DSN (connection string de Neon, con sslmode=require)}"
: "${BUDGET_EMAIL:?Definí BUDGET_EMAIL para la alerta de presupuesto}"

rand() { python3 -c "import secrets; print(secrets.token_urlsafe(24))"; }
JWT_SECRET="${JWT_SECRET:-$(rand)}"; WEBHOOK_SECRET="${WEBHOOK_SECRET:-$(rand)}"; ADMIN_TOKEN="${ADMIN_TOKEN:-$(rand)}"
COBRANZAS_SECRET="${COBRANZAS_SECRET:-$(rand)}"; BUREAU_KEY="${BUREAU_KEY:-$(rand)}"

echo "==> Resource group $RG ($LOCATION)"
az group create -n "$RG" -l "$LOCATION" -o none

echo "==> Event Hubs $EH_NS / pagos"
az eventhubs namespace create -g "$RG" -n "$EH_NS" -l "$LOCATION" --sku Basic -o none
az eventhubs eventhub create -g "$RG" --namespace-name "$EH_NS" -n pagos --partition-count 2 --retention-time 1 --cleanup-policy Delete -o none
az eventhubs eventhub authorization-rule create -g "$RG" --namespace-name "$EH_NS" --eventhub-name pagos -n api-send --rights Send -o none
az eventhubs eventhub authorization-rule create -g "$RG" --namespace-name "$EH_NS" --eventhub-name pagos -n databricks-listen --rights Listen -o none
EH_SEND=$(az eventhubs eventhub authorization-rule keys list -g "$RG" --namespace-name "$EH_NS" --eventhub-name pagos -n api-send --query primaryConnectionString -o tsv)
EH_LISTEN=$(az eventhubs eventhub authorization-rule keys list -g "$RG" --namespace-name "$EH_NS" --eventhub-name pagos -n databricks-listen --query primaryConnectionString -o tsv)

echo "==> App Service $APP"
az appservice plan create -g "$RG" -n "$APP_PLAN" --is-linux --sku B1 -o none
az webapp create -g "$RG" -p "$APP_PLAN" -n "$APP" --runtime "PYTHON:3.12" -o none
az webapp config set -g "$RG" -n "$APP" --startup-file "gunicorn -w 2 -k uvicorn.workers.UvicornWorker source_apis.app.main:app --timeout 60" -o none
az webapp config appsettings set -g "$RG" -n "$APP" -o none --settings \
  SCM_DO_BUILD_DURING_DEPLOYMENT=true PG_DSN="$PG_DSN" JWT_SECRET="$JWT_SECRET" WEBHOOK_SECRET="$WEBHOOK_SECRET" \
  ADMIN_TOKEN="$ADMIN_TOKEN" EVENTHUB_CONNECTION_STRING="$EH_SEND" EVENTHUB_NAME=pagos \
  OAUTH_CLIENTS="{\"databricks-ingesta\": \"$COBRANZAS_SECRET\"}" BUREAU_API_KEYS="{\"$BUREAU_KEY\": \"andescredito\"}"
az webapp update -g "$RG" -n "$APP" --https-only true -o none
API_URL="https://${APP}.azurewebsites.net"

echo "==> Key Vault $KV"
az keyvault create -g "$RG" -n "$KV" -l "$LOCATION" --enable-rbac-authorization false -o none
for kv in "pg-core-dsn=$PG_DSN" "api-base-url=$API_URL" "cobranzas-client-id=databricks-ingesta" \
          "cobranzas-client-secret=$COBRANZAS_SECRET" "bureau-api-key=$BUREAU_KEY" "eventhub-connection-string=$EH_LISTEN"; do
  az keyvault secret set --vault-name "$KV" -n "${kv%%=*}" --value "${kv#*=}" -o none
done

echo "==> Azure Databricks $DBX (Premium)"
az extension add -n databricks -y -o none 2>/dev/null || true
az databricks workspace create -g "$RG" -n "$DBX" -l "$LOCATION" --sku premium -o none
DBX_URL="https://$(az databricks workspace show -g "$RG" -n "$DBX" --query workspaceUrl -o tsv)"

echo "==> Presupuesto de ${BUDGET_USD} USD"
az consumption budget create --budget-name "budget-${PREFIX}" --amount "$BUDGET_USD" --category cost --time-grain monthly \
  --start-date "$(date +%Y-%m-01)" --end-date "$(date -d '+1 year' +%Y-%m-01)" --resource-group "$RG" \
  --notifications "{\"al80\":{\"enabled\":true,\"operator\":\"GreaterThan\",\"threshold\":80,\"contactEmails\":[\"$BUDGET_EMAIL\"]}}" -o none \
  || echo "   (no se pudo crear el presupuesto por CLI: crealo en Cost Management)"

cat <<OUT

Listo. Guardá estos valores (NO los subas al repo):
  API_URL=$API_URL
  WEBHOOK_SECRET=$WEBHOOK_SECRET
  ADMIN_TOKEN=$ADMIN_TOKEN
  COBRANZAS_CLIENT_SECRET=$COBRANZAS_SECRET
  BUREAU_API_KEY=$BUREAU_KEY
  EVENTHUBS_NAMESPACE=$EH_NS
  KEY_VAULT=$KV  (DNS: https://${KV}.vault.azure.net/  ResourceID: $(az keyvault show -n "$KV" --query id -o tsv))
  DATABRICKS_HOST=$DBX_URL

Siguiente: desplegar la API → infra/azure/deploy_api.sh, y crear el secret scope (ver "Paso a paso.md", paso 5).
OUT
