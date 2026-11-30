# Publicar el proyecto limpio en otra cuenta de GitHub (paso a paso)

Objetivo: tener el proyecto en un repo **nuevo y público**, sin el historial de pruebas y sin archivos personales,
listo para que lo vea un reclutador o un entrevistador.

> Por qué un ZIP y no un *fork*: el ZIP trae **solo los archivos de la última versión**, sin el historial de
> commits. Así no viajan los cientos de commits de prueba, ni capturas de diagnóstico viejas (algunas tenían datos
> del usuario temporal de capturas), ni los mensajes de commit automáticos. El repo nuevo empieza con un solo
> commit limpio.

---

## Paso 1 · Descargar el ZIP

1. Entrá a **https://github.com/MauricioGarcia98/Andes-credito**.
2. Arriba a la izquierda, en el selector de ramas, elegí **`main`**.
3. Botón verde **Code** → **Download ZIP**.
4. Descomprimilo (clic derecho → *Extraer todo* en Windows). Te queda una carpeta `Andes-credito-main`.
   Renombrala a `andes-credito`.

El ZIP **no** incluye: `.git` (historial), `.env`, `data/`, `.venv/`, `node_modules/`, `dist/` ni nada de lo que está
en `.gitignore`. Bien: nada de eso tiene que publicarse.

---

## Paso 2 · Qué borrar antes de publicar

Abrí la carpeta con el explorador de archivos (o con VS Code) y borrá:

| Archivo | Por qué no mostrarlo |
|---|---|
| `docs/linkedin.md` | son tus borradores de posts; el post se publica en LinkedIn, no en el repo |
| `docs/proximo-proyecto.md` | es tu plan del próximo proyecto (guardalo en tu PC o en un repo privado) |
| `docs/entrevista.md` y `docs/entrevista-100-preguntas.md` | tu preparación de entrevista: si quedan públicas, el entrevistador ve tus respuestas armadas. **Guardalas en tu PC** antes de borrarlas |
| `Paso a paso.md` (en la raíz) | versión vieja de la guía, reemplazada por `docs/tutorial/15-levantar-desde-cero.md` |
| `scripts/plataforma/free_edition_down.py` | resto de una versión anterior (Databricks Free Edition) que ya no se usa |
| cualquier `docs/capturas/**/zz-*.png` | capturas de diagnóstico (si quedó alguna) |

**Dejá todo lo demás.** Lo que más valor tiene para quien mira el repo:

| Qué | Por qué dejarlo |
|---|---|
| `README.md` | es la portada: problema, capturas reales, arquitectura, resultados |
| `docs/tutorial/` | demuestra que entendés cada pieza (no solo que la copiaste) |
| `docs/decisiones-tecnicas.md` | es lo que más se pregunta en una entrevista: por qué, alternativas, trade-offs, 10x |
| `docs/capturas/` | prueba de que corrió de verdad |
| `docs/casos/`, `docs/postmortems/`, `docs/runbooks/`, `docs/contratos-de-datos/` | muestran criterio de negocio y de operación |
| `docs/arquitectura/` | los diagramas (y los `.excalidraw` editables) |
| todo el código, `tests/`, `infra/`, `.github/` | es el proyecto |

---

## Paso 3 · Arreglar los enlaces a lo que borraste

Abrí `README.md` con un editor de texto (VS Code o el Bloc de notas) y:

1. Buscá la fila de la tabla de arriba que dice **`🎤 Entrevista`** y borrá esa columna: en la primera fila de la
   tabla dejá solo `| 📘 Aprender | 🧠 Entender | 🚀 Correrlo |` y en las filas de abajo borrá la última celda
   (la que tiene `120 preguntas de entrevista`, `Guía de entrevista` y `Postmortems · Runbooks`). Si querés
   conservar postmortems y runbooks, pasalos a la columna "🧠 Entender".
2. En `docs/decisiones-tecnicas.md` y `docs/tutorial/14-costos-y-cierre.md`, buscá `entrevista-100-preguntas.md`
   y borrá esa línea.

Para encontrar enlaces rotos: en VS Code, **Ctrl+Shift+F** y buscá `entrevista`, `linkedin`, `proximo-proyecto` y
`Paso a paso`. Solo deberían quedar los títulos "Para entrevistas" de los capítulos del tutorial (son secciones, no
enlaces: dejalos).

---

## Paso 4 · Revisar que no quede nada personal

En VS Code, **Ctrl+Shift+F** y buscá, uno por uno:

| Buscar | Qué tiene que pasar |
|---|---|
| `nahu98` | **0 resultados** (era tu dominio de Azure; ya se sacó del código y de las capturas) |
| `@gmail` | solo mails falsos del simulador en `generators/model.py` (`@gmail.com` de clientes inventados): está bien |
| `onmicrosoft.com` | solo textos de ejemplo como `tu-dominio.onmicrosoft.com` |
| `napi_`, `dapi`, `SharedAccessKey=`, `password=` | **0 resultados** (claves de Neon, Databricks, Event Hubs). La CI ya verifica esto, pero revisalo |

Tu nombre y tu usuario de GitHub en el `README.md` están **a propósito** (es tu portfolio). Si en la cuenta nueva
usás otro usuario, cambiá `MauricioGarcia98` por el nuevo en `README.md` y en `docs/tutorial/15-levantar-desde-cero.md`.

Sobre las capturas: los IDs de suscripción y de *tenant* de Azure se taparon en las imágenes generadas. En las
capturas del portal de Azure (`docs/capturas/azure/5*.png`) puede verse el ID de la suscripción: Microsoft no lo
considera secreto (no da acceso a nada), y igual vas a borrar todo con `down`. Si preferís taparlo, abrí la imagen
con Paint y pintá encima.

---

## Paso 5 · Crear el repo nuevo

1. Entrá a GitHub con la **cuenta nueva** → **+** (arriba a la derecha) → **New repository**.
2. Nombre: `andes-credito` (o el que quieras). Descripción (sugerida):
   *"Plataforma de datos de una fintech en Azure + Databricks: ingesta, lakehouse medallón, mora gobernada,
   Genie, Terraform y CI/CD sin secretos."*
3. **Public**.
4. **No** marques "Add a README", ni `.gitignore`, ni licencia (ya vienen en la carpeta). → **Create repository**.

---

## Paso 6 · Subir los archivos

El proyecto tiene más de 300 archivos: la subida por la web de GitHub (arrastrar archivos) tiene límite de 100, así
que usá una de estas dos opciones.

### Opción A · GitHub Desktop (la más fácil, sin comandos)

1. Instalá [GitHub Desktop](https://desktop.github.com) e iniciá sesión con la **cuenta nueva**.
2. **File** → **Add local repository** → elegí la carpeta `andes-credito`. Te va a decir que no es un repositorio
   de git → clic en **create a repository** → **Create repository**.
3. A la izquierda vas a ver todos los archivos. Abajo, en *Summary*, escribí `AndesCrédito: plataforma de datos
   de una fintech` → **Commit to main**.
4. Arriba, **Publish repository** → destildá *Keep this code private* → elegí la cuenta nueva → **Publish**.

### Opción B · con comandos (Git Bash o terminal)

```bash
cd andes-credito
git init -b main
git add -A
git commit -m "AndesCrédito: plataforma de datos de una fintech"
git remote add origin https://github.com/CUENTA_NUEVA/andes-credito.git
git push -u origin main
```

---

## Paso 7 · Dejarlo presentable

1. En el repo nuevo, a la derecha de "About" → ⚙️ → agregá **Topics**: `databricks`, `azure`, `terraform`,
   `data-engineering`, `lakehouse`, `fintech`, `genie`, `github-actions`.
2. **Settings** → **General** → *Social preview* → subí `docs/capturas/azure/34-ui-dashboard.png` (es la imagen
   que aparece cuando compartís el link en LinkedIn).
3. En tu perfil de GitHub → **Customize your pins** → fijá el repo.
4. Verificá que el README se vea bien: las capturas cargan y los enlaces del encabezado funcionan.
5. Pestaña **Actions**: el `ci` corre solo con el primer push y tiene que quedar en verde (lint, tests, Terraform).
   El workflow `plataforma` **no** hace nada hasta que configures Azure (avisa "la plataforma no está configurada
   todavía"): está bien así.

---

## Paso 8 · (Opcional) Volver a correrlo desde el repo nuevo

La identidad de Azure está atada al repo viejo. Para usar `up`/`down` desde el nuevo, seguí
[tutorial · 15](tutorial/15-levantar-desde-cero.md) partes **C** y **D** con el nombre del repo nuevo
(`bash bootstrap.sh CUENTA_NUEVA/andes-credito`): agrega la credencial para el repo nuevo. La cuenta de Databricks
ya está activada, eso no se repite.

---

## Checklist final

- [ ] Repo nuevo público con **un solo commit**.
- [ ] Sin `docs/linkedin.md`, `docs/proximo-proyecto.md`, `docs/entrevista*.md` ni `Paso a paso.md` (guardados en tu PC).
- [ ] Búsqueda de `nahu98` y de claves (`napi_`, `dapi`, `SharedAccessKey=`) en 0.
- [ ] README sin enlaces rotos y con las capturas visibles.
- [ ] CI en verde.
- [ ] Topics, imagen de *social preview* y repo fijado en tu perfil.
- [ ] En Azure no queda nada prendido (portal → Grupos de recursos vacío) y el costo final anotado para el post.
