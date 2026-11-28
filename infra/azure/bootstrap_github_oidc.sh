#!/usr/bin/env bash
# =====================================================================
# Una sola vez, en Azure Cloud Shell (portal.azure.com → ícono >_ → Bash):
#
#   curl -sL https://raw.githubusercontent.com/<OWNER>/<REPO>/main/infra/azure/bootstrap_github_oidc.sh \
#     | bash -s -- <OWNER>/<REPO>
#
# Crea la identidad con la que GitHub Actions despliega en Azure SIN contraseñas (OIDC / federated credential):
#   - App registration + service principal "gh-andes-credito"
#   - Credencial federada: solo el environment "azure" de TU repo puede usarla
#   - Roles en la suscripción: Contributor (crear recursos) y Role Based Access Control Administrator
#     (dar a Databricks permiso sobre su storage)
#   - Permiso de Microsoft Graph User.ReadWrite.All (crear y borrar el usuario temporal de las capturas)
#   - Registra los resource providers que usa el proyecto
#
# Al final imprime 3 IDs. NO son secretos: van como *variables* del repo en GitHub.
# Para deshacerlo: bash bootstrap_github_oidc.sh <OWNER>/<REPO> --remove
# =====================================================================
set -euo pipefail

REPO="${1:?Uso: bootstrap_github_oidc.sh <owner>/<repo> [--remove]}"
APP_NAME="gh-andes-credito"
SUB_ID=$(az account show --query id -o tsv)
TENANT_ID=$(az account show --query tenantId -o tsv)

if [ "${2:-}" = "--remove" ]; then
  APP_ID=$(az ad app list --display-name "$APP_NAME" --query "[0].appId" -o tsv)
  [ -n "$APP_ID" ] && az ad app delete --id "$APP_ID" && echo "App $APP_NAME borrada (y sus roles)."
  exit 0
fi

echo "==> Resource providers"
for rp in Microsoft.Databricks Microsoft.EventHub Microsoft.Web Microsoft.KeyVault Microsoft.Storage \
          Microsoft.ManagedIdentity Microsoft.Consumption; do
  az provider register --namespace "$rp" -o none
done

echo "==> App registration $APP_NAME"
APP_ID=$(az ad app list --display-name "$APP_NAME" --query "[0].appId" -o tsv)
if [ -z "$APP_ID" ]; then
  APP_ID=$(az ad app create --display-name "$APP_NAME" --query appId -o tsv)
fi
az ad sp show --id "$APP_ID" -o none 2>/dev/null || az ad sp create --id "$APP_ID" -o none
SP_OID=$(az ad sp show --id "$APP_ID" --query id -o tsv)

echo "==> Credencial federada (repo:$REPO:environment:azure)"
if ! az ad app federated-credential list --id "$APP_ID" --query "[?name=='github-azure']" -o tsv | grep -q .; then
  az ad app federated-credential create --id "$APP_ID" --parameters "{
    \"name\": \"github-azure\",
    \"issuer\": \"https://token.actions.githubusercontent.com\",
    \"subject\": \"repo:${REPO}:environment:azure\",
    \"audiences\": [\"api://AzureADTokenExchange\"]
  }" -o none
fi

echo "==> Roles en la suscripción"
for role in "Contributor" "Role Based Access Control Administrator"; do
  az role assignment create --assignee-object-id "$SP_OID" --assignee-principal-type ServicePrincipal \
    --role "$role" --scope "/subscriptions/$SUB_ID" -o none 2>/dev/null || true
done

echo "==> Microsoft Graph: User.ReadWrite.All (usuario temporal para las capturas)"
GRAPH=00000003-0000-0000-c000-000000000000
USER_RW=741f803b-c850-494e-b5df-cde7c675a1ca   # User.ReadWrite.All (Application)
az ad app permission add --id "$APP_ID" --api "$GRAPH" --api-permissions "${USER_RW}=Role" -o none 2>/dev/null || true
sleep 10
az ad app permission admin-consent --id "$APP_ID" -o none \
  || echo "   (no se pudo dar el consentimiento: hacelo en Entra ID → App registrations → $APP_NAME → API permissions)"

DOMAIN=$(az rest --method get --url https://graph.microsoft.com/v1.0/domains \
  --query "value[?isDefault].id | [0]" -o tsv 2>/dev/null || echo "")

cat <<OUT

Listo. En GitHub → tu repo → Settings → Secrets and variables → Actions → pestaña *Variables*, creá:

  AZURE_CLIENT_ID       = $APP_ID
  AZURE_TENANT_ID       = $TENANT_ID
  AZURE_SUBSCRIPTION_ID = $SUB_ID
  AZURE_DOMAIN          = $DOMAIN

(No son secretos: sin el token OIDC que solo emite GitHub para tu repo no sirven para nada.)
OUT
