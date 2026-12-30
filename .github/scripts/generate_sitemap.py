#!/usr/bin/env python3
"""Regenerate sitemap.xml for shubhranillayek.github.io.

Scans the repo for HTML pages and writes sitemap.xml with one entry per
page. lastmod comes from the last git commit touching each file.
Project sites served from other repos under the same domain are kept
via EXTRA_URLS (their lastmod is preserved from the existing sitemap).
Run by .github/workflows/sitemap.yml on every push to main.
"""
import os
import re
import subprocess
import sys
from datetime import date

BASE = "https://shubhranillayek.github.io"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Pages hosted from other repos under this domain (GitHub Pages project sites).
EXTRA_URLS = [
    "/stunning-weather-app/",
    "/tic-tac-toe/",
    "/billdesk/",
]

EXCLUDE_FILES = {"404.html"}
EXCLUDE_DIRS = {".git", ".github", "assets"}


def git_lastmod(relpath):
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%cs", "--", relpath],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        stamp = out.stdout.strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", stamp):
            return stamp
    except Exception:
        pass
    return date.today().isoformat()


def existing_lastmods():
    path = os.path.join(ROOT, "sitemap.xml")
    found = {}
    if os.path.exists(path):
        text = open(path, encoding="utf-8").read()
        for loc, lastmod in re.findall(
            r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", text
        ):
            # Keep the latest lastmod if a URL appears more than once.
            if loc not in found or lastmod > found[loc]:
                found[loc] = lastmod
    return found


def page_urls():
    urls = {}  # url path -> repo-relative file
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for name in filenames:
            if not name.endswith(".html"):
                continue
            if name in EXCLUDE_FILES:
                continue
            if re.fullmatch(r"google[0-9a-f]+\.html", name):  # GSC verification file
                continue
            if re.fullmatch(r"yandex_[0-9a-f]+\.html", name):  # Yandex verification file
                continue
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, ROOT).replace(os.sep, "/")
            if name == "index.html":
                folder = os.path.dirname(rel)
                url = "/" if not folder else f"/{folder}/"
            else:
                url = f"/{rel}"
            urls[url] = rel
    return urls


def normalize_url(url):
    """Canonical form for deduping: leading slash, trailing slash for
    directory-style URLs (so /billdesk and /billdesk/ are the same)."""
    url = url.strip()
    if not url.startswith("/"):
        url = "/" + url
    if url != "/" and not url.endswith("/"):
        last_segment = url.rsplit("/", 1)[-1]
        if "." not in last_segment:  # not a file like /page.html
            url += "/"
    return url


def dedupe_entries(entries):
    """One entry per normalized URL, keeping the latest lastmod.
    First-seen order is preserved (final sort happens in main)."""
    best = {}
    for url, lastmod in entries:
        key = normalize_url(url)
        if key not in best or lastmod > best[key]:
            best[key] = lastmod
    return list(best.items())


def sort_key(url):
    # Homepage first, then blog index, then everything else alphabetically.
    if url == "/":
        return (0, "")
    if url == "/blog/":
        return (1, "")
    return (2, url)


def main():
    old = existing_lastmods()
    entries = []
    for url, rel in page_urls().items():
        entries.append((url, git_lastmod(rel)))
    for url in EXTRA_URLS:
        entries.append((url, old.get(BASE + url, date.today().isoformat())))
    # A page can be both scanned from the repo and listed in EXTRA_URLS
    # (e.g. /billdesk/); dedupe so it appears once, with latest lastmod.
    entries = dedupe_entries(entries)
    entries.sort(key=lambda e: sort_key(e[0]))

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for url, lastmod in entries:
        lines.append(
            f"  <url><loc>{BASE}{url}</loc><lastmod>{lastmod}</lastmod></url>"
        )
    lines.append("</urlset>")
    content = "\n".join(lines) + "\n"

    out_path = os.path.join(ROOT, "sitemap.xml")
    current = ""
    if os.path.exists(out_path):
        current = open(out_path, encoding="utf-8").read()
    if current == content:
        print(f"sitemap.xml unchanged ({len(entries)} URLs)")
        return 0
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(content)
    print(f"sitemap.xml regenerated ({len(entries)} URLs)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
