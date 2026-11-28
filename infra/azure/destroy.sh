#!/usr/bin/env bash
# Borra TODO lo de Azure: el resource group entero (Event Hubs, App Service, Key Vault, storage, Databricks).
# Databricks crea además un resource group "administrado" (databricks-rg-...) que Azure borra solo al borrar el workspace.
#   CONFIRM=yes bash infra/azure/destroy.sh     (sin CONFIRM pide escribir el nombre)
set -euo pipefail
RG="${RG:-rg-andescredito}"
if [ "${CONFIRM:-}" != "yes" ]; then
  read -r -p "Esto borra el resource group $RG completo. Escribí el nombre para confirmar: " ok
  [ "$ok" = "$RG" ] || { echo "Cancelado."; exit 1; }
fi
if az group exists -n "$RG" | grep -q true; then
  KV=$(az keyvault list -g "$RG" --query "[0].name" -o tsv)
  az group delete -n "$RG" --yes
  # Key Vault queda en "soft delete" 7-90 días: lo purgamos para que el nombre se pueda reusar al recrear.
  [ -n "$KV" ] && az keyvault purge -n "$KV" -o none 2>/dev/null || true
  echo "Resource group $RG borrado."
else
  echo "No existe $RG: nada que borrar."
fi
