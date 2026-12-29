#!/usr/bin/env python3
"""Validate a filtered Pages staging copy. Never build in the source checkout."""
from __future__ import annotations

import argparse
import ast
from datetime import date, datetime
from email.utils import parsedate_to_datetime
import hashlib
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

SOURCE = Path(__file__).resolve().parents[1]
HOLD = "31-how-a-cold-becomes-cancer.html"
BASE = "https://tcmway.net/posts/"
MAX_BYTES = 1000 * 1024 * 1024
CATEGORIES = {"foundations", "taiyang", "yangming", "shaoyang"}
GENERATED = {"index.html", "archive.html", "llms.txt", "sitemap.xml", "rss.xml"} | {
    f"category/{name}.html" for name in CATEGORIES
}
GENERATORS = ("regenerate-archive.py", "gen_llms_txt.py")
ROBOTS = re.compile(r"""<meta\s+name=["']robots["']\s+content=["'][^"']*\bnoindex\b""", re.I)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def registry():
    # Read the generator's actual map without executing it or using its home-directory fallback.
    for node in ast.parse((SOURCE / GENERATORS[0]).read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "CATEGORIES":
            return ast.literal_eval(node.value)
    raise ValueError("Missing CATEGORIES registry")


def inventory(site, categories, today):
    pages = {name for name, entry in categories.items() if not entry.get("archive_only")}
    require(pages == CATEGORIES, "Category page set differs from release allowlist")
    require((site / "posts" / HOLD).is_file(), "Missing #31 notice")
    posts = {}
    note = 200
    for path in sorted((site / "posts").glob("*.html")):
        name = path.name
        source = path.read_text(encoding="utf-8")
        groups = [key for key, value in categories.items() if any(s in name for s in value["slugs"])]
        require(len(groups) == 1, f"{name}: missing or ambiguous category {groups}")
        excluded = bool(ROBOTS.search(source))
        require(name != HOLD or excluded, "#31 must remain noindex")
        if name.lower().startswith("fn"):
            note += 1
            rank = note
        else:
            rank = int(name.split("-")[0])
        if name == HOLD:
            require('"datePublished"' not in source and not re.search(r"<article\b", source, re.I),
                    "#31 must be a notice, not an article")
            for value in re.findall(r'<time\b[^>]*datetime="([^"]+)"', source):
                require(date.fromisoformat(value) <= today, "#31 notice has a future date")
            continue
        match = re.search(r'class="meta">\s*([A-Z][a-z]+ \d{1,2}, \d{4})', source)
        require(match, f"{name}: missing or invalid visible date")
        try:
            day = datetime.strptime(match[1], "%B %d, %Y").date()
            declared = re.findall(r'"datePublished"\s*:\s*"([^"]+)"', source)
            require(len(declared) == source.count('"datePublished"'), "invalid datePublished")
            for value in declared:
                require(datetime.fromisoformat(value.replace("Z", "+00:00")).date() == day,
                        "datePublished differs from visible date")
        except ValueError as err:
            raise ValueError(f"{name}: {err}") from err
        require(day <= today, f"{name}: future date {day} (Shanghai {today})")
        if not excluded:
            posts[name] = (day, rank, groups[0])
    require(posts, "No discoverable posts")
    return posts


def post_links(source):
    hrefs = re.findall(r"""<a\b[^>]*?\bhref=["']([^"']+)["']""", source, re.I)
    return [urlsplit(url).path.split("/")[-1] for url in hrefs
            if urlsplit(url).path.lstrip("/").startswith("posts/")]


def exact(label, entries, expected):
    found = set(entries)
    require(len(entries) == len(found) and found == expected,
            f"{label}: duplicate or missing posts. Missing {sorted(expected-found)}, extra {sorted(found-expected)}")


def verify_indexes(site, posts):
    def text(name):
        return (site / name).read_text(encoding="utf-8")

    for path in site.rglob("*"):
        if path.name != HOLD and path.suffix in {".xml", ".html", ".txt"} and path.name != "feed.xml":
            require(HOLD not in path.read_text(encoding="utf-8"), f"#31 returned to {path.name}")
    require(not (site / "images/comic-31-bw.webp").exists(), "#31 withdrawn illustration staged")
    exact("archive", post_links(text("archive.html")), set(posts))
    for group in CATEGORIES:
        source = text(f"category/{group}.html")
        require(re.search(r'<div class="card">.*</div>\n(?=\s*<p class="back">)', source, re.S),
                f"{group}: category card marker missing")
        expected = {name for name, values in posts.items() if values[2] == group}
        exact(group, post_links(source), expected)

    latest = re.findall(r'<ul id="latest-articles">(.*?)</ul>', text("index.html"), re.S)
    order = sorted(posts, key=lambda name: posts[name][:2], reverse=True)
    require(len(latest) == 1 and post_links(latest[0]) == order[:5], "Missing or stale latest-articles")

    urls = {BASE + name for name in posts}
    exact("llms.txt", re.findall(r'\]\((https://tcmway\.net/posts/[^)]+)\)', text("llms.txt")), urls)
    locs = [loc.text or "" for loc in ET.parse(site / "sitemap.xml").findall(".//{*}loc")]
    exact("sitemap", [u for u in locs if "/posts/" in u], urls)
    require("https://tcmway.net/" in locs and "https://tcmway.net/podcast/" in locs,
            "Missing main sitemap entries")

    items = ET.parse(site / "rss.xml").findall("channel/item")
    exact("RSS", [item.findtext("guid", "") for item in items], urls)
    for item, name in zip(items, order):
        url = BASE + name
        require(item.findtext("link") == item.findtext("guid") == url, f"RSS order/link mismatch: {name}")
        require(parsedate_to_datetime(item.findtext("pubDate", "")).date() == posts[name][0],
                f"RSS date mismatch: {name}")

    episodes = ET.parse(site / "podcast/feed.xml").findall("channel/item")
    require(episodes, "Empty podcast feed")
    for item in episodes:
        enclosure = item.find("enclosure")
        require(enclosure is not None, "Missing podcast enclosure")
        audio = urlsplit(enclosure.attrib["url"])
        require(audio.netloc == "tcmway.net" and re.fullmatch(r"/podcast/ep\d+\.mp3", audio.path),
                f"Unexpected podcast URL: {audio.path}")
        require((site / audio.path[1:]).stat().st_size == int(enclosure.attrib["length"]),
                f"Podcast enclosure length mismatch: {audio.path}")
    print(f"Verified {len(posts)} posts in all indexes, {len(episodes)} podcast enclosures and #31 hold")


def snapshot(root):
    result = {}
    for path in root.rglob("*"):
        require(not path.is_symlink(), f"Unexpected link: {path}")
        if path.is_file():
            with path.open("rb") as fp:
                result[path.relative_to(root).as_posix()] = hashlib.file_digest(fp, "sha256").hexdigest()
    return result


def changes(before, after, *, repeat=False):
    changed = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
    require(not (before.keys() - after.keys()), "Generator deleted files")
    require(changed <= GENERATED, f"Unexpected generated files: {sorted(changed-GENERATED)}")
    require(not repeat or not changed, f"Non-idempotent second build: {sorted(changed)}")
    return sorted(changed)


def run_in(root, script, *args):
    subprocess.run([sys.executable, "-B", script, *args], cwd=root, check=True,
                   env={**os.environ, "GITHUB_WORKSPACE": str(root), "LC_ALL": "C"})


def rebuild(site, work, posts):
    # Only the files the two generators consume enter the temporary workspace.
    for name in GENERATED | set(GENERATORS) | {"scripts/mobile-a11y-migrate.py"}:
        target = work / name
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile((site if name in GENERATED else SOURCE) / name, target)
    for module in ("ask_ollie_catalog.py", "term_entries.py"):
        shutil.copyfile(SOURCE / "scripts" / module, work / "scripts" / module)
    guide = Path("ask-ollie/index.html")
    if (site / guide).is_file():
        (work / guide.parent).mkdir()
        shutil.copyfile(site / guide, work / guide)
    shutil.copytree(site / "posts", work / "posts")
    before = snapshot(work)
    for attempt in (1, 2):
        for script in GENERATORS:
            run_in(work, script)
        after = snapshot(work)
        changed = changes(before, after, repeat=attempt == 2)
        if attempt == 1:
            outputs = changed
        before = after
    run_in(work, "scripts/mobile-a11y-migrate.py", "--check")
    for name in outputs:
        shutil.copyfile(work / name, site / name)
    verify_indexes(site, posts)
    return outputs


def validate_package(site, *, check_size=True):
    total = 0
    for path in site.rglob("*"):
        if not check_size and path == site / "feed.xml" and path.is_symlink():
            continue  # Validated alias, materialized after rebuilding RSS.
        require(not path.is_symlink(), f"Unexpected staged link: {path}")
        if not path.is_file():
            continue
        relative = path.relative_to(site)
        require(not {".hermes", ".workbuddy", ".git", "scripts", "staging", "_preview"}.intersection(
                    part.casefold() for part in relative.parts[:-1]),
                f"Internal directory staged: {relative}")
        require(path.suffix.lower() not in {".py", ".md", ".zip"} and path.name != ".git",
                f"Internal file staged: {path.name}")
        total += path.stat().st_size
    require(not check_size or total <= MAX_BYTES, f"Release exceeds 1000 MiB ({total} bytes)")
    print(f"Staged file bytes: {total} / {MAX_BYTES}")


# These bundled scripts still use fixed migration tags in source HTML. Stamp the
# isolated reader copies only. The index generator and the withdrawn notice own
# their original references, and the release workflow can write indexes back.
READER_SCRIPTS = ("read-aloud", "listen", "reader-events", "term-lookup")
RETRY_FILE = "js/read-aloud-fallback.js"
RETRY_HANDLER = ("this.onerror=null;const retry=document.createElement('script');"
                 f"retry.src='/{RETRY_FILE}?v=VERSION';this.after(retry)")
STAGED_RETRY = re.compile(re.escape(RETRY_HANDLER).replace("VERSION", "[0-9a-f]{12}"))


class ReaderScripts(HTMLParser):
    """Locate real script attributes without reserializing any other markup."""

    def __init__(self, page, versions):
        super().__init__(convert_charrefs=False)
        self.versions = versions
        self.starts = [0] + [m.end() for m in re.finditer("\n", page)]
        self.edits = []
        self.retry = False
        self.feed(page)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag != "script":
            return
        values = dict(attrs)
        src = values.get("src") or ""
        if not src.startswith("/js/"):
            return
        path = urlsplit(src).path
        if path not in self.versions:
            return
        raw = self.get_starttag_text()
        line, col = self.getpos()
        offset = self.starts[line - 1] + col
        require(re.fullmatch(re.escape(path) + r"(?:\?v=[\w.-]+)?", src),
                f"Unexpected reader script URL: {src}")
        attr = re.search(r"""\ssrc\s*=\s*(['"])(.*?)\1""", raw, re.I)
        require(attr and attr[2] == src, f"Unexpected reader script attribute: {src}")
        self.edits.append((offset + attr.start(2), offset + attr.end(2), self.versions[path]))
        # Changing src on a failed script does not start another load. Insert a
        # fresh script once, and use the same event-safe player on both paths.
        handler = values.get("onerror") or ""
        if "/js/listen.js" in handler or RETRY_FILE in handler:
            legacy = re.fullmatch(r"this\.onerror=null;this\.src='/js/listen\.js(?:\?v=[\w.-]+)?'", handler)
            require(path == "/js/read-aloud.js" and (legacy or STAGED_RETRY.fullmatch(handler))
                    and raw.count(handler) == 1 and sum(k == "onerror" for k, _ in attrs) == 1,
                    "Unexpected narration fallback")
            start = offset + raw.index(handler)
            version = self.versions[path].split("?v=")[1]
            self.edits.append((start, start + len(handler), RETRY_HANDLER.replace("VERSION", version)))
            self.retry = True


def version_readers(site):
    versions = {}
    for name in READER_SCRIPTS:
        path = site / "js" / f"{name}.js"
        require(path.is_file() and not path.is_symlink(), f"Invalid reader script: {name}")
        url = "/" + path.relative_to(site).as_posix()
        versions[url] = url + "?v=" + hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    documents = references = retries = 0
    for path in sorted(site.rglob("*.html")):
        relative = path.relative_to(site).as_posix()
        if relative == "posts/" + HOLD:
            continue
        require(not path.is_symlink(), f"Unexpected reader link: {relative}")
        page = path.read_bytes().decode("utf-8")
        if relative in GENERATED:
            # A generated listing never reads an article, narrates it, or emits
            # article-to-episode events. Fail if that boundary ever changes.
            require(not re.search(r'<article\b(?:(?!</article>).)*?\bdata-term-lookup\b|/js/(?:read-aloud(?:-fallback)?|listen)\.js',
                                  page, re.I | re.S),
                    f"Reader markup in writeback index: {relative}")
            continue
        updated = page
        scripts = ReaderScripts(page, versions)
        retries += scripts.retry
        for start, end, url in sorted(scripts.edits, reverse=True):
            if page[start:end] != url:
                updated = updated[:start] + url + updated[end:]
                references += 1
        if page != updated:
            path.write_bytes(updated.encode("utf-8"))
            documents += 1
    if retries:
        # Never check in a duplicate player or re-enable the legacy listen.js.
        retry = site / RETRY_FILE
        require(not retry.is_symlink(), "Invalid narration fallback link")
        shutil.copyfile(site / "js/read-aloud.js", retry)
    print(f"Reader cache: {references} references in {documents} staged pages, {retries} with retry")
    return documents, references


def release(site, manifest):
    require(not (site / ".git").exists() and site != SOURCE and SOURCE not in site.parents,
            "Use an isolated filtered staging directory outside the source checkout")
    require(site not in manifest.parents and not manifest.exists(), "Manifest must be new and outside the site")
    alias = site / "feed.xml"
    if alias.is_symlink():
        require(os.readlink(alias) == "rss.xml", "Invalid feed.xml alias")
    else:
        require(alias.read_bytes() in (b"rss.xml", (site / "rss.xml").read_bytes()), "Invalid feed.xml copy")
    validate_package(site, check_size=False)
    require(not (site / RETRY_FILE).exists(), "Narration fallback is reserved for build output")
    posts = inventory(site, registry(), datetime.now(ZoneInfo("Asia/Shanghai")).date())
    with TemporaryDirectory(dir=site.parent) as tmp:
        work = Path(tmp)
        if any((site / "podcast").glob("ep*.part*.mp3")):
            script = "podcast/scripts/assemble-parts.py"
            (work / script).parent.mkdir(parents=True)
            shutil.copyfile(SOURCE / script, work / script)
            for part in (site / "podcast").glob("ep*.part*.mp3"):
                shutil.copyfile(part, work / "podcast" / part.name)
                part.unlink()
            run_in(work, script)
            for audio in (work / "podcast").glob("ep*.mp3"):
                if re.fullmatch(r"ep\d+\.mp3", audio.name):
                    shutil.copyfile(audio, site / "podcast" / audio.name)
            shutil.rmtree(work / "podcast")
        outputs = rebuild(site, work, posts)
    if alias.is_symlink():
        alias.unlink()
    shutil.copyfile(site / "rss.xml", alias)  # Also handles checkouts with core.symlinks=false.
    version_readers(site)
    # Only the isolated Pages output is packed. Source HTML, indexes and writeback stay separate.
    subprocess.run([sys.executable, "-B", str(SOURCE / "scripts/library_pack.py"), str(site)], check=True)
    validate_package(site)
    subprocess.run([sys.executable, "-B", str(SOURCE / "scripts/ask_ollie_catalog.py"), str(site)], check=True)
    manifest.write_text("".join(f"{name}\n" for name in outputs), encoding="utf-8")
    print(f"PASS: two identical builds, {len(outputs)} allowlisted changes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, help="Filtered staging directory")
    parser.add_argument("manifest", type=Path, help="New file listing approved generated changes")
    args = parser.parse_args()
    release(args.site.resolve(), args.manifest.resolve())
