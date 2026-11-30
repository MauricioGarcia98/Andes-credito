# 08 · Gobierno y seguridad

## Qué vas a construir

- Un **catálogo de Unity Catalog** por entorno (`andes_credito_dev`, `andes_credito_prod`) guardado en **nuestro
  storage de Azure** (ADLS Gen2), con esquemas `raw`, `bronze`, `silver`, `gold`, `ops`.
- **Grupos** y permisos por esquema, **máscaras de columna** para la PII, **linaje** automático.
- **Secretos** en Azure Key Vault y cero contraseñas en el código o en GitHub.

![Gobierno](../arquitectura/img/07-gobierno-y-seguridad.png)

## Decisiones técnicas

| Decisión | Opciones | Elegido | Por qué |
|---|---|---|---|
| Aislar entornos | workspaces separados, esquemas con prefijo | **un catálogo por entorno** | mismo SQL con `${catalog}`; permisos por catálogo; barato |
| Dónde viven los datos | storage administrado por Databricks | **storage propio + external location** | los datos son nuestros (sobreviven al workspace) y Databricks entra con una **identidad administrada** (Access Connector), sin claves |
| PII | vistas sin PII, copiar tablas | **máscaras de columna** | una sola tabla; el motor decide qué ve cada uno; no hay copias que se desincronicen |
| Secretos | variables en GitHub, archivos | **Key Vault** (fuente de verdad) → secret scope | rotación central; Databricks lee del scope; GitHub no guarda nada de Azure (OIDC) |

## Permisos por grupo

[`src/sql/governance/grants.sql`](../../src/sql/governance/grants.sql):

```sql
-- Silver tiene PII → solo data_engineers. Bronze y raw → solo data_engineers.
GRANT USE CATALOG ON CATALOG ${catalog} TO `riesgo_analistas`;
GRANT USE SCHEMA, SELECT ON SCHEMA ${catalog}.gold TO `riesgo_analistas`;
GRANT EXECUTE ON FUNCTION ${catalog}.ops.prob_pago TO `riesgo_analistas`;
-- El directorio solo ve las tablas que necesita, no todo gold:
GRANT SELECT ON TABLE ${catalog}.gold.mv_cartera TO `directorio`;
```

| Grupo | Ve |
|---|---|
| `data_engineers` | todo |
| `riesgo_analistas` | gold + Metric View |
| `cobranzas_gestores` | gold (nombre y teléfono para llamar, vía máscara) |
| `directorio` | solo métricas agregadas |
| `pii_readers` | PII sin enmascarar |

## La máscara de PII

En silver: `dni STRING MASK ${catalog}.ops.mask_pii`. La función
([`src/sql/setup/00_ddl.sql`](../../src/sql/setup/00_ddl.sql)) devuelve el valor real solo si el usuario es
miembro de `pii_readers` o `cobranzas_gestores` (`is_account_group_member` / `is_member`); al resto le muestra el
valor enmascarado. **Lección real**: la identidad técnica del job del buró necesita el DNI
real para consultar; al principio recibía `***` y el buró respondía "DNI inválido". Se la agregó a `pii_readers`
en el setup (mínimo privilegio, pero explícito).

## Qué tenés que ver

![Catálogo](../capturas/azure/35-ui-catalogo.png)

El esquema `gold` con sus 24 tablas, dueño `gh-andes-credito` (la identidad técnica) y un comentario por tabla.

![Linaje](../capturas/azure/36-ui-linaje.png)

El linaje de `portfolio_snapshot`: qué vistas, Metric View y **agentes de Genie** dependen de ella. Antes de
cambiar una tabla, se mira esto.

Del lado de Azure, el storage propio y el Access Connector:

![Storage](../capturas/azure/54-portal-storage.png)
![Access Connector](../capturas/azure/56-portal-access-connector.png)

## Construilo vos, paso a paso

1. **Storage credential + external location + catálogo** (lo hace `scripts/plataforma/databricks_azure.py setup`): credencial con el Access Connector, external location sobre `abfss://lakehouse@<storage>.dfs.core.windows.net/`, `CREATE CATALOG andes_credito_dev MANAGED LOCATION '...'`.
2. **Esquemas y Volume** en `resources/catalog.yml` (bundle): `raw`, `bronze`, `silver`, `gold`, `ops`, y el Volume `raw.landing`.
3. **Grupos** (`data_engineers`, `riesgo_analistas`, `cobranzas_gestores`, `directorio`, `pii_readers`): los crea el setup; agregá la identidad técnica a `data_engineers` y `pii_readers`.
4. **Función de máscara** `ops.mask_pii` en el DDL (devuelve el valor solo a `pii_readers`/`cobranzas_gestores`) y `MASK` en las columnas de silver.
5. **Permisos** en `src/sql/governance/grants.sql`, aplicados por la tarea `gold_views_and_grants` del bootstrap.
   ✅ Con un usuario de `riesgo_analistas`: `SELECT dni FROM silver.clients` → sin permiso; `SELECT * FROM gold.mv_cartera` → anda.
6. **Secretos**: Terraform los escribe en Key Vault; el setup los copia a un secret scope de Databricks; el código los lee con `dbutils.secrets.get(scope, clave)`. Verificá que ningún log los muestre.

## Para entrevistas

> "Un catálogo por entorno sobre storage propio al que Databricks entra con identidad administrada, sin claves.
> Permisos por grupo y por esquema, PII con máscaras de columna en el motor, linaje automático, secretos en Key
> Vault y GitHub entra a Azure por OIDC: no hay una sola contraseña guardada."
