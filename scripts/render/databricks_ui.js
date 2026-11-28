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

async function login(page) {
  await page.goto(host + '/', { waitUntil: 'domcontentloaded', timeout: 120000 });
  for (let i = 0; i < 40; i++) {                       // máquina de estados del login de Entra ID
    const url = page.url();
    if (url.startsWith(host) && !url.includes('login')) {
      await page.waitForTimeout(3000);
      if (!(await page.locator('input[name=loginfmt]').count())) return;
    }
    if (await page.locator('input[name=loginfmt]:visible').count()) {
      await page.fill('input[name=loginfmt]', process.env.CAP_USER);
      await clickIf(page, 'input[type=submit]');
    } else if (await page.locator('input[name=passwd]:visible').count()) {
      await page.fill('input[name=passwd]', process.env.CAP_PASS);
      await clickIf(page, 'input[type=submit]');
    } else if (await clickIf(page, '#btnAskLater, a:has-text("Skip setup"), a:has-text("Ask later"), button:has-text("Ask later")', 1500)) {
      // "Más información requerida": se puede posponer 14 días con los security defaults
    } else if (await page.locator('#KmsiCheckboxField, text=Stay signed in').count()) {
      await clickIf(page, '#idBtn_Back, input[value=No]');
    } else if (await clickIf(page, 'button:has-text("Accept"), input[value=Accept]', 1000)) {
      // consentimiento de la app de Databricks
    } else if (await clickIf(page, 'a:has-text("Microsoft Entra ID"), button:has-text("Microsoft Entra ID"), button:has-text("Sign in with")', 1000)) {
      // pantalla de login de Databricks (elige proveedor)
    }
    await page.waitForTimeout(2500);
  }
  throw new Error('No se pudo completar el login en ' + page.url());
}

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 2, locale: 'es-AR' });
  const page = await ctx.newPage();
  await login(page);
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
