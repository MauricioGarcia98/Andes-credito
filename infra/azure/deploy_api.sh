#!/usr/bin/env bash
# Publica la API (source_apis/) en el App Service con zip deploy.
set -euo pipefail
RG="${RG:-rg-andescredito}"; APP="${APP:?Definí APP (nombre del web app)}"
TMP=$(mktemp -d)
mkdir -p "$TMP/source_apis"
cp -r source_apis/app source_apis/__init__.py "$TMP/source_apis/"
cp source_apis/requirements.txt "$TMP/requirements.txt"
(cd "$TMP" && zip -qr app.zip .)
az webapp deploy -g "$RG" -n "$APP" --src-path "$TMP/app.zip" --type zip
echo "Probá: curl https://${APP}.azurewebsites.net/health"
