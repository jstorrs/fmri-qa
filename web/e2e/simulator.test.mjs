// The page simulates a session with a known fault, analyzes it, and shows the readings against what was simulated.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, before, describe, test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { unzipSync } from 'fflate';
import { hooksSource, launch, selectedBrowsers } from '@mr-qa/web-kit/e2e/browsers.mjs';
import { showView } from './views.mjs';

const PAGE_URL = pathToFileURL(fileURLToPath(new URL('../dist/fmri-qa.html', import.meta.url))).href;
const BOOT_TIMEOUT_MS = 180_000;
/** Enough volumes for every analysis, and quick to simulate. */
const VOLUMES = 40;

for (const name of selectedBrowsers()) {
  describe(`${name}: simulator`, () => {
    let browser;
    let page;
    let dir;

    const text = (selector) => page.evaluate((s) => document.querySelector(s).textContent, selector);
    const set = (id, value) =>
      page.evaluate(({ id, value }) => {
        const control = document.getElementById(id);
        control.value = value;
        control.dispatchEvent(new Event('input', { bubbles: true }));
        control.dispatchEvent(new Event('change', { bubbles: true }));
      }, { id, value });
    /** Click Simulate and wait until the result matches the settings. */
    const simulate = async () => {
      await page.click('#simulate');
      await page.waitFor(() => !document.getElementById('analyze-simulated').disabled || document.querySelector('#simulator .error').textContent !== '', undefined, 120_000);
      assert.equal(await text('#simulator .error'), '');
    };

    before(async () => {
      dir = fs.mkdtempSync(path.join(os.tmpdir(), 'fmri-simulator-'));
      browser = await launch(name);
      page = await browser.newPage();
      await page.addInitScript(hooksSource());
      await page.goto(PAGE_URL);
    }, { timeout: BOOT_TIMEOUT_MS + 60_000 });
    after(async () => {
      await browser?.close();
      fs.rmSync(dir, { recursive: true, force: true });
    });

    test('a tile chosen while Python starts is simulated once it is ready', { timeout: BOOT_TIMEOUT_MS + 120_000 }, async () => {
      assert.equal(await page.evaluate(() => document.querySelectorAll('.fault-tiles button').length), 9);
      await page.click('.fault-tiles [data-preset="ghosting"]');
      await page.waitFor(() => !document.getElementById('analyze-simulated').disabled, undefined, BOOT_TIMEOUT_MS + 60_000);
      const shown = await page.evaluate(() => ({
        preset: document.getElementById('preset').value,
        brightness: document.getElementById('view-window').value,
        runs: [...document.querySelectorAll('#view-run option')].map((o) => o.textContent),
        slices: document.querySelectorAll('#simulator .strip button').length,
      }));
      assert.deepEqual(shown, { preset: 'ghosting', brightness: 'background', runs: ['77° run', '10° run'], slices: 30 });
    });

    test('settings that do not fit together are explained', { timeout: 60_000 }, async () => {
      await set('setting-volumes', '4');
      await set('setting-spikes', '5');
      await page.click('#simulate');
      await page.waitFor(() => document.querySelector('#simulator .error').textContent !== '');
      assert.match(await text('#simulator .error'), /at most the 4 volumes/);
    });

    test('the volume control, the image and the curve agree, and spikes are listed', { timeout: 120_000 }, async () => {
      await set('setting-volumes', String(VOLUMES));
      await set('setting-spikes', '2');
      await simulate();
      await set('view-volume', '7');
      assert.match(await text('#view-caption'), /volume 7 of 40/);
      assert.match(await text('#simulator .readout'), /^Volume 7: \d+\.\d\d %/);
      await set('view-volume', '1');
      assert.match(await text('#simulator .readout'), /^Volume 1 is not plotted/);
      assert.match(await text('#spiked'), /volumes \d+, \d+\./);
    });

    test('the ZIP holds NIfTI with sidecars and its settings, never DICOM', { timeout: 120_000 }, async () => {
      await set('preset', 'ghosting');
      await simulate();
      await page.click('#download-simulated');
      await page.waitFor(() => window.__downloads.length > 0);
      const [download] = await page.evaluate(() => window.__downloads);
      assert.equal(download.name, 'simulated-fbirn_ghosting_seed0.zip');
      const files = unzipSync(Buffer.from(download.b64, 'base64'));
      assert.deepEqual(Object.keys(files).sort(), [
        'fbirn_flip10.json', 'fbirn_flip10.nii.gz', 'fbirn_flip77.json', 'fbirn_flip77.nii.gz', 'ground-truth.json',
      ]);
      assert.equal(JSON.parse(Buffer.from(files['ground-truth.json']).toString()).settings.ghost_pct, 6);
      fs.writeFileSync(path.join(dir, 'ground-truth.json'), files['ground-truth.json']);
    });

    test('saved settings load back', async () => {
      await set('preset', 'healthy');
      assert.equal(await page.evaluate(() => document.querySelector('#simulator .stale').hidden), false);
      await page.setFiles('#load-settings-file', [path.join(dir, 'ground-truth.json')]);
      await page.waitFor(() => document.getElementById('preset').value === 'ghosting');
      assert.equal(await page.evaluate(() => document.querySelector('#simulator .stale').hidden), true);
    });

    test('the analysis measures what was simulated, and the page marks it as simulated', { timeout: 300_000 }, async () => {
      await page.click('#analyze-simulated');
      await page.waitFor(() => document.body.dataset.view === 'known', undefined, 240_000);
      await page.waitFor(() => document.querySelectorAll('#known [data-difference]').length === 8, undefined, 60_000);
      const known = await page.evaluate(() => ({
        heading: document.querySelector('#known h2').textContent,
        rows: [...document.querySelectorAll('#known [data-reading]')].map((tr) => [tr.dataset.reading, Number(tr.querySelector('[data-difference]').dataset.difference)]),
        simulated: !document.getElementById('simulated').hidden,
        warnings: document.getElementById('warnings').textContent,
      }));
      assert.equal(known.heading, 'Simulated: Ghosting');
      assert.deepEqual([known.simulated, known.warnings], [true, 'No analysis warnings']);
      // The low-flip run's instability is far below its noise, and 40 volumes measure little of it.
      for (const [reading, off] of known.rows.filter(([r]) => /snr|sfnr/.test(r))) assert.ok(Math.abs(off) <= 10, `${reading}: ${off} %`);
    });

    test('a reading opens its image, shapes and curve', { timeout: 60_000 }, async () => {
      await showView(page, 'inspect');
      await page.click('#inspect [data-measure="ghost"]');
      await page.waitFor(() => document.querySelector('#inspect .plot path') !== null);
      const shown = await page.evaluate(() => ({
        map: document.getElementById('map').value,
        runs: document.querySelectorAll('#inspect .rail button').length,
        pressed: [...document.querySelectorAll('#inspect [data-measure][aria-pressed="true"]')].map((b) => b.dataset.measure),
        labels: document.querySelector('#inspect .stage').textContent,
        curves: document.querySelectorAll('#inspect .plot path').length,
        ghost: Number.parseFloat(document.querySelector('#inspect [data-measure="ghost"] .mono').textContent),
      }));
      assert.deepEqual([shown.map, shown.runs, shown.pressed, shown.curves], ['ghost', 2, ['ghost'], 2]);
      assert.match(shown.labels, /phase-encode ghost/);
      assert.ok(shown.ghost > 5 && shown.ghost < 8, `ghost ${shown.ghost} %, 6 % simulated`);
    });

    test('the runs are compared, and their noise is split', { timeout: 120_000 }, async () => {
      await showView(page, 'compare');
      await page.waitFor(() => document.querySelector('#compare .split .thermal') !== null, undefined, 90_000);
      const [columns, cells, split] = await page.evaluate(() => [
        document.querySelectorAll('#compare thead button').length, document.querySelectorAll('#compare .cell').length, document.querySelector('#compare aside').textContent]);
      assert.deepEqual([columns, cells], [2, 18]);
      assert.match(split, /\d+ % instability/);
    });

    test('the report says that the images are not from a scanner', async () => {
      await showView(page, 'report');
      assert.match(await page.evaluate(() => document.getElementById('preview').srcdoc), /These images are not from a scanner/);
    });

    test('no network, no CSP violation and no error in all of it', async () => {
      assert.deepEqual(await page.evaluate(() => [window.__fmriqa.diagnostics(), window.__cspViolations]), [{ refused: [], violations: [] }, []]);
      assert.doesNotMatch(await text('#log-list'), /Unexpected error/);
      assert.deepEqual(page.pageErrors, []);
      assert.deepEqual(page.requests.filter((u) => !/^(file|data|blob):/.test(u)), []);
    });
  });
}
