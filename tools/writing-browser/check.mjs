import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { isAbsolute, relative, resolve, sep } from 'node:path';
import { pathToFileURL } from 'node:url';
import { chromium } from 'playwright-core';

const origin = 'http://published-site.test';
const width = 390;

export async function checkWriting(browser, dist, manifest) {
  if (manifest.writing_paused) {
    console.log('Writing is paused in publishing.json.');
    return;
  }

  const articles = manifest.pages.filter(page => page.kind === 'article');
  const context = await browser.newContext({ viewport: { width, height: 844 }, serviceWorkers: 'block' });
  const root = resolve(dist);
  try {
    await context.route('**/*', async route => {
      const url = new URL(route.request().url());
      if (url.origin !== origin) {
        await route.abort();
        return;
      }
      const path = resolve(root, '.' + decodeURIComponent(url.pathname));
      const fromRoot = relative(root, path);
      if (fromRoot === '..' || fromRoot.startsWith('..' + sep) || isAbsolute(fromRoot)) {
        await route.fulfill({ status: 404 });
        return;
      }
      try {
        await route.fulfill({ path });
      } catch (error) {
        if (error.code !== 'ENOENT' && error.code !== 'EISDIR') throw error;
        await route.fulfill({ status: 404 });
      }
    });

    const page = await context.newPage();
    page.setDefaultTimeout(5_000);
    for (const article of articles) {
      const index = await page.goto(origin + '/writing.html');
      assert.ok(index.ok(), `Writing index returned HTTP ${index.status()}`);
      const destination = new URL(article.path, origin).href;
      const teaserIndex = await page.locator('a.post-teaser').evaluateAll(
        (links, href) => links.findIndex(link => link.href === href), destination,
      );
      assert.notEqual(teaserIndex, -1, `missing Writing teaser for ${article.path}`);
      const [response] = await Promise.all([
        page.waitForResponse(result => result.url() === destination && result.request().isNavigationRequest()),
        page.locator('a.post-teaser').nth(teaserIndex).click(),
      ]);
      assert.ok(response.ok(), `HTTP ${response.status()} after opening ${article.path}`);
      await page.waitForURL(destination, { waitUntil: 'load' });
      await page.locator('main h1, article h1').first().waitFor({ state: 'visible' });
      await page.evaluate(() => document.fonts.ready);
      const problems = await page.locator('table.comparison-table').evaluateAll(tables =>
        tables.flatMap((table, index) => {
          const elements = [table, ...table.querySelectorAll('th, td')];
          for (const cell of elements) {
            const rect = cell.getBoundingClientRect();
            if (!cell.checkVisibility({ visibilityProperty: true, opacityProperty: true }) || !rect.width || !rect.height) {
              return [`hidden content in table ${index + 1}`];
            }
            let left = 0;
            let right = document.documentElement.clientWidth;
            for (let parent = cell.parentElement; parent; parent = parent.parentElement) {
              if (getComputedStyle(parent).overflowX === 'visible') continue;
              const edge = parent.getBoundingClientRect().left + parent.clientLeft;
              left = Math.max(left, edge);
              right = Math.min(right, edge + parent.clientWidth);
            }
            if (rect.left < left - 1 || rect.right > right + 1) {
              return [`clipped content in table ${index + 1}`];
            }
          }
          return [];
        }),
      );
      assert.deepEqual(problems, [], `${article.path}: ${problems.join(', ')} at ${width}px`);
      console.log(`Opened ${article.path} from Writing and checked comparison tables at ${width}px.`);
    }
  } finally {
    await context.close();
  }
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  const [dist = 'dist', manifestPath = 'publishing.json'] = process.argv.slice(2);
  const manifest = JSON.parse(await readFile(manifestPath, 'utf8'));
  const browser = manifest.writing_paused ? null : await chromium.launch({
    channel: 'chrome', executablePath: process.env.CHROME_BIN,
  });
  try {
    await checkWriting(browser, dist, manifest);
  } finally {
    await browser?.close();
  }
}
