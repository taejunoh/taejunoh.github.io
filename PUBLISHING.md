# Publish a new article

1. Copy an existing article into `writing/<slug>.html`. Keep the shared header, article layout, author details, and `<!-- article-related -->` below the article. Use a single H1, ordered headings, and descriptive links. Put wide tables and code blocks in the same accessible scroll containers used by existing articles.
2. Add one article record to `publishing.json`. Supply its path, title, description, a unique social slug, date, visible date label, and a short summary for the archive and feed. Use `YYYY-MM` if the exact day is unknown. The feed and structured data omit the exact day for month-only entries.
3. For a published series, add `"series": {"title": "Series title", "part": 1}` to its first article and increment the part number on each new entry. The article footer links only to published entries. Use `"related": ["writing/other-article.html"]` for specific published reading. Add the article path to top-level `home_writing` only if it belongs in the manually selected homepage list. The optional `home_summary` provides a shorter homepage description.
4. Run the following in a checkout with Python and Chrome or Chromium. The build uses the checked-in template and bundled Caveat font. No browser package or paid service is required.

   ```sh
   python3 -B -m unittest discover -s tools -p 'test_*.py'
   python3 -B tools/publish.py --output dist
   python3 -m http.server --bind 127.0.0.1 --directory dist 8000
   ```

   Use an empty output directory for each build. Pass `--chrome /path/to/chrome` if automatic discovery fails. Read the site at `http://127.0.0.1:8000`. The build populates the homepage selections and chronological archive, renders 1200 × 630 PNGs, and outputs canonical URLs, Open Graph and X metadata, structured data, a sitemap, robots rules, and RSS. Run `python3 -B tools/publish.py --output dist --validate-only` to check an existing build.
5. Check the new page, its card crop, RSS entry, and internal links. Drafts and notes belong outside the manifest and deployment allowlist. To publish an intended download, explicitly add it to `PUBLIC_ASSETS` and link to it from published content. Preserve existing URLs unless a migration plan has been approved.

Pull requests validate a disposable artifact. The workflow deploys only from `main` on a push or a manual run. The source working tree still has readable static fallbacks for the homepage and archive. Review the built artifact for any publishing decision.


On pull requests, Chrome opens each published article from its Writing teaser in the built artifact. At 390 CSS pixels wide, each `table.comparison-table` must show every column without horizontal scrolling. Locally, run the same check after building with `npm ci --prefix tools/writing-browser` and `node tools/writing-browser/check.mjs dist publishing.json`. Set `CHROME_BIN` if the executable is outside the standard Chrome location. The artifact check follows `writing_paused` in the manifest. Browser regression tests also run while Writing is paused.
