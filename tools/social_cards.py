#!/usr/bin/env python3
"""Render the publishing manifest's notebook cards using one offline Chromium process."""
import argparse
import base64
import html
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
FONT = TOOLS.parent / "assets" / "fonts" / "caveat.woff2"
PNG_HEADER = b"\x89PNG\r\n\x1a\n"
KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


def find_chrome(explicit):
    candidates = [explicit] if explicit else [
        os.environ.get("CHROME_BIN"), "google-chrome-stable", "google-chrome",
        "chromium", "chromium-browser",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ]
    for candidate in filter(None, candidates):
        path = shutil.which(candidate)
        if path:
            return path
    raise ValueError("Install Chrome or Chromium, or pass its executable with --chrome.")


def read_cards(manifest):
    cards = {}
    for page in json.loads(manifest.read_text(encoding="utf-8"))["pages"]:
        key = page["social"]
        if not isinstance(key, str) or not KEY.fullmatch(key):
            raise ValueError(f"Invalid social image key for {page['path']!r}")
        # Multiple URLs may intentionally share one card. The first names it.
        if key not in cards:
            title = page["title"].strip()
            if not title:
                raise ValueError(f"Missing card title for {key!r}")
            cards[key] = {"key": key, "kind": page["kind"], "title": title}
    if not cards:
        raise ValueError("The manifest has no pages.")
    return cards


def render(cards, chrome):
    template = (TOOLS / "social-card.html").read_text(encoding="utf-8")
    payload = json.dumps(list(cards.values()), ensure_ascii=True).replace("<", "\\u003c")
    source = template.replace("__FONT_DATA__", base64.b64encode(FONT.read_bytes()).decode())
    source = source.replace("__CARD_INPUT__", payload)
    with tempfile.TemporaryDirectory(prefix="notebook-cards-") as tmp:
        root = Path(tmp)
        page = root / "cards.html"
        page.write_text(source, encoding="utf-8")
        args = [
            chrome, "--headless=new", "--disable-gpu", "--no-first-run",
            "--disable-background-networking", "--disable-component-update",
            "--host-resolver-rules=MAP * ~NOTFOUND", "--force-color-profile=srgb",
            f"--user-data-dir={root / 'profile'}", "--virtual-time-budget=15000",
            "--dump-dom", page.as_uri(),
        ]
        result = subprocess.run(args, capture_output=True, timeout=120, check=True)
    match = re.search(rb'<output id="result">(.*?)</output>', result.stdout, re.S)
    if not match:
        raise ValueError("Chrome exited before rendering the cards.")
    data = json.loads(html.unescape(match[1].decode()))
    if "error" in data:
        raise ValueError(data["error"])
    if set(data["images"]) != cards.keys():
        raise ValueError("The renderer returned an incomplete card set.")
    images = {}
    for key, encoded in data["images"].items():
        png = base64.b64decode(encoded, validate=True)
        if png[:8] != PNG_HEADER or png[12:16] != b"IHDR" or struct.unpack(">II", png[16:24]) != (1200, 630):
            raise ValueError(f"Invalid 1200 × 630 PNG for {key!r}")
        images[key] = png
    return images


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--chrome", help="Path to a Chrome or Chromium executable")
    args = parser.parse_args()
    try:
        cards = read_cards(args.manifest)
        images = render(cards, find_chrome(args.chrome))
        args.output.mkdir(parents=True, exist_ok=True)
        # Verify the entire set before replacing individual files atomically.
        with tempfile.TemporaryDirectory(dir=args.output) as staging:
            for key, data in images.items():
                path = Path(staging) / f"{key}.png"
                path.write_bytes(data)
            for path in Path(staging).iterdir():
                path.replace(args.output / path.name)
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Social card generation failed. {error}\n")
    print(f"Generated {len(images)} social cards.")


if __name__ == "__main__":
    main()
