import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree

import publish


class PublishingRules(unittest.TestCase):
    def test_home_uses_root_while_legacy_article_urls_keep_extension(self):
        self.assertEqual(publish.public_path("index.html"), "/")
        self.assertEqual(publish.public_path("writing/example.html"), "/writing/example.html")

    def test_month_precision_does_not_create_a_publication_day(self):
        pages = [
            {"kind": "article", "path": "writing/month.html", "title": "Month only", "date": "2026-11",
             "date_label": "November 2026", "summary": "An older article."},
            {"kind": "article", "path": "writing/day.html", "title": "Exact day", "date": "2026-11-12",
             "date_label": "November 12, 2026", "summary": "A newer article."},
        ]
        manifest = {"origin": "https://example.test", "author": {"name": "Example"}}
        feed = ElementTree.fromstring(publish.feed(manifest, pages))
        items = {item.findtext("title"): item for item in feed.findall("channel/item")}
        self.assertIsNone(items["Month only"].find("pubDate"))
        self.assertIsNotNone(items["Exact day"].find("pubDate"))

    def test_paths_and_assets_are_explicitly_scoped(self):
        for path in ("../private.html", "drafts/example.html", "writing/../draft.html"):
            self.assertFalse(publish.allowed_page_path(path))
        self.assertTrue(publish.allowed_page_path("writing/example.html"))
        self.assertNotIn("WORKLOG.md", publish.PUBLIC_ASSETS)

    def test_paused_manifest_rejects_a_writing_page(self):
        common = {"kind": "listing", "title": "Page", "description": "Page description"}
        manifest = {
            "origin": "https://example.test",
            "writing_paused": True,
            "home_writing": [],
            "pages": [
                {**common, "path": path, "social": path.removesuffix(".html")}
                for path in sorted(publish.TOP_PAGES)
            ],
        }
        with TemporaryDirectory() as root:
            path = Path(root) / "publishing.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            _, entries = publish.load_manifest(path)
            self.assertNotIn("writing.html", entries)
            manifest["pages"].append({**common, "path": "writing.html", "social": "writing"})
            path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Writing is paused"):
                publish.load_manifest(path)

    def test_paused_metadata_does_not_advertise_feed(self):
        manifest = {
            "origin": "https://example.test",
            "author": {"name": "Example", "role": "Engineer", "same_as": []},
        }
        page = {"path": "projects.html", "kind": "listing", "title": "Projects",
                "description": "Projects", "social": "projects"}
        source = "<head><title>Projects</title></head>"
        self.assertIn("/rss.xml", publish.add_metadata(source, manifest, page))
        self.assertNotIn("/rss.xml", publish.add_metadata(source, {**manifest, "writing_paused": True}, page))

    def test_marker_rejects_missing_or_duplicate_tokens(self):
        with self.assertRaises(ValueError):
            publish.replace_region("<main></main>", "writing-index", "hello")
        with self.assertRaises(ValueError):
            publish.replace_region(
                "<!-- begin:writing-index --><!-- end:writing-index -->" * 2, "writing-index", "hello"
            )


if __name__ == "__main__":
    unittest.main()
