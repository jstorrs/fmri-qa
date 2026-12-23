// dist/fmri-qa.html runs selected series through dcm2niix WASM, names them with Python's names_json and analyzes each
// with analyze_json, and the stems, records and failures equal a native run's (test/fixtures/expected.json, written by
// scripts/web_expected.py). The report shows in an inert sandboxed iframe, and every file downloads under its QA name. A
// row's Zip and "Download ZIP" hold the single downloads' bytes, through the save picker where the browser has one (a
// fake, web-kit's e2e/init-hooks.js) and through a Blob elsewhere. The exported ZIP opens again with its results, and an image
// opened as NIfTI gives the same record as its DICOM. Nothing in the whole flow is blocked, refused or fetched, as far
// as the page and the Pyodide worker can see: a CSP violation inside the srcdoc preview is not observed.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, before, describe, test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { unzipSync } from 'fflate';
import { hooksSource, launch, selectedBrowsers } from '@mr-qa/web-kit/e2e/browsers.mjs';

const WEB = fileURLToPath(new URL('../', import.meta.url));
const ROOT = path.resolve(WEB, '..');
const PAGE_URL = pathToFileURL(`${WEB}dist/fmri-qa.html`).href;
const EXPECTED = JSON.parse(fs.readFileSync(`${WEB}test/fixtures/expected.json`, 'utf8'));
const CONTRACT = JSON.parse(fs.readFileSync(`${WEB}src/generated/contract.json`, 'utf8'));
const QA = 'packages/fmri-qa-io/tests/fixtures/dicom-qa';
const SHORT = 'packages/fmri-qa-io/tests/fixtures/dicom';
/** The boot takes ~50-60 s (web/README.md); a run waits for it, then analyzes (~15 s a series). */
const BOOT_TIMEOUT_MS = 180_000;
const RTOL = 1e-9;

const files = (dir) =>
  fs
    .readdirSync(`${ROOT}/${dir}`, { recursive: true, withFileTypes: true })
    .filter((e) => e.isFile())
    .map((e) => path.join(e.parentPath, e.name))
    .sort();

/** `actual` equals `expected` with numbers within RTOL; everything else, null included, exactly. */
const assertClose = (actual, expected, where = 'record') => {
  if (typeof expected === 'number') {
    assert.equal(typeof actual, 'number', `${where}: ${JSON.stringify(actual)}, expected ${expected}`);
    const ok = actual === expected || Math.abs(actual - expected) <= RTOL * Math.abs(expected);
    assert.ok(ok, `${where}: ${actual}, expected ${expected} (relative difference ${Math.abs(actual - expected) / Math.abs(expected)})`);
  } else if (Array.isArray(expected)) {
    assert.ok(Array.isArray(actual) && actual.length === expected.length, `${where}: ${JSON.stringify(actual)}`);
    expected.forEach((e, i) => assertClose(actual[i], e, `${where}[${i}]`));
  } else if (expected !== null && typeof expected === 'object') {
    assert.ok(actual !== null && typeof actual === 'object' && !Array.isArray(actual), `${where}: ${JSON.stringify(actual)}`);
    assert.deepEqual(Object.keys(actual).sort(), Object.keys(expected).sort(), `${where}: keys`);
    for (const k of Object.keys(expected)) assertClose(actual[k], expected[k], `${where}.${k}`);
  } else assert.strictEqual(actual, expected, where);
};
const escapeHtml = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
/**
 * Every entry name in the central directory, in order, read from the end-of-central-directory record. An object keyed
 * by name (fflate's) would fold two entries of one name into one; this list does not.
 */
const centralNames = (zip) => {
  const eocd = zip.lastIndexOf(Buffer.from([0x50, 0x4b, 0x05, 0x06]));
  assert.ok(eocd >= 0, 'no end-of-central-directory record');
  const [count, offset] = [zip.readUInt16LE(eocd + 10), zip.readUInt32LE(eocd + 16)];
  assert.ok(count !== 0xffff && offset !== 0xffffffff, 'a ZIP64 archive: not expected at this size');
  const names = [];
  for (let at = offset, i = 0; i < count; i++) {
    assert.equal(zip.readUInt32LE(at), 0x02014b50, `central record ${i}`);
    const [name, extra, comment] = [zip.readUInt16LE(at + 28), zip.readUInt16LE(at + 30), zip.readUInt16LE(at + 32)];
    names.push(zip.toString('utf8', at + 46, at + 46 + name));
    at += 46 + name + extra + comment;
  }
  return names;
};
/** A captured ZIP's entries, name to bytes, in archive order; its entry names must be unique. */
const unzip = (zip) => {
  const names = centralNames(zip);
  assert.equal(new Set(names).size, names.length, `duplicate entry names: ${names}`);
  const entries = Object.fromEntries(Object.entries(unzipSync(new Uint8Array(zip))).map(([n, b]) => [n, Buffer.from(b)]));
  assert.deepEqual(Object.keys(entries), names);
  return entries;
};
/** The entries of a result's folder: its files and, when done, its report and record. */
const folder = (want, done) => [...want.files, ...(done ? [`${want.stem}.html`, `${want.stem}.qa.json`] : [])].map((f) => `${want.stem}/${f}`);

for (const name of selectedBrowsers()) {
  describe(name, () => {
    let browser;
    let page;

    before(async () => {
      browser = await launch(name);
      page = await browser.newPage();
      await page.addInitScript(hooksSource({ fakePicker: true }));
      await page.goto(PAGE_URL);
    });
    after(() => browser?.close());

    /** Open `paths` and wait until the page holds `count` images or DICOM files. */
    const open = async (paths, count) => {
      await page.setFiles('#open-files', paths);
      await page.waitFor(
        (n) => document.body.dataset.state === 'ready' && document.getElementById('counts').dataset.countInstances === String(n),
        count,
        60_000,
      );
    };
    /** The outputs shown under the series, with their folded files opened so that a click can reach them. */
    const results = () =>
      page.evaluate(() => {
        for (const details of document.querySelectorAll('#tree .outputs:not([hidden])')) details.open = true;
        return [...document.querySelectorAll('#tree .result')].map((el) => ({
          ...el.dataset,
          warnings: [...el.querySelectorAll('.notes li')].map((li) => li.textContent),
          actions: [...el.querySelectorAll('button[data-action]')].map((b) => b.dataset.action),
          text: el.textContent,
        }));
      });
    /** Process every series of the open set and wait for the run to end. */
    const processAll = async () => {
      // A click is aimed at where the button is, and the startup notes above can move it. Once booted the page holds still.
      await page.waitFor(() => document.body.dataset.python !== 'booting', undefined, BOOT_TIMEOUT_MS);
      await page.click('#select-all');
      await page.waitFor(() => !document.getElementById('run').disabled, undefined, 10_000);
      await page.click('#run');
      // The stage is filled in as the click lands, so a missed click fails here rather than as an empty table.
      await page.waitFor(() => document.querySelectorAll('#tree .stage[data-job]').length > 0, undefined, 10_000);
      await page.waitFor(() => document.body.dataset.state === 'ready', undefined, BOOT_TIMEOUT_MS + 120_000);
      return results();
    };
    const runStudy = async (dir, instances) => {
      await open(files(dir), instances);
      return processAll();
    };
    const button = (stem, action) => `#tree .result[data-stem="${stem}"] button[data-action="${action}"]`;
    /** Click each download of the output `stem`; the saved files by name. */
    const downloads = async (stem, actions) => {
      const saved = {};
      for (const action of actions) {
        const before = await page.evaluate(() => window.__downloads.length);
        await page.click(button(stem, action));
        await page.waitFor((n) => window.__downloads.length > n, before, 10_000);
        const d = await page.evaluate(() => window.__downloads.at(-1));
        assert.equal(d.error, undefined, `${action}: ${d.error}`);
        saved[d.name] = Buffer.from(d.b64, 'base64');
      }
      return saved;
    };
    /** Click `selector` for a ZIP and wait until it is written and the page is free again; the capture. */
    const zipDownload = async (selector) => {
      const before = await page.evaluate(() => window.__downloads.length);
      await page.click(selector);
      await page.waitFor((n) => window.__downloads.length > n && document.body.dataset.state === 'ready', before, 60_000);
      const d = await page.evaluate(() => window.__downloads.at(-1));
      assert.equal(d.error, undefined, `${selector}: ${d.error}`);
      // Chrome must stream through the (fake) save picker, so that path cannot fall back to the Blob unseen.
      const picker = name === 'chrome' || (await page.evaluate(() => typeof window.showSaveFilePicker === 'function'));
      assert.equal(d.via, picker ? 'picker' : 'anchor', 'the save picker where there is one, else a Blob');
      const bytes = Buffer.from(d.b64, 'base64');
      return { name: d.name, bytes, entries: unzip(bytes) };
    };
    /** Download the selection with every kind of file. */
    const exportAll = async () => {
      await page.waitFor(() => document.getElementById('download-all').getAttribute('aria-disabled') === 'false', undefined, 10_000);
      const z = await zipDownload('#download-all');
      assert.match(z.name, /^fMRI-QA_.*2026-09-09\.zip$/);
      return z;
    };
    /** The export's entries without the DICOM files, which are counted apart. */
    const exported = (expected, done) =>
      ['fmri-qa-session.json', ...(done ? ['reports/index.html'] : []), ...expected.flatMap((e) => [
        ...e.files.map((f) => `NIfTI/${f}`), ...(done ? [`reports/${e.stem}.html`, `results/${e.stem}.qa.json`] : []),
      ])].sort();
    const withoutDicom = (entries) => Object.keys(entries).filter((n) => !n.startsWith('DICOM/')).sort();
    let scratch;
    before(() => { scratch = fs.mkdtempSync(path.join(os.tmpdir(), 'fmriqa-run-')); });
    after(() => fs.rmSync(scratch, { recursive: true, force: true }));
    const [want] = EXPECTED[QA];
    let study; // what the first test saved, for the two that open it again

    test('the QA study gives the native stem and record, an inert preview and every download', { timeout: BOOT_TIMEOUT_MS + 180_000 }, async () => {
      const t0 = Date.now();
      const rows = await runStudy(QA, 36);
      console.log(`${name}: the QA run took ${Date.now() - t0} ms, the Python boot included`);
      assert.deepEqual(rows.map((r) => [r.stem, r.status]), [[want.stem, 'done']], JSON.stringify(rows));
      const [row] = rows;
      assert.deepEqual(row.warnings, want.warnings);
      assert.deepEqual(row.actions, ['preview', 'view-nifti', 'nifti', 'sidecar', 'html', 'record', 'zip']);
      const series = await page.evaluate(() => document.querySelector('#tree tr.series').textContent);
      assert.match(series, /2000\.0/, 'the TR column');
      assert.match(series, new RegExp(`SNR ${want.record.snr.toFixed(1)} · SFNR ${want.record.sfnr.toFixed(1)}`));

      const saved = await downloads(want.stem, ['nifti', 'sidecar', 'html', 'record']);
      assert.deepEqual(Object.keys(saved).sort(), [...want.files, `${want.stem}.html`, `${want.stem}.qa.json`].sort());

      // The one-scan document `fmri-qa --json` prints, in Python's own text: a whole float keeps its ".0".
      const documentText = saved[`${want.stem}.qa.json`].toString('utf8');
      const document = JSON.parse(documentText);
      assert.equal(document.schema_version, CONTRACT.json_schema_version);
      assert.deepEqual(document.requested, [`${want.stem}.nii.gz`]);
      assert.equal(document.scans.length, 1);
      assertClose(document.scans[0], want.record, 'scans[0]');
      assert.deepEqual(document.errors, []);
      assert.match(documentText, /\n {6}"tr": 2\.0,\n/);
      assert.ok(documentText.endsWith('}\n'));

      const html = saved[`${want.stem}.html`].toString('utf8');
      assert.match(html, /^<!DOCTYPE html>/i);
      assert.equal(html.match(/<title>([^<]*)<\/title>/)?.[1], `${escapeHtml(want.stem)} · fMRI QA`, 'the page title is the stem');
      assert.equal(html.match(/<script>/g)?.length, 1, 'the review script is the only one');

      await page.click(button(want.stem, 'preview'));
      const frame = await page.evaluate(() => {
        const f = document.getElementById('preview');
        return { hidden: f.hidden, sandbox: f.getAttribute('sandbox'), tokens: f.sandbox.length, stem: f.dataset.stem, srcdoc: f.srcdoc.length };
      });
      assert.deepEqual(frame, { hidden: false, sandbox: '', tokens: 0, stem: want.stem, srcdoc: html.length });

      // The row's ZIP: its folder, with the single downloads' bytes.
      const one = await zipDownload(button(want.stem, 'zip'));
      assert.equal(one.name, `${want.stem}.zip`);
      assert.deepEqual(Object.keys(one.entries).sort(), folder(want, true).sort());
      for (const [n, bytes] of Object.entries(saved)) assert.ok(one.entries[`${want.stem}/${n}`].equals(bytes), `${want.stem}.zip: ${n}`);

      // The selection's ZIP: the originals, every file above, the report index and what reopening needs.
      const all = await exportAll();
      assert.deepEqual(withoutDicom(all.entries), exported([want], true));
      const originals = Object.entries(all.entries).filter(([n]) => n.startsWith('DICOM/')).map(([, b]) => b.toString('base64')).sort();
      assert.deepEqual(originals, files(QA).map((f) => fs.readFileSync(f).toString('base64')).sort());
      for (const [n, bytes] of Object.entries(saved)) {
        const dir = n.endsWith('.html') ? 'reports' : n.endsWith('.qa.json') ? 'results' : 'NIfTI';
        assert.ok(all.entries[`${dir}/${n}`].equals(bytes), `export: ${n}`);
      }
      const index = all.entries['reports/index.html'].toString('utf8');
      assert.ok(index.includes(`<a href="${want.stem}.html">`), 'the index links the report');
      assert.ok(index.includes(`<td>${want.record.snr.toFixed(1)}</td>`), 'the index holds the SNR');
      study = { zip: all, saved };
    });

    test('Process leaves finished series alone, and Reprocess all runs them again', { timeout: 120_000 }, async () => {
      await page.click('#run');
      assert.match(await page.evaluate(() => document.getElementById('outcome').textContent), /already processed/);
      await page.click('#reprocess');
      await page.waitFor(() => document.body.dataset.state === 'working', undefined, 10_000);
      await page.waitFor(() => document.body.dataset.state === 'ready', undefined, 120_000);
      assert.deepEqual((await results()).map((r) => [r.stem, r.status]), [[want.stem, 'done']]);
    });

    test('the exported ZIP opens again with its report and record', { timeout: 60_000 }, async () => {
      assert.ok(study, 'the first test saved no export');
      const file = path.join(scratch, study.zip.name);
      fs.writeFileSync(file, study.zip.bytes);
      await open([file], 36);
      await page.waitFor(() => document.querySelectorAll('#tree .result').length > 0, undefined, 10_000);
      const [row] = await results();
      assert.deepEqual([row.stem, row.status], [want.stem, 'done']);
      const again = await downloads(want.stem, ['nifti', 'sidecar', 'html', 'record']);
      for (const [n, bytes] of Object.entries(study.saved)) assert.ok(again[n].equals(bytes), `reopened ${n}`);
    });

    test('the same image opened as NIfTI gives the same record', { timeout: 120_000 }, async () => {
      assert.ok(study, 'the first test saved no image');
      const paths = want.files.map((f) => path.join(scratch, f));
      for (const p of paths) fs.writeFileSync(p, study.saved[path.basename(p)]);
      await open(paths, 1);
      const [row] = await processAll();
      assert.deepEqual([row.stem, row.status, row.dcm2niixFiles], [want.stem, 'done', '[]']);
      const saved = await downloads(want.stem, ['record']);
      assertClose(JSON.parse(saved[`${want.stem}.qa.json`]).scans[0], want.record, 'scans[0]');
    });

    test('the viewer opens an image over the page and closes', { timeout: 60_000 }, async () => {
      await page.click('#tree .result button[data-action="view-nifti"]');
      await page.waitFor(() => {
        const dialog = document.activeElement?.shadowRoot?.querySelector('dialog.viewer[open]');
        return dialog && (!dialog.querySelector('.viewer-tools').hidden || dialog.querySelector('[role=status]').textContent.startsWith('Unable to display image'));
      }, undefined, 20_000);
      const viewer = await page.evaluate(() => {
        const dialog = document.activeElement.shadowRoot.querySelector('dialog.viewer[open]');
        const [title, status] = ['#viewer-title', '[role=status]'].map((selector) => dialog.querySelector(selector).textContent);
        dialog.querySelector('#close-viewer').click();
        return { title, status, closed: !dialog.isConnected };
      });
      assert.ok(viewer.closed, 'Close removes the viewer');
      assert.ok(viewer.title.startsWith(`${want.stem}.nii.gz`), viewer.title);
      // Headless Firefox can lack WebGL2. Chrome must render with SwiftShader.
      if (name === 'chrome' || (await page.evaluate(() => !!document.createElement('canvas').getContext('webgl2')))) {
        assert.match(viewer.status, /Voxel.*Intensity/);
      }
    });

    test('the two-volume study: both series fail with the native frame-count reason, and their files download', { timeout: 180_000 }, async () => {
      const rows = await runStudy(SHORT, 8);
      const expected = EXPECTED[SHORT];
      assert.deepEqual(rows.map((r) => r.stem).sort(), expected.map((e) => e.stem).sort(), JSON.stringify(rows));
      for (const want of expected) {
        const row = rows.find((r) => r.stem === want.stem);
        assert.deepEqual([row.status, row.stage, row.reason], ['failed', want.stage, want.reason], row.text);
        assert.match(want.reason, /frame count 2/);
        assert.deepEqual(row.warnings, want.warnings);
        assert.deepEqual(row.actions, ['view-nifti', 'nifti', 'sidecar', 'zip'], 'no preview, report or record for a failure');
        const saved = await downloads(want.stem, ['nifti', 'sidecar']);
        assert.deepEqual(Object.keys(saved).sort(), want.files);

        const one = await zipDownload(button(want.stem, 'zip'));
        assert.equal(one.name, `${want.stem}.zip`);
        assert.deepEqual(Object.keys(one.entries).sort(), folder(want, false).sort());
        for (const [n, bytes] of Object.entries(saved)) assert.ok(one.entries[`${want.stem}/${n}`].equals(bytes), `${want.stem}.zip: ${n}`);
      }
      const all = await exportAll();
      assert.deepEqual(withoutDicom(all.entries), exported(expected, false));

      const file = path.join(scratch, 'failed.zip');
      fs.writeFileSync(file, all.bytes);
      await open([file], 8);
      await page.waitFor((n) => document.querySelectorAll('#tree .result').length === n, expected.length, 10_000);
      const reopened = await results();
      for (const want of expected) {
        const row = reopened.find((r) => r.stem === want.stem);
        assert.deepEqual([row?.status, row?.stage, row?.reason], ['failed', want.stage, want.reason], 'the reason survives the export');
        assert.deepEqual(row.warnings, want.warnings);
      }
    });

    test('nothing was blocked, refused or fetched during the whole flow', async () => {
      const state = await page.evaluate(() => ({
        python: document.body.dataset.python,
        diagnostics: window.__fmriqa.diagnostics(),
        pageViolations: window.__cspViolations,
      }));
      assert.equal(state.python, 'ready');
      assert.deepEqual(state.diagnostics.refused, [], 'the fetch shim refused requests');
      assert.deepEqual(state.diagnostics.violations, [], 'CSP violations in the Pyodide worker');
      assert.deepEqual(state.pageViolations, [], 'CSP violations in the page');
      assert.deepEqual(page.pageErrors, []);
      if (name !== 'firefox') assert.ok(page.requests.includes(PAGE_URL), `page request not captured: ${page.requests}`);
      assert.deepEqual(page.requests.filter((u) => !/^(file|data|blob):/.test(u)), []);
    });
  });
}
