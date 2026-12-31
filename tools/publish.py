#!/usr/bin/env python3
"""Build allowlisted GitHub Pages content from the checked-in HTML and manifest."""
import argparse
from datetime import date, datetime, timezone
from calendar import month_abbr
from email.utils import format_datetime
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
TOP_PAGES = {"index.html", "projects.html", "about.html"}
WRITING_INDEX = "writing.html"
PUBLIC_ASSETS = (
    "CNAME", "404.html", "app-ads.txt", "claude.md", "design-defaults.md", "model-effort.md", "build-slot", "build-slot.gradle", "xcodebuild", "css/style.css", "css/notebook.css", "css/sketches.css",
    "js/main.js", "js/sketches.js",
    # Legacy redirects are excluded from the sitemap and social cards.
    "projects/allinsimple-pulse.html", "projects/allinsimple-check.html", "projects/allinsimple-desk.html",
    "assets/needlbar/dashboard.png", "assets/needlbar/layout.png", "assets/needlbar/claude.png",
    "assets/fonts/caveat.woff2", "assets/fonts/Caveat-OFL.txt",
)
WRITING_ASSETS = ("js/writing.js",)
CODEX_MODEL_TEAM_DOWNLOADS = (
    "writing/codex-agents.md", "writing/deep-reasoner.toml",
    "writing/fast-worker.toml", "writing/codex-config.toml",
)
SITEMAP = "http://www.sitemaps.org/schemas/sitemap/0.9"
LEGACY_ANCHORS = {"about", "tech", "projects", "development", "wraps", "retired", "contact"}


def allowed_page_path(path):
    return path in TOP_PAGES or path == WRITING_INDEX or bool(re.fullmatch(r"(?:projects|writing)/[a-z0-9-]+\.html", path))


def public_path(path):
    return "/" if path == "index.html" else "/" + path


def xml_text(root):
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def feed(manifest, article_pages):
    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    ET.SubElement(channel, "title").text = manifest["author"]["name"] + " · Writing"
    ET.SubElement(channel, "link").text = manifest["origin"] + "/writing.html"
    ET.SubElement(channel, "description").text = "Technical articles and practical engineering notes."
    ET.SubElement(channel, "language").text = "en"
    for page in article_pages:
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = page["title"]
        href = manifest["origin"] + public_path(page["path"])
        ET.SubElement(item, "link").text = href
        ET.SubElement(item, "guid", isPermaLink="true").text = href
        ET.SubElement(item, "description").text = page["summary"]
        if len(page["date"]) == 10:
            exact_date = date.fromisoformat(page["date"])
            midnight = datetime.combine(exact_date, datetime.min.time(), tzinfo=timezone.utc)
            ET.SubElement(item, "pubDate").text = format_datetime(midnight, usegmt=True)
    return xml_text(root)


def load_manifest(path):
    manifest = json.loads(path.read_text(encoding="utf-8"))
    origin = urlsplit(manifest["origin"])
    if origin.scheme != "https" or not origin.hostname or origin.path or origin.query or origin.fragment:
        raise ValueError("Manifest origin must be an HTTPS origin without a trailing slash")
    pages = manifest["pages"]
    entries = {p["path"]: p for p in pages}
    writing_paused = manifest.get("writing_paused", False)
    if type(writing_paused) is not bool:
        raise ValueError("writing_paused must be a boolean")
    required = TOP_PAGES if writing_paused else TOP_PAGES | {WRITING_INDEX}
    if len(entries) != len(pages) or not required <= entries.keys():
        raise ValueError("Duplicate pages or missing top-level page")
    if writing_paused and any(
        p["path"] == WRITING_INDEX or p["path"].startswith("writing/") or p.get("kind") == "article"
        for p in pages
    ):
        raise ValueError("Writing is paused; the manifest cannot contain writing pages")
    keys = {p["social"] for p in pages}
    if len(keys) != len(pages) or not all(re.fullmatch(r"[a-z0-9-]+", key) for key in keys):
        raise ValueError("Social filenames must be unique slugs")
    for p in pages:
        path = p["path"]
        if not allowed_page_path(path) or not all(p.get(key) for key in ("title", "description", "kind")):
            raise ValueError(f"Invalid page entry: {path}")
        actual = "article" if path.startswith("writing/") else "project" if path.startswith("projects/") else None
        if actual and p["kind"] != actual:
            raise ValueError(f"Invalid kind for {path}")
        if actual == "article":
            if not re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?", p["date"]):
                raise ValueError(f"Invalid article date: {path}")
            date.fromisoformat(p["date"] if len(p["date"]) == 10 else p["date"] + "-01")
            if not p.get("summary") or not p.get("date_label"):
                raise ValueError(f"Missing summary or date label: {path}")
            if "series" in p:
                series = p["series"]
                if not series.get("title") or type(series.get("part")) is not int or series["part"] < 1:
                    raise ValueError(f"Invalid series position: {path}")
    for selection in [manifest["home_writing"], *(p.get("related", []) for p in pages)]:
        if len(selection) != len(set(selection)) or any(entries.get(path, {}).get("kind") != "article" for path in selection):
            raise ValueError("Writing selections and related links must name published articles")
    return manifest, entries


def replace_region(text, marker, body):
    begin = f"<!-- begin:{marker} -->"
    end = f"<!-- end:{marker} -->"
    if text.count(begin) != 1 or text.count(end) != 1 or text.index(begin) >= text.index(end):
        raise ValueError(f"Missing or invalid template region: {marker}")
    return text[:text.index(begin)] + body + text[text.index(end) + len(end):]


def index_card(page):
    return (
        f'<a class="post-teaser" href="{page["path"]}">'
        f'<time class="post-date" datetime="{page["date"]}">{escape(page["date_label"])}</time>'
        f'<h2>{escape(page["title"])}</h2><p>{escape(page["summary"])}</p></a>'
    )


def home_card(page):
    label = page["date_label"]
    if len(page["date"]) == 10:
        published = date.fromisoformat(page["date"])
        label = f"{month_abbr[published.month]} {published.day}, {published.year}"
    return (
        f'<li><time datetime="{page["date"]}">{escape(label)}</time>'
        f'<div><h3><a href="{page["path"]}">{escape(page["title"])}</a></h3>'
        f'<p>{escape(page.get("home_summary", page["summary"]))}</p></div></li>'
    )


def render_article_footer(text, page, entries):
    placeholder = "<!-- article-related -->"
    if text.count(placeholder) != 1:
        raise ValueError(f"An article must contain exactly one related-reading marker: {page['path']}")
    related = [entries[path] for path in page.get("related", []) if path != page["path"]]
    series = page.get("series")
    if series:
        series_parts = [entry for entry in entries.values()
                        if entry.get("series", {}).get("title") == series["title"]]
        series_parts.sort(key=lambda p: p["series"]["part"])
    else:
        series_parts = []
    if not (related or series_parts):
        return text.replace(placeholder, "")
    heading = f'<h2>{escape(series["title"])}</h2>' if series_parts else ""
    links = []
    for part in series_parts:
        current = ' aria-current="page"' if part["path"] == page["path"] else ""
        links.append(f'<li><a href="{public_path(part["path"])}"{current}>{escape(part["title"])}</a></li>')
    if links:
        heading += "<ol>" + "".join(links) + "</ol>"
    if related:
        heading += "<h2>Related reading</h2><ul>" + "".join(
            f'<li><a href="{public_path(p["path"])}">{escape(p["title"])}</a></li>' for p in related
        ) + "</ul>"
    return text.replace(placeholder, '<aside class="article-related" aria-label="More reading">' + heading + "</aside>")


def add_metadata(text, manifest, page):
    origin, author = manifest["origin"], manifest["author"]
    href = origin + public_path(page["path"])
    title = page["title"]
    image = f'{origin}/assets/social/{page["social"]}.png'
    alt = f'{title} on a warm graph-paper card by {author["name"]}'
    description = page["description"]
    is_article = page["kind"] == "article"
    title_tag = f'{title} | {author["name"]}' if page["kind"] != "home" else f'{title} | {author["role"]}'
    text, count = re.subn(r"<title>.*?</title>", lambda _: f"<title>{escape(title_tag)}</title>", text, flags=re.S)
    if count != 1 or text.count("</head>") != 1:
        raise ValueError(f'Invalid document head: {page["path"]}')
    text = re.sub(r'<meta\s+name=["\']description["\'][^>]*>\s*', "", text, flags=re.I)
    person = {
        "@type": "Person", "@id": origin + "/#taejun-oh", "name": author["name"],
        "jobTitle": author["role"], "url": origin + "/", "sameAs": author["same_as"],
    }
    data = None
    if page["kind"] in {"home", "about"}:
        data = {"@context": "https://schema.org", **person}
    if is_article:
        data = {
            "@context": "https://schema.org", "@type": "Article", "headline": title,
            "description": description, "mainEntityOfPage": href, "image": [image], "author": person,
        }
        if len(page["date"]) == 10:
            data["datePublished"] = page["date"]
    values = {
        "og:type": "article" if is_article else "website",
        "og:title": title, "og:description": description, "og:url": href,
        "og:image": image, "og:image:alt": alt, "og:image:width": "1200", "og:image:height": "630",
        "og:site_name": author["name"], "twitter:card": "summary_large_image",
        "twitter:title": title, "twitter:description": description,
        "twitter:image": image, "twitter:image:alt": alt, "twitter:site": "@taejunoh_",
    }
    extra = [
        f'<meta name="description" content="{escape(description, quote=True)}">',
        f'<link rel="canonical" href="{href}">',
    ]
    if not manifest.get("writing_paused", False):
        extra.append('<link rel="alternate" type="application/rss+xml" title="Taejun Oh · Writing" href="/rss.xml">')
    for key, value in values.items():
        attr = "property" if key.startswith("og:") else "name"
        extra.append(f'<meta {attr}="{key}" content="{escape(value, quote=True)}">')
    if data:
        safe_json = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
        extra.append(f'<script type="application/ld+json">{safe_json}</script>')
    return text.replace("</head>", "\n".join("  " + line for line in extra) + "\n</head>")


class Inventory(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids = set()
        self.links = []
        self.canonical = []
        self.meta = {}
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            if a["id"] in self.ids:
                raise ValueError(f'Duplicate id {a["id"]!r}')
            self.ids.add(a["id"])
        for field in ("href", "src", "data-copy-file"):
            if a.get(field):
                self.links.append(a[field])
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical.append(a.get("href"))
        if tag == "meta":
            self.meta[a.get("property", a.get("name"))] = a.get("content")


def local_path(url):
    path = unquote(urlsplit(url).path).lstrip("/")
    return path + "index.html" if not path or path.endswith("/") else path


def validate(output, manifest, entries):
    origin = manifest["origin"]
    pages = {path: Inventory((output / path).read_text(encoding="utf-8")) for path in entries}
    if not LEGACY_ANCHORS <= pages["index.html"].ids:
        raise ValueError("One or more legacy homepage fragments are missing")
    errors = []
    for path, page in pages.items():
        href = origin + public_path(path)
        expected_image = origin + f'/assets/social/{entries[path]["social"]}.png'
        if page.canonical != [href] or page.meta.get("og:url") != href:
            errors.append(f"{path}: invalid canonical URL")
        if page.meta.get("og:image") != expected_image or page.meta.get("twitter:image") != expected_image:
            errors.append(f"{path}: missing or inconsistent social card")
        raw = (output / local_path(expected_image)).read_bytes()
        if raw[:8] != b"\x89PNG\r\n\x1a\n" or len(raw) < 24 or struct.unpack(">II", raw[16:24]) != (1200, 630):
            errors.append(f"{path}: social card must be a 1200×630 PNG")
        for link in page.links:
            full = urlsplit(urljoin(href, link))
            if full.hostname == "github.com" and full.path.rstrip("/") == "/taejunoh/kalshi-arb":
                errors.append(f"{path}: retired private repository link")
            if full.hostname != urlsplit(origin).hostname:
                continue
            target = local_path(full.geturl())
            if not (output / target).is_file() and not Path(target).suffix and (output / (target + ".html")).is_file():
                target += ".html"
            if not (output / target).is_file():
                errors.append(f"{path}: missing {target}")
            if full.fragment and target in pages and unquote(full.fragment) not in pages[target].ids:
                errors.append(f"{path}: missing fragment {target}#{full.fragment}")
    site = ET.parse(output / "sitemap.xml").getroot()
    canonical_urls = {origin + public_path(path) for path in pages}
    if {node.text for node in site.findall(f".//{{{SITEMAP}}}loc")} != canonical_urls:
        errors.append("Sitemap differs from the canonical page set")
    rss_urls = []
    if manifest.get("writing_paused", False):
        for path in (WRITING_INDEX, "writing", "rss.xml", *WRITING_ASSETS, "assets/social/writing.png"):
            if (output / path).exists():
                errors.append(f"Writing is paused; unexpected output at {path}")
        for card in (output / "assets/social").glob("article-*.png"):
            errors.append(f"Writing is paused; unexpected social card {card.name}")
    else:
        rss_urls = [node.text for node in ET.parse(output / "rss.xml").findall("./channel/item/link")]
        expected_rss = [origin + public_path(page["path"]) for page in sorted_articles(entries)]
        if rss_urls != expected_rss:
            errors.append("Feed differs from the chronological published article set")
    if errors:
        raise ValueError("\n".join(dict.fromkeys(errors)))
    print(f"Validated {len(pages)} pages, {len(rss_urls)} RSS entries, all local links and {len(pages)} PNG cards")


def sorted_articles(entries):
    return sorted((p for p in entries.values() if p["kind"] == "article"), key=lambda p: p["date"], reverse=True)


def build(output, manifest, entries, chrome):
    if output == ROOT or output.name in {".git", "tools", "assets", "writing", "projects"}:
        raise ValueError("Choose a dedicated output directory")
    if output.exists() and any(output.iterdir()):
        raise ValueError("Choose an empty output directory")
    output.mkdir(parents=True, exist_ok=True)
    writing_paused = manifest.get("writing_paused", False)
    public_assets = PUBLIC_ASSETS if writing_paused else PUBLIC_ASSETS + WRITING_ASSETS
    if "writing/codex-model-team.html" in entries:
        public_assets += CODEX_MODEL_TEAM_DOWNLOADS
    for path in public_assets:
        dest = output / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, dest)
    (output / ".nojekyll").touch()
    articles = sorted_articles(entries)
    for path, page in entries.items():
        text = (ROOT / path).read_text(encoding="utf-8")
        if path == "index.html" and not writing_paused:
            text = replace_region(text, "home-writing", "\n".join(home_card(entries[p]) for p in manifest["home_writing"]))
        if path == WRITING_INDEX:
            text = replace_region(text, "writing-index", "\n".join(index_card(p) for p in articles))
        if page["kind"] == "article":
            text = render_article_footer(text, page, entries)
        dest = output / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(add_metadata(text, manifest, page), encoding="utf-8")
    ET.register_namespace("", SITEMAP)
    site = ET.Element(f"{{{SITEMAP}}}urlset")
    for path in entries:
        ET.SubElement(ET.SubElement(site, f"{{{SITEMAP}}}url"), f"{{{SITEMAP}}}loc").text = manifest["origin"] + public_path(path)
    (output / "sitemap.xml").write_bytes(xml_text(site))
    if not writing_paused:
        (output / "rss.xml").write_bytes(feed(manifest, articles))
    (output / "robots.txt").write_text(f'User-agent: *\nAllow: /\nSitemap: {manifest["origin"]}/sitemap.xml\n', encoding="utf-8")
    cmd = [
        sys.executable, str(ROOT / "tools/social_cards.py"), "--manifest", str(ROOT / "publishing.json"),
        "--output", str(output / "assets/social"),
    ]
    if chrome:
        cmd.extend(("--chrome", chrome))
    subprocess.run(cmd, check=True, cwd=ROOT)
    validate(output, manifest, entries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--chrome")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    manifest, entries = load_manifest(ROOT / "publishing.json")
    output = args.output.resolve()
    if args.validate_only:
        validate(output, manifest, entries)
    else:
        build(output, manifest, entries, args.chrome)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(f"Publishing check failed: {error}")
