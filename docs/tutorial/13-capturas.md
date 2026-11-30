# 13 · Capturas automáticas

## Qué vas a construir

Un robot (Playwright + Chromium) que entra a la **interfaz web de Databricks** y al **portal de Azure** como un
usuario más y saca las capturas de este tutorial. Corre en el paso 10 del `up`.

## Por qué no es trivial

- Un *service principal* (la identidad de la CI) **no puede** iniciar sesión en interfaces web.
- Entonces el setup crea un **usuario temporal de Entra ID** (`capturas-andes@<dominio>`) con clave aleatoria
  guardada en Key Vault, lo agrega al workspace, le da lectura sobre el catálogo y **rol Lector** sobre el
  resource group (para el portal). Se borra con `down`.
- El tenant tiene los **valores predeterminados de seguridad**: Microsoft obliga a registrar un segundo factor.

## El login como máquina de estados

[`scripts/render/databricks_ui.js`](../../scripts/render/databricks_ui.js) no sigue una secuencia fija (Microsoft
cambia sus pantallas): en cada vuelta mira **qué pantalla hay** y actúa:

```javascript
for (let i = 0; i < 80; i++) {
  // ¿"Elegir una cuenta"? → clic en el usuario
  // ¿campo de contraseña VISIBLE? → escribirla (Microsoft deja copias ocultas de los campos:
  //    se ignoran los que tienen aria-hidden o la clase moveOffScreen)
  // ¿campo de usuario vacío? → escribirlo
  // ¿pide el código de la app? → calcular el TOTP y escribirlo
  // ¿registro del segundo factor? → elegir "otra aplicación de autenticación", leer la clave secreta, verificar
  // ¿"Mantener la sesión iniciada"? → No
  // ¿ya estoy en el destino? → listo
}
```

## El segundo factor sin celular (TOTP)

En vez de Microsoft Authenticator (push al celular), se elige **"Configurar una aplicación de autenticación
diferente"**: Microsoft muestra una **clave secreta** y el robot calcula los códigos de 6 dígitos igual que Google
Authenticator (RFC 6238: HMAC-SHA1 del número de ventana de 30 s):

```javascript
function totp(secretB32) {
  // base32 → bytes; contador = floor(ahora / 30); HMAC-SHA1; truncado dinámico → 6 dígitos
}
```

La clave se guarda en Key Vault (`capturas-totp`) para los próximos logins, y **se tapa** en cualquier captura de
diagnóstico. No se baja la seguridad del tenant: el usuario cumple la verificación en dos pasos como cualquiera.

## Qué tenés que ver

Todas las capturas `30-*` a `57-*` de [`docs/capturas/azure/`](../capturas/azure/) salen de este robot.

## Errores reales en el camino

| Síntoma | Causa | Solución |
|---|---|---|
| Captura de la pantalla de login | "Continue with Microsoft Entra ID" | el robot hace clic y sigue |
| "Escriba su contraseña" con el campo vacío | escribía en el campo de usuario oculto | ignorar campos ocultos |
| "Vamos a garantizar la seguridad de la cuenta" | verificación en dos pasos obligatoria | registrar una app TOTP |
| Catálogo: "no tiene USE CATALOG" | faltaba el permiso para el usuario | `GRANT ... ON CATALOG` en el setup |
| Genie con la pregunta escrita pero sin respuesta | Enter no enviaba | clic en el botón de enviar |

## Construilo vos, paso a paso

1. **Usuario temporal** (`databricks_azure.py demo_user`): Graph `POST /users` con clave aleatoria (guardada en Key Vault), alta en el workspace + grupo admins, `GRANT` de lectura sobre el catálogo y rol **Lector** sobre el resource group (con el id devuelto al crearlo y reintentos: Entra ID tarda en replicar).
2. **`scripts/plataforma/capturas.py`**: arma la lista de páginas (jobs, corridas, pipeline, dashboard publicado, catálogo, linaje, Genie con preguntas, portal de Azure) y llama al robot.
3. **`scripts/render/databricks_ui.js`** (Playwright): la máquina de estados del login (descripta arriba), la detección de "estoy en login" **por URL y campos visibles**, el cálculo TOTP con `crypto` de Node, y el guardado inmediato de la clave en Key Vault.
4. **Captura de diagnóstico** `zz-login-debug.png` si falla el login, con la clave TOTP tapada.
5. **Borrado**: `teardown` elimina el usuario de Entra ID en `down`.
   ✅ `accion: capturas` → aparecen `docs/capturas/azure/30-*.png` a `57-*.png` en un commit del bot.

## Para entrevistas

> "Las capturas son evidencia generada por la propia plataforma: un robot de Playwright entra con un usuario
> temporal que cumple la verificación en dos pasos con TOTP, y se borra al bajar todo."
