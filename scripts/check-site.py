#!/usr/bin/env python3
"""Validate static pages, translations, assets, links, and built mdBooks."""

from __future__ import annotations

import argparse
from html.parser import HTMLParser
from pathlib import Path
import re
import shutil
import subprocess
import sys

DOMAIN = "meridian.hexmoss.org"
ORIGIN = f"https://{DOMAIN}"

STATIC_PAGES = (
    "index.html",
    "404.html",
    "gallery/index.html",
    "settings/index.html",
    "architecture/index.html",
)

REQUIRED_ROOT_FILES = (
    *STATIC_PAGES,
    "CNAME",
    "robots.txt",
    "sitemap.xml",
    ".nojekyll",
    "style.css",
    "theme.js",
    "i18n.js",
)

EXPECTED_SITEMAP_URLS = (
    f"{ORIGIN}/",
    f"{ORIGIN}/gallery/",
    f"{ORIGIN}/settings/",
    f"{ORIGIN}/architecture/",
    f"{ORIGIN}/docs/",
    f"{ORIGIN}/hig/",
    f"{ORIGIN}/toolkit-book/",
)

EXPECTED_ICONS = (
    "meridian",
    "spiral",
    "frame",
    "caret",
    "chord",
    "blink",
    "locus",
    "reel",
    "pulse",
    "agora",
    "tally",
)

EXPECTED_GALLERY = (
    "desktop-light",
    "hero-dark",
    "desktop-dark",
    "control-center",
    "overview",
    "tiling",
    "notifications",
    "apps",
    "launcher",
)

EXPECTED_SETTINGS = (
    "appearance",
    "displays",
    "panel",
    "dock",
    "multitasking",
    "behavior",
    "connectivity",
    "privacy",
)

NON_ENGLISH_LANGS = ("uk", "ru", "de", "es", "fr", "pl")
BOOK_PREFIXES = ("/docs/", "/hig/", "/toolkit-book/")

TAG_HREF_RE = re.compile(r'<a\s[^>]*href="([^"]+)"')
TAG_CODE_RE = re.compile(r"<code>([^<]+)</code>")


class PageInspector(HTMLParser):
    """Collect IDs, links, assets, and i18n keys from an HTML document."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.ids: set[str] = set()
        self.hrefs: list[str] = []
        self.srcs: list[str] = []
        self.canonical_urls: list[str] = []
        self.i18n_text_keys: set[str] = set()
        self.i18n_html_keys: dict[str, str] = {}
        self._capture_stack: list[tuple[str, int, list[str]]] = []
        self._depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        self._depth += 1
        if self._capture_stack:
            self._capture_stack[-1][2].append(self.get_starttag_text() or "")
        elem_id = attr_map.get("id")
        if elem_id:
            self.ids.add(elem_id)
        href = attr_map.get("href")
        if href is not None:
            self.hrefs.append(href)
            if tag == "link" and attr_map.get("rel") == "canonical":
                self.canonical_urls.append(href)
        if tag == "meta" and attr_map.get("property") in {"og:url", "og:image"}:
            content = attr_map.get("content")
            if content:
                self.canonical_urls.append(content)
        src = attr_map.get("src")
        if src is not None:
            self.srcs.append(src)
        for key_attr in ("data-i18n", "data-zoom-i18n"):
            key = attr_map.get(key_attr)
            if key:
                self.i18n_text_keys.add(key)
        html_key = attr_map.get("data-i18n-html")
        if html_key:
            self._capture_stack.append((html_key, self._depth, []))

    def handle_endtag(self, tag: str) -> None:
        if self._capture_stack and self._capture_stack[-1][1] == self._depth:
            html_key, _, chunks = self._capture_stack.pop()
            self.i18n_html_keys[html_key] = "".join(chunks)
        elif self._capture_stack:
            self._capture_stack[-1][2].append(f"</{tag}>")
        self._depth = max(0, self._depth - 1)

    def handle_data(self, data: str) -> None:
        if self._capture_stack:
            self._capture_stack[-1][2].append(data)

    def handle_entityref(self, name: str) -> None:
        if self._capture_stack:
            self._capture_stack[-1][2].append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        if self._capture_stack:
            self._capture_stack[-1][2].append(f"&#{name};")


def parse_i18n_dicts(i18n_path: Path, errors: list[str]) -> dict[str, dict[str, str]]:
    """Parse translation tables in i18n.js and report duplicate keys."""
    text = i18n_path.read_text(encoding="utf-8")
    table_match = re.search(r"var T = \{([\s\S]*?)\n  \};", text)
    if not table_match:
        errors.append("i18n.js: cannot locate translation table `var T = { ... };`")
        return {}
    body = table_match.group(1)
    dicts: dict[str, dict[str, str]] = {}
    current_lang: str | None = None
    entry_re = re.compile(r'^\s*"([^"]+)":\s*([\'"])(.*)\2,?\s*$')
    lang_start_re = re.compile(r"^\s*([a-z]{2}):\s*\{\s*$")
    lang_end_re = re.compile(r"^\s*\},?\s*$")

    for lineno, line in enumerate(body.splitlines(), start=1):
        start_match = lang_start_re.match(line)
        if start_match:
            current_lang = start_match.group(1)
            if current_lang in dicts:
                errors.append(f"i18n.js: duplicate language block `{current_lang}`")
            dicts[current_lang] = {}
            continue
        if lang_end_re.match(line):
            current_lang = None
            continue
        if current_lang is None:
            continue
        entry_match = entry_re.match(line)
        if not entry_match:
            errors.append(f"i18n.js: unparsed entry in `{current_lang}` (offset line {lineno}): {line.strip()}")
            continue
        key, quote, raw_val = entry_match.groups()
        if key in dicts[current_lang]:
            errors.append(f"i18n.js: duplicate key `{current_lang}.{key}`")
        val = raw_val.replace(f"\\{quote}", quote)
        dicts[current_lang][key] = val
    return dicts


def check_required_files(site_dir: Path, errors: list[str]) -> None:
    """Verify static pages, metadata files, fonts, icons, and all 26 screenshots."""
    for rel in REQUIRED_ROOT_FILES:
        if not (site_dir / rel).is_file():
            errors.append(f"missing required file: {rel}")

    cname = (site_dir / "CNAME").read_text(encoding="utf-8").strip() if (site_dir / "CNAME").is_file() else ""
    if cname != DOMAIN:
        errors.append(f"CNAME mismatch: expected `{DOMAIN}`, got `{cname}`")

    robots = (site_dir / "robots.txt").read_text(encoding="utf-8") if (site_dir / "robots.txt").is_file() else ""
    if f"Sitemap: {ORIGIN}/sitemap.xml" not in robots:
        errors.append("robots.txt missing expected sitemap URL")

    sitemap = (site_dir / "sitemap.xml").read_text(encoding="utf-8") if (site_dir / "sitemap.xml").is_file() else ""
    for url in EXPECTED_SITEMAP_URLS:
        if f"<loc>{url}</loc>" not in sitemap:
            errors.append(f"sitemap.xml missing URL: {url}")

    for font in ("manrope-latin.woff", "manrope-cyrillic.woff", "Manrope-OFL.txt"):
        if not (site_dir / "assets/fonts" / font).is_file():
            errors.append(f"missing font asset: assets/fonts/{font}")

    if not (site_dir / "assets/og-preview.jpg").is_file():
        errors.append("missing OpenGraph image: assets/og-preview.jpg")

    for icon in EXPECTED_ICONS:
        if not (site_dir / "assets/icons" / f"{icon}.svg").is_file():
            errors.append(f"missing icon: assets/icons/{icon}.svg")

    for shot in EXPECTED_GALLERY:
        if not (site_dir / "assets/gallery" / f"{shot}.webp").is_file():
            errors.append(f"missing gallery shot: assets/gallery/{shot}.webp")

    for page in EXPECTED_SETTINGS:
        for style in ("light", "dark"):
            rel = f"assets/settings/{page}-{style}.png"
            if not (site_dir / rel).is_file():
                errors.append(f"missing settings shot: {rel}")


def resolve_local_path(root: Path, url_path: str) -> Path:
    """Map a root-relative URL path to its concrete file under root."""
    rel = url_path.lstrip("/")
    target = root / rel
    if url_path.endswith("/") or target.is_dir():
        return target / "index.html"
    return target


def check_html_and_i18n(site_dir: Path, dist_dir: Path | None, errors: list[str]) -> None:
    """Validate HTML links, anchors, and 7-language i18n key and markup parity."""
    all_keys: set[str] = set()
    en_html_entries: dict[str, str] = {}
    book_links: list[tuple[str, str]] = []

    for rel in STATIC_PAGES:
        page_path = site_dir / rel
        if not page_path.is_file():
            continue
        inspector = PageInspector()
        inspector.feed(page_path.read_text(encoding="utf-8"))
        all_keys.update(inspector.i18n_text_keys)
        all_keys.update(inspector.i18n_html_keys.keys())
        en_html_entries.update(inspector.i18n_html_keys)

        for href in inspector.hrefs:
            if href.startswith(("http://", "https://", "mailto:")):
                continue
            if href.startswith("#"):
                anchor = href[1:]
                if anchor not in inspector.ids:
                    errors.append(f"{rel}: broken local anchor `{href}`")
                continue
            clean = href.split("#", 1)[0].split("?", 1)[0]
            if clean.startswith(BOOK_PREFIXES):
                book_links.append((rel, clean))
                continue
            if clean.startswith("/") and not resolve_local_path(site_dir, clean).is_file():
                errors.append(f"{rel}: broken local href `{href}`")

        for src in inspector.srcs:
            if src.startswith(("http://", "https://")):
                continue
            clean = src.split("?", 1)[0]
            if clean.startswith("/") and not resolve_local_path(site_dir, clean).is_file():
                errors.append(f"{rel}: broken local src `{src}`")

        for url in inspector.canonical_urls:
            if not url.startswith(f"{ORIGIN}/"):
                errors.append(f"{rel}: canonical or OpenGraph URL `{url}` does not use `{ORIGIN}/`")

    dicts = parse_i18n_dicts(site_dir / "i18n.js", errors)
    for lang in NON_ENGLISH_LANGS:
        if lang not in dicts:
            errors.append(f"i18n.js: missing language block `{lang}`")
            continue
        lang_keys = set(dicts[lang].keys())
        for missing in sorted(all_keys - lang_keys):
            errors.append(f"i18n.js: missing key `{lang}.{missing}`")
        for extra in sorted(lang_keys - all_keys):
            errors.append(f"i18n.js: unused key `{lang}.{extra}`")
        for key, en_html in sorted(en_html_entries.items()):
            tr_html = dicts[lang].get(key)
            if tr_html is None:
                continue
            en_hrefs = TAG_HREF_RE.findall(en_html)
            tr_hrefs = TAG_HREF_RE.findall(tr_html)
            if en_hrefs != tr_hrefs:
                errors.append(f"i18n.js: href mismatch in `{lang}.{key}`: expected {en_hrefs}, got {tr_hrefs}")
            en_codes = TAG_CODE_RE.findall(en_html)
            tr_codes = TAG_CODE_RE.findall(tr_html)
            if en_codes != tr_codes:
                errors.append(f"i18n.js: <code> mismatch in `{lang}.{key}`: expected {en_codes}, got {tr_codes}")

    if dist_dir is not None:
        check_dist_books(dist_dir, book_links, errors)


def check_dist_books(dist_dir: Path, book_links: list[tuple[str, str]], errors: list[str]) -> None:
    """Verify assembled dist/ contains static files, all 3 mdBooks, and linked targets."""
    for rel in REQUIRED_ROOT_FILES:
        if not (dist_dir / rel).is_file():
            errors.append(f"dist missing static file: {rel}")

    for book in ("docs", "hig", "toolkit-book"):
        book_index = dist_dir / book / "index.html"
        if not book_index.is_file():
            errors.append(f"dist missing built book index: {book}/index.html")

    for src_page, clean_href in book_links:
        if not resolve_local_path(dist_dir, clean_href).is_file():
            errors.append(f"{src_page}: built dist missing book link target `{clean_href}`")


def check_js_syntax(site_dir: Path, errors: list[str]) -> None:
    """Check JavaScript syntax when node is available."""
    node = shutil.which("node")
    if not node:
        return
    for script in ("i18n.js", "theme.js"):
        proc = subprocess.run([node, "--check", str(site_dir / script)], capture_output=True, text=True)
        if proc.returncode != 0:
            errors.append(f"{script}: node --check failed: {proc.stderr.strip()}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Meridian static website and built mdBooks.")
    parser.add_argument("--site-dir", type=Path, default=Path("."))
    parser.add_argument("--dist-dir", type=Path, default=None)
    args = parser.parse_args()

    errors: list[str] = []
    check_required_files(args.site_dir, errors)
    check_html_and_i18n(args.site_dir, args.dist_dir, errors)
    check_js_syntax(args.site_dir, errors)

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"Validation failed with {len(errors)} error(s).", file=sys.stderr)
        return 1

    scope = "site + built books" if args.dist_dir else "static site"
    print(f"OK: {scope} validated cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
