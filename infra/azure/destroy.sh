#!/usr/bin/env bash
# Borra TODO lo de Azure (el repo queda como evidencia). Pide confirmación.
set -euo pipefail
RG="${RG:-rg-andescredito}"
read -r -p "Esto borra el resource group $RG completo. Escribí el nombre para confirmar: " ok
[ "$ok" = "$RG" ] && az group delete -n "$RG" --yes --no-wait && echo "Borrado en curso."
