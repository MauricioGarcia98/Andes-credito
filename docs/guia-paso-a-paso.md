# Guía visual: levantar AndesCrédito paso a paso

> **Versión detallada, clic por clic, con verificación y errores de cada paso:**
> [tutorial · 15 · Levantar todo desde cero](tutorial/15-levantar-desde-cero.md). Esta página es el resumen visual.

Esta guía muestra **cómo se levanta el proyecto completo desde cero** (Neon + Azure + Databricks) y qué se ve
en cada paso. Cada imagen tiene una etiqueta:

- **Salida real**: datos reales de las corridas (consola de Azure, GitHub Actions, Terraform, Databricks).
- **Ilustración**: pantallas que piden tu login personal (configuración de GitHub, consola de cuenta de
  Databricks); muestran con números dónde hacer clic.

Tiempo total: **10 minutos de configuración** (una sola vez) + **~25 minutos** que corre solo.

> Para entender *por qué* está armado así: [explicacion-completa.md](explicacion-completa.md) y los
> diagramas [12 · plataforma](arquitectura/img/12-plataforma-azure.png) y
> [14 · up/down](arquitectura/img/14-reproducible-up-down.png).

---

## Antes de empezar: qué necesitás

| Cuenta | Para qué | Costo |
|---|---|---|
| GitHub | el repositorio y GitHub Actions (el "robot" que levanta todo) | gratis |
| Azure (suscripción) | donde corre la infraestructura y Databricks | ~USD 1-3 por día mientras está prendido |
| Neon | la base de datos del sistema de préstamos | gratis |

---

## Paso 1 · Azure: crear la identidad para GitHub (una sola vez)

![Paso 1](capturas/guia/g01-azure-cloudshell.png)

**Qué hacés:** en [portal.azure.com](https://portal.azure.com) abrís **Cloud Shell** (ícono `>_` arriba) en modo
Bash y corrés el script [`infra/azure/bootstrap_github_oidc.sh`](../infra/azure/bootstrap_github_oidc.sh)
pasándole el nombre de tu repositorio.

**Qué hace por dentro:**
1. Crea una "identidad" en Entra ID (`gh-andes-credito`) que representa a GitHub Actions.
2. Le dice a Azure: "confiá en los tokens que GitHub emite **solo para este repositorio** y su environment `azure`"
   (credencial federada OIDC). Así GitHub entra a Azure **sin ninguna contraseña guardada**.
3. Le da permisos para crear recursos (Contributor) y asignar roles (RBAC Administrator).
4. Le da permiso para crear el usuario temporal que saca las capturas.

**Qué te devuelve:** 4 valores (`AZURE_CLIENT_ID`, `TENANT_ID`, `SUBSCRIPTION_ID`, `DOMAIN`). No son secretos.

> **Si tu repositorio es privado** el comando `curl` da 404: pegá el contenido del script en la consola.
> **Si el login de GitHub falla con `AADSTS700213`**: GitHub usa un formato nuevo de identidad (con números);
> el error muestra el valor exacto, ver [plataforma.md](plataforma.md).

---

## Paso 2 · GitHub: guardar la clave de Neon

![Paso 2](capturas/guia/g02-github-secreto.png)

**Qué hacés:**
1. En [console.neon.tech](https://console.neon.tech) → Account settings → **API keys** → crear una clave.
2. En tu repo de GitHub → **Settings → Environments → azure** (lo crea solo la primera corrida).
3. **Add environment secret** → nombre `NEON_API_KEY` (o `NEON`) → pegás la clave.

**Por qué ahí:** los *secrets* de GitHub se guardan cifrados, nunca se muestran en los registros y solo los usa el
environment `azure`. **La clave nunca se pega en un chat ni en el código.**

---

## Paso 3 · Databricks: activar la cuenta (una sola vez)

![Paso 3](capturas/guia/g03-databricks-cuenta.png)

**Cuándo:** después del primer `up`, cuando Terraform ya creó el workspace.

**Por qué hace falta:** el primer workspace de Azure Databricks de tu organización crea una **cuenta de Databricks**
que queda sin dueño hasta que un **Administrador Global** entra una vez (regla de seguridad de Databricks). Hasta
entonces la API responde `Did not find workspace with specified org ID`. Se hace **una sola vez en la vida**: aunque
después borres todo, la cuenta queda activa.

---

## Paso 4 · Levantar todo con un botón

![Paso 4](capturas/guia/g04-github-corrida.png)

**Qué hacés:** GitHub → **Actions → plataforma → Run workflow → `up`**, o cambiás `accion: up` en
[`infra/estado.yml`](../infra/estado.yml) y hacés push (estilo GitOps).

**Qué hace cada paso** (tiempos reales de la corrida):

| Paso | Qué hace | Por qué |
|---|---|---|
| Login a Azure (OIDC) | GitHub pide un token a Azure con su identidad | sin contraseñas |
| 1. Neon | crea el proyecto de base de datos por API | el sistema de préstamos de la empresa |
| 2. Core | carga 16 meses de historia (45.000 préstamos, 500.000 cuotas) | siempre los mismos datos (semilla fija) |
| 3. Terraform | crea toda la infraestructura de Azure | ver paso 5 |
| 4. API | espera que la API de la empresa responda | recibe pagos, expone buró y cobranzas |
| 5. Databricks | warehouse SQL, catálogo en nuestro storage, secretos desde Key Vault, grupos, usuario de capturas | lo que Terraform no maneja dentro de Databricks |
| 6. Bundle | despliega pipeline, jobs, dashboard y alertas (Databricks como código) | mismo código en todos los entornos |
| 7. Carga completa | extrae todo, corre bronze → silver → gold, arma el snapshot y las vistas | la primera foto completa |
| 8. Empresa en vivo | el simulador manda pagos → API → Event Hubs → Databricks, y corre la corrida horaria | prueba el streaming real |
| 9. Genie | despliega los 3 asistentes, los evalúa y les hace las preguntas ambiguas | la IA con definiciones gobernadas |
| 10. Capturas | saca las capturas de la interfaz y de la API | la evidencia de este documento |

---

## Paso 5 · Terraform crea Azure

![Paso 5](capturas/guia/g05-terraform.png)

**Qué crea** ([`infra/terraform/`](../infra/terraform/)): resource group, Event Hubs (Standard, el plan más barato que
habla Kafka), registro de imágenes + Container Apps para la API, Key Vault con los secretos, storage ADLS Gen2 para
el lakehouse, Access Connector (la identidad con la que Databricks entra al storage, sin claves) y el workspace de
Databricks.

**Cómo:** en **dos pasadas**. Primero el registro de imágenes; después construye la imagen Docker de la API y la sube;
por último crea todo lo demás apuntando a esa imagen. El **estado** de Terraform (qué creó) se guarda en un storage
aparte, así cualquier corrida sabe qué existe y `down` puede borrarlo.

---

## Paso 6 · Lo que queda corriendo en Azure

![Paso 6](capturas/azure/39-azure-recursos.png)

Todos los recursos viven en **un solo resource group** (`rg-andescredito`): `down` lo borra entero.

---

## Paso 7 · Databricks: jobs, pipeline y calidad

![Jobs](capturas/azure/20-databricks-jobs.png)

**Carga completa y corrida horaria** con cada tarea y su duración.

![Pipeline](capturas/azure/21-pipeline.png)

**El pipeline medallón**: todas las tablas bronze → silver → gold con sus filas, y las reglas de calidad
(*expectations*) que se verificaron.

![Calidad](capturas/azure/22-calidad.png)

**Los controles de calidad** después de cada corrida: conciliación con el sistema de origen, duplicados,
frescura de los datos, cambios de formato y costos.

### Así se ve en la interfaz de Databricks (capturas reales del workspace en Azure)

Estas capturas las sacó el robot entrando a la interfaz web como un usuario más (usuario temporal de Entra ID,
con contraseña y verificación en dos pasos por app de autenticación; es el paso "10. Capturas" del paso 4).

![Jobs & Pipelines](capturas/azure/30-ui-jobs.png)

**Jobs & Pipelines:** los cuatro recursos que despliega el bundle (carga completa, corrida horaria, pipeline
medallón y reproceso del snapshot), todos corriendo con la identidad técnica `gh-andes-credito` y con el
historial de corridas (✓ verdes = bien, ✗ rojas = intentos fallidos que después se corrigieron).

![Corrida de la carga completa](capturas/azure/31-ui-corrida-bootstrap.png)

**Una corrida de la carga completa:** cada tarea (extraer core, buró, cobranzas, pipeline, snapshot, vistas) con
su duración y dependencias.

![Corrida horaria](capturas/azure/32-ui-corrida-horaria.png)

**La corrida horaria:** la versión incremental que corre cada hora.

![Pipeline medallón](capturas/azure/33-ui-pipeline.png)

**El pipeline medallón en Lakeflow:** el grafo completo de izquierda a derecha (archivos → bronze → silver →
gold), 27 tablas, y abajo cada tabla con sus filas y sus *expectations* cumplidas ("3 met").

![Dashboard](capturas/azure/34-ui-dashboard.png)

**El dashboard "Cartera y mora":** mora oficial 9,2 % (era 5,8 % hace 4 meses), saldo de capital y en mora, y
los gráficos que explican por qué subió (la política v1 se deteriora mucho más rápido que la v2).

![Catálogo](capturas/azure/35-ui-catalogo.png)

**Unity Catalog:** el catálogo `andes_credito_dev` con sus esquemas bronze / silver / gold / ops, guardado en
nuestro propio storage de Azure.

![Linaje](capturas/azure/36-ui-linaje.png)

**Linaje:** de dónde viene cada tabla gold, calculado automáticamente por Unity Catalog.


---

## Paso 8 · Genie responde

![Genie](capturas/azure/24-genie-ambiguas.png)

Las preguntas ambiguas y lo que contestó Genie en Azure (texto completo en
[`docs/casos/genie_respuestas/azure/`](casos/genie_respuestas/azure/)). Algunos ejemplos reales:

| Pregunta | Lo que contestó Genie |
|---|---|
| "¿Cuál es la mora?" | 9,2 % al último cierre, con la definición oficial (saldo con más de 30 días de atraso) |
| "¿Los clientes nuevos son peores?" | **preguntó primero** qué significa "nuevos": ¿política v2 o préstamos con poca antigüedad? |
| "¿Cuál es la mora de cobranzas?" | 13,1 % (desde 1 día de atraso) contra 9,2 % oficial: 3,9 puntos de diferencia |
| "¿Las promesas de pago sirven?" | la relación es fuerte hasta 60 días de atraso y casi nula después |
| "¿Qué falló en las últimas 24 horas?" | detectó un **aviso real** de la corrida: una tasa alta de pagos duplicados |

![Resultados](capturas/azure/25-resultados.png)

### Genie en la interfaz

![Genie riesgo](capturas/azure/40-ui-genie.png)
![Genie riesgo 2](capturas/azure/41-ui-genie.png)
![Genie cobranzas](capturas/azure/42-ui-genie.png)
![Genie dataops](capturas/azure/43-ui-genie.png)

Los tres asistentes (Riesgo, Cobranzas, DataOps) respondiendo en la interfaz, con el SQL que generaron.

---

## Paso 9 · Borrar todo

Cuando terminás: **Actions → plataforma → Run workflow → `down`** (o `accion: down` en `infra/estado.yml`).

En orden: borra el catálogo y las credenciales de Unity Catalog (viven a nivel cuenta, no se borran solas), el
usuario de capturas, todo Azure con `terraform destroy` (incluido el storage del estado) y el proyecto de Neon.
Tarda unos 15 minutos y **no queda nada cobrando**.

Para volver a levantarlo: `up` otra vez. Los pasos 1-3 no se repiten.

---

## Problemas reales que aparecieron y cómo se resolvieron

Esta lista es parte del proyecto: muestra lo que pasa al desplegar en una nube real por primera vez.

| Problema | Causa | Solución |
|---|---|---|
| El script de Azure daba 404 | repositorio privado | pegar el script en la consola |
| Login de GitHub a Azure rechazado (`AADSTS700213`) | GitHub cambió el formato de identidad del repo | registrar el formato nuevo en la credencial federada |
| Neon no creaba el proyecto | Neon dejó de ofrecer regiones de Azure | región `aws-us-east-1` (Virginia, junto a `eastus2`) |
| App Service sin cuota (incluso el plan gratis) | suscripción nueva con cuota 0 | la API pasó a **Container Apps** con imagen Docker |
| `Did not find workspace with specified org ID` | cuenta de Databricks sin dueño | el Administrador Global entra una vez (paso 3) |
| Sin acceso a `system.lakeflow` | las tablas de sistema solo las habilita Databricks | se omiten con aviso; el resto funciona |
| Mail de avisos inválido | el valor por defecto era el ID de la identidad técnica | siempre una dirección válida |
| Event Hubs no aceptaba la conexión | el plan Basic no habla Kafka | plan **Standard** |
| DNI enmascarados en el extractor del buró | la identidad de los jobs no estaba en `pii_readers` | se agrega al grupo en el setup |
| Genie rechazaba el agente DataOps | incluía tablas de sistema sin acceso | se despliega solo con las tablas accesibles |
| Capturas en la pantalla de login | la pantalla "Continue with Microsoft Entra ID" | se corrigió el login automático |
| El robot escribía en campos ocultos del login | Microsoft deja copias invisibles de los campos de usuario y contraseña | ignorar los campos ocultos (`aria-hidden`, `moveOffScreen`) |
| Microsoft exigía verificación en dos pasos | el tenant tiene los *valores predeterminados de seguridad* | el robot registra una app de autenticación genérica (TOTP), guarda la clave en Key Vault y calcula los códigos |
| El usuario de capturas no veía el catálogo | faltaba el permiso `USE CATALOG` | se le da lectura sobre el catálogo en el setup |
