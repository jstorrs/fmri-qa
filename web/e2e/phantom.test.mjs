// dist/fmri-qa-phantom.html, opened from file://, simulates a session, and the QA page opens and analyzes the ZIP it saves.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, before, describe, test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { unzipSync } from 'fflate';
import { hooksSource, launch, selectedBrowsers } from '@mr-qa/web-kit/e2e/browsers.mjs';

const DIST = fileURLToPath(new URL('../dist/', import.meta.url));
const urlOf = (name) => pathToFileURL(DIST + name).href;
const BOOT_TIMEOUT_MS = 180_000;
/** Enough volumes for every analysis, and quick to simulate. */
const VOLUMES = 40;

for (const name of selectedBrowsers()) {
  describe(`${name}: FBIRN simulator`, () => {
    let browser;
    let page;
    let dir;
    let zip;

    const text = (id) => page.evaluate((id) => document.getElementById(id).textContent, id);
    const set = (id, value) =>
      page.evaluate(({ id, value }) => {
        const control = document.getElementById(id);
        control.value = value;
        control.dispatchEvent(new Event('input', { bubbles: true }));
        control.dispatchEvent(new Event('change', { bubbles: true }));
      }, { id, value });
    /** Click Simulate and wait until the result matches the settings. */
    const simulate = async () => {
      await page.click('#generate');
      await page.waitFor(
        () => (document.body.dataset.state === 'ready' && !document.getElementById('result').hidden && document.getElementById('stale').hidden)
          || document.getElementById('error').textContent !== '',
        undefined, 120_000,
      );
      assert.equal(await text('error'), '');
    };

    before(async () => {
      dir = fs.mkdtempSync(path.join(os.tmpdir(), 'fmri-phantom-'));
      browser = await launch(name);
      page = await browser.newPage();
      await page.addInitScript(hooksSource());
      await page.goto(urlOf('fmri-qa-phantom.html'));
      await page.waitFor(() => document.body.dataset.state !== 'booting', undefined, BOOT_TIMEOUT_MS);
    }, { timeout: BOOT_TIMEOUT_MS + 60_000 });
    after(async () => {
      await browser?.close();
      fs.rmSync(dir, { recursive: true, force: true });
    });

    test('opens ready on the healthy scanner, with no network and no CSP violation', async () => {
      const state = await page.evaluate(() => ({
        state: document.body.dataset.state,
        error: document.getElementById('error').textContent,
        preset: document.getElementById('preset').value,
        result: document.getElementById('result').hidden,
        diagnostics: window.__phantom.diagnostics(),
        violations: window.__cspViolations,
      }));
      assert.deepEqual(state, {
        state: 'ready', error: '', preset: 'healthy', result: true,
        diagnostics: { refused: [], violations: [] }, violations: [],
      });
      assert.deepEqual(page.pageErrors, []);
      assert.deepEqual(page.requests.filter((u) => !/^(file|data|blob):/.test(u)), []);
    });

    test('settings that do not fit together are explained', { timeout: 60_000 }, async () => {
      await set('setting-volumes', '4');
      await set('setting-spikes', '5');
      await page.click('#generate');
      await page.waitFor(() => document.getElementById('error').textContent !== '');
      assert.match(await text('error'), /at most the 4 volumes/);
    });

    test('a session is simulated, shown and saved with its ground truth', { timeout: 180_000 }, async () => {
      await set('setting-volumes', String(VOLUMES));
      await set('preset', 'healthy');
      await set('setting-ghost_pct', '5');
      await simulate();
      const shown = await page.evaluate(() => ({
        runs: [...document.querySelectorAll('#view-run option')].map((o) => o.textContent),
        slices: document.querySelectorAll('#strip button').length,
        width: document.getElementById('image').width,
        volumes: document.getElementById('view-volume').max,
        points: document.querySelector('#chart .line').getAttribute('points').split(' ').length,
        noSpikes: document.getElementById('spiked').hidden,
      }));
      assert.deepEqual(shown, { runs: ['77° run', '10° run'], slices: 30, width: 64, volumes: String(VOLUMES), points: VOLUMES - 2, noSpikes: true });

      await page.click('#download');
      await page.waitFor(() => window.__downloads.length > 0);
      const [download] = await page.evaluate(() => window.__downloads);
      assert.equal(download.name, 'simulated-fbirn_custom_seed0.zip');
      zip = path.join(dir, download.name);
      fs.writeFileSync(zip, Buffer.from(download.b64, 'base64'));
      const files = unzipSync(fs.readFileSync(zip));
      assert.deepEqual(Object.keys(files).sort(), [
        'fbirn_flip10.json', 'fbirn_flip10.nii.gz', 'fbirn_flip77.json', 'fbirn_flip77.nii.gz', 'ground-truth.json',
      ]);
      const truth = JSON.parse(Buffer.from(files['ground-truth.json']).toString());
      assert.equal(truth.settings.ghost_pct, 5);
      fs.writeFileSync(path.join(dir, 'ground-truth.json'), files['ground-truth.json']);
    });

    test('the volume control and the chart agree', async () => {
      await set('view-volume', '7');
      assert.match(await text('caption'), /volume 7 of 40/);
      assert.match(await text('chart-readout'), /^Volume 7: \d+\.\d\d %/);
      await set('view-volume', '1');
      assert.match(await text('chart-readout'), /^Volume 1: not plotted/);
    });

    test('saved settings load back', async () => {
      await set('preset', 'healthy');
      await page.setFiles('#load-file', [path.join(dir, 'ground-truth.json')]);
      await page.waitFor(() => document.getElementById('setting-ghost_pct').value === '5');
      assert.equal(await page.evaluate(() => document.getElementById('stale').hidden), true);
    });

    test('the volumes with a spike are listed', { timeout: 60_000 }, async () => {
      await set('setting-spikes', '2');
      await simulate();
      assert.match(await text('spiked'), /77° run: \d+, \d+\. 10° run: \d+, \d+\./);
    });

    test('the QA page opens the ZIP and measures what was simulated', { timeout: BOOT_TIMEOUT_MS + 240_000 }, async () => {
      const qa = await browser.newPage();
      await qa.addInitScript(hooksSource());
      await qa.goto(urlOf('fmri-qa.html'));
      await qa.waitFor(() => document.body.dataset.python !== 'booting', undefined, BOOT_TIMEOUT_MS);
      await qa.setFiles('#open-files', [zip]);
      await qa.waitFor(() => document.querySelectorAll('#tree tr.series').length === 2, undefined, 60_000);
      await qa.click('#select-all');
      await qa.waitFor(() => !document.getElementById('run').disabled, undefined, 10_000);
      await qa.click('#run');
      await qa.waitFor(() => document.querySelectorAll('#tree .result[data-status="done"], #tree .result[data-status="failed"]').length === 2, undefined, 180_000);
      const results = await qa.evaluate(() => [...document.querySelectorAll('#tree .result')].map((r) => [r.dataset.status, r.dataset.reason ?? '']));
      assert.deepEqual(results, [['done', ''], ['done', '']]);
      const measured = await qa.evaluate(() => [...document.querySelectorAll('#tree .report-link')].map((r) => Number(/SNR ([\d.]+)/.exec(r.textContent)[1])));
      const expected = JSON.parse(fs.readFileSync(path.join(dir, 'ground-truth.json'), 'utf8')).expected;
      for (const [i, run] of ['fbirn_flip77', 'fbirn_flip10'].entries()) {
        assert.ok(Math.abs(measured[i] / expected[run].snr - 1) < 0.1, `${run}: SNR ${measured[i]}, expected ${expected[run].snr}`);
      }
      assert.deepEqual(qa.pageErrors, []);
      await qa.close();
    });
  });
}
