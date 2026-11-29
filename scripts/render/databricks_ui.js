// Capturas de la INTERFAZ WEB de Azure Databricks con Playwright, logueado con el usuario temporal de Entra ID.
//   DBX_HOST=https://adb-....azuredatabricks.net CAP_USER=... CAP_PASS=... \
//   node scripts/render/databricks_ui.js targets.json docs/capturas/azure
// targets.json: [{ "name": "30-jobs", "path": "/jobs", "wait": 8000, "genie": "¿Cuál es la mora?" }, ...]
// La clave llega por variable de entorno (enmascarada en GitHub Actions) y nunca se escribe en disco.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const host = process.env.DBX_HOST.replace(/\/$/, '');
const [targetsFile, outDir] = process.argv.slice(2);
const targets = JSON.parse(fs.readFileSync(targetsFile, 'utf8'));
fs.mkdirSync(outDir, { recursive: true });

async function clickIf(page, selector, timeout = 4000) {
  try { await page.locator(selector).first().click({ timeout }); return true; } catch { return false; }
}

async function enLogin(page) {
  // Pantallas que NO son el workspace: la de Databricks ("Continue with Microsoft Entra ID") o las de Microsoft.
  const t = await page.content();
  return /Continue with Microsoft Entra ID|Sign in with Microsoft Entra ID|name="loginfmt"|name="passwd"|login\.microsoftonline/.test(t)
    || page.url().includes('login.microsoftonline');
}

async function login(page) {
  await page.goto(host + '/', { waitUntil: 'domcontentloaded', timeout: 120000 });
  for (let i = 0; i < 50; i++) {                      // máquina de estados del login
    await page.waitForTimeout(2500);
    if (await clickIf(page, 'button:has-text("Microsoft Entra ID"), a:has-text("Microsoft Entra ID")', 1500)) {
      continue;                                       // pantalla de login de Databricks
    }
    // Primero la contraseña: en la pantalla nueva de Microsoft el campo del mail sigue en el DOM.
    const REAL = ':not([aria-hidden=true]):not(.moveOffScreen):not([tabindex="-1"]):visible';
    const pass = page.locator('input[type=password]' + REAL);
    if (await pass.count()) {
      if (!process.env.CAP_PASS) throw new Error('CAP_PASS vacío: el usuario de capturas no tiene clave en este paso');
      console.log('login: pantalla de contraseña');
      try {
        await pass.first().click({ timeout: 5000 });
        await pass.first().fill('');
        await pass.first().pressSequentially(process.env.CAP_PASS, { delay: 30 });
        await page.keyboard.press('Enter');
      } catch (e) { console.log('login: no se pudo escribir la contraseña:', String(e).slice(0, 120)); }
      await page.waitForTimeout(4000);
      continue;
    }
    const mail = page.locator('input[name=loginfmt]' + REAL + ', input[type=email]' + REAL);
    if (await mail.count() && !(await mail.first().inputValue().catch(() => ''))) {
      console.log('login: pantalla de usuario');
      try {
        await mail.first().fill(process.env.CAP_USER, { timeout: 5000 });
        await page.keyboard.press('Enter');
      } catch (e) { console.log('login: no se pudo escribir el usuario:', String(e).slice(0, 120)); }
      continue;
    }
    const err = await page.locator('#passwordError, #usernameError, [role=alert]').first().textContent({ timeout: 300 }).catch(() => '');
    if (err) console.log('login: aviso de Microsoft:', err.trim().slice(0, 200));
    if (await clickIf(page, '#btnAskLater, a:has-text("Skip setup"), a:has-text("Ask later"), button:has-text("Ask later"), a:has-text("Skip for now")', 1000)) {
      continue;                                       // "Más información requerida" (MFA posponible)
    }
    if (await page.locator('#KmsiCheckboxField, #idBtn_Back').count()) {
      await clickIf(page, '#idBtn_Back, input[value=No]');   // "¿Mantener la sesión iniciada?"
      continue;
    }
    if (await clickIf(page, 'input[value=Accept], button:has-text("Accept")', 800)) {
      continue;                                       // consentimiento de la app
    }
    if (page.url().startsWith(host) && !(await enLogin(page))) {
      await page.waitForTimeout(4000);
      if (!(await enLogin(page))) return;            // adentro del workspace
    }
  }
  throw new Error('No se pudo completar el login; última URL: ' + page.url());
}

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 2, locale: 'es-AR' });
  const page = await ctx.newPage();
  try {
    await login(page);
  } catch (e) {
    await page.screenshot({ path: path.join(outDir, 'zz-login-debug.png') }).catch(() => {});
    console.log('LOGIN FALLÓ (ver zz-login-debug.png):', String(e).slice(0, 300));
    await browser.close();
    process.exit(1);
  }
  console.log('login ok');
  let ok = 0;
  for (const t of targets) {
    try {
      await page.goto(host + t.path, { waitUntil: 'domcontentloaded', timeout: 120000 });
      await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
      await page.waitForTimeout(t.wait || 8000);
      await clickIf(page, 'button:has-text("Got it"), button:has-text("Entendido"), button[aria-label=Close]', 1000);
      if (t.genie) {
        const box = page.locator('textarea').first();
        await box.click({ timeout: 30000 });
        await box.fill(t.genie);
        await page.keyboard.press('Enter');
        await page.waitForTimeout(t.genieWait || 90000);
        await clickIf(page, 'button:has-text("Show code"), button:has-text("Mostrar código")', 2000);
        await page.waitForTimeout(2000);
      }
      if (await enLogin(page)) throw new Error('la página pide login (sesión no válida)');
      const out = path.join(outDir, t.name + '.png');
      await page.screenshot({ path: out, fullPage: false });
      console.log('ok', out);
      ok++;
    } catch (e) {
      console.log('FALLÓ', t.name, String(e).slice(0, 200));
    }
  }
  await browser.close();
  if (!ok) process.exit(1);
})().catch(e => { console.error(String(e).slice(0, 500)); process.exit(1); });
