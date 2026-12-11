import assert from 'node:assert/strict';
import { mkdtemp, mkdir, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, before, test } from 'node:test';
import { chromium } from 'playwright-core';

import { checkWriting } from './check.mjs';

const manifest = { pages: [{ kind: 'article', path: 'writing/example.html' }] };
const viewport = '<meta name="viewport" content="width=device-width, initial-scale=1">';
let browser;

before(async () => {
  browser = await chromium.launch({ channel: 'chrome', executablePath: process.env.CHROME_BIN });
});
after(async () => browser?.close());

async function fixture(t, { linked = true, article = true, style = '' } = {}) {
  const dist = await mkdtemp(join(tmpdir(), 'writing-browser-test-'));
  t.after(() => rm(dist, { recursive: true }));
  await writeFile(join(dist, 'writing.html'), viewport + (linked
    ? '<a class="post-teaser" href="writing/example.html">Example</a>'
    : '<a class="post-teaser" href="writing/other.html">Other</a>'));
  if (article) {
    await mkdir(join(dist, 'writing'));
    await writeFile(join(dist, 'writing/example.html'), viewport + `<style>${style}</style>
      <article><h1>Example</h1><div class="comparison-table-wrap">
        <table class="comparison-table"><tr><th>Check</th><th>Terra</th><th>Sol</th></tr>
        <tr><td>Public tests</td><td>5 / 5</td><td>5 / 5</td></tr></table>
      </div></article>`);
  }
  return dist;
}

test('clicks the Writing teaser and verifies a table that fits 390px', async t => {
  const dist = await fixture(t);
  await checkWriting(browser, dist, manifest);
});

test('fails when the published article has no teaser', async t => {
  const dist = await fixture(t, { linked: false });
  await assert.rejects(checkWriting(browser, dist, manifest), /missing Writing teaser.*example\.html/);
});

test('fails when clicking a teaser opens a missing article', async t => {
  const dist = await fixture(t, { article: false });
  await assert.rejects(checkWriting(browser, dist, manifest), /HTTP 404.*example\.html/);
});

test('fails when a horizontally scrollable wrapper clips a column', async t => {
  const dist = await fixture(t, { style: '.comparison-table-wrap{width:300px;overflow-x:auto} table{min-width:600px}' });
  await assert.rejects(checkWriting(browser, dist, manifest), /clipped.*table 1.*390px/);
});

test('fails when a CSS rule hides a column', async t => {
  const dist = await fixture(t, { style: 'tr > :last-child{display:none}' });
  await assert.rejects(checkWriting(browser, dist, manifest), /hidden.*table 1.*390px/);
});

test('skips the browser check for a paused Writing section', async () => {
  await checkWriting(null, '/missing-dist', { writing_paused: true, pages: [] });
});
