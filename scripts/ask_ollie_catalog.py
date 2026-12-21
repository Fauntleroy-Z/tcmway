"""Check the static Ask Ollie catalog against reviewed public article sections.

Only link labels, public URLs and public-content digests are kept here. The
private review ledger and licensed excerpt samples never enter the catalog.
"""
from __future__ import annotations

import argparse
import hashlib
import html
from pathlib import Path
from urllib.parse import urlsplit
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SNOW = "posts/78-major-snow.html"
WINTER = "posts/80-dongzhi.html"
CATALOG = "ask-ollie/index.html"
ORIGIN = "https://tcmway.net/"
HKO = "https://www.hko.gov.hk/en/gts/time/24solarterms.htm"
HKO_2026 = "https://www.hko.gov.hk/en/gts/astron2026/files/2026SolarTerms24.pdf"
PALACE = "https://www.dpm.org.cn/journal_detail/246215.html"
BEGIN = "<!-- ASK OLLIE CATALOG -->"
END = "<!-- END ASK OLLIE CATALOG -->"

# Public question labels and source scope. FAQ responses remain on the article.
ITEMS = (
    ("translation", SNOW, "snow calendar", "Calendar terms",
     "What is the difference between Major Snow, Heavy Snow, and Daxue?",
     "FAQ", ((SNOW, HKO, "Hong Kong Observatory · Solar term names and longitudes"),),
     "The observatory table supplies the astronomical reference; the article explains the English names."),
    ("longitude", SNOW, "snow calendar", "Calendar & astronomy",
     "Why does Major Snow begin at 255°?",
     "Article section", ((SNOW, HKO, "Hong Kong Observatory · Solar term names and longitudes"),),
     "Look for Heavy Snow in the observatory table. The article explains how to read the angle."),
    ("minor-term", SNOW, "snow calendar", "Calendar terms",
     "Why does the Hong Kong Observatory list Heavy Snow under a Minor Solar Term column?",
     "FAQ", ((SNOW, HKO, "Hong Kong Observatory · Major and minor solar terms"),),
     "Read the table alongside the article’s terminology explanation."),
    ("lunisolar", SNOW, "snow calendar", "Calendar & astronomy",
     "Why do the solar terms appear alongside lunar dates on the calendar?",
     "FAQ", ((SNOW, HKO, "Hong Kong Observatory · Solar terms and lunar months"),),
     "Calendar background and the article’s explanation of the two calculations."),
    ("first-petal", WINTER, "dongzhi calendar", "Calendar & astronomy",
     "Why can Dongzhi fall on two different calendar dates?",
     "Article section", ((WINTER, HKO_2026, "Hong Kong Observatory · 2026 solar terms (PDF)"),),
     "The linked table is for 2026. Check the year and time zone in the article."),
    ("lunar-date", WINTER, "dongzhi calendar", "Calendar & astronomy",
     "Is Dongzhi always on the same lunar date?",
     "FAQ", ((SNOW, HKO, "Hong Kong Observatory · Solar terms and lunar months"),
             (WINTER, HKO_2026, "Hong Kong Observatory · 2026 example (PDF)")),
     "Use the general table for the calendar system and the 2026 table for that year’s example."),
    ("calligraphy", WINTER, "dongzhi chart", "Historical custom",
     "Why does the winter chart have 81 petals?",
     "Article section", ((WINTER, PALACE, "Palace Museum · Historical winter charts"),),
     "The museum describes historical chart designs; the article provides cultural context."),
    ("counting", WINTER, "dongzhi chart", "Article guidance",
     "How can I make a winter chart on paper?",
     "Article section", ((WINTER, PALACE, "Palace Museum · Historical background"),),
     "The paper activity is the author’s suggestion, with dates for winter 2026–27 in China. The museum documents historical designs."),
    ("missed-day", WINTER, "dongzhi chart", "Article guidance",
     "What should I do if I miss a day on my chart?",
     "FAQ", ((WINTER, PALACE, "Palace Museum · Historical background"),),
     "The practical suggestion belongs to the article. The museum reference documents the tradition."),
    ("hemisphere", WINTER, "dongzhi chart", "Article guidance",
     "How can I start a winter chart if I live in another part of the world?",
     "FAQ", ((WINTER, PALACE, "Palace Museum · Historical background"),),
     "The article discusses personal start dates. The museum describes the historical custom."),
)

# Match complete phrases only. The archive uses the same reviewed titles and IDs as Ask.
ARCHIVE_PHRASES = {
    "translation": ("major snow", "heavy snow", "daxue", "da xue", "大雪"),
    "longitude": ("255 degrees", "255°", "solar longitude", "大雪黄经"),
    "minor-term": ("minor solar term", "minor solar terms"),
    "lunisolar": ("lunisolar", "lunar calendar", "solar terms and lunar dates"),
    "first-petal": ("dongzhi", "dong zhi", "冬至", "winter solstice", "winter solstice date",
                    "time zone", "time zones", "dongzhi date", "is the winter solstice always december 21",
                    "冬至日期", "冬至是哪天", "冬至是几号"),
    "lunar-date": ("lunar date", "dongzhi lunar date", "冬至农历", "冬至农历日期"),
    "calligraphy": ("81 petals", "winter chart", "nine nines", "九九消寒图", "数九",
                    "八十一瓣", "jiujiu xiaohantu", "why are there 81 petals",
                    "how many petals are on a winter chart"),
    "counting": ("paper chart", "make a winter chart", "winter chart on paper",
                 "make a paper chart", "draw a winter chart", "make a paper winter chart",
                 "make a winter chart on paper", "制作消寒图", "纸质消寒图", "消寒图怎么画", "怎样画消寒图"),
    "missed-day": ("missed a day", "miss a day", "missed a petal", "漏涂一天"),
    "hemisphere": ("southern hemisphere", "start a winter chart", "南半球"),
}

# SHA-256 of the reviewed public paragraphs / sources blocks, independent of
# page templates and reader UI. Changes require an explicit re-review.
PINS = {
    ('posts/78-major-snow.html', 'longitude'): 'c87de74129023e1a31312d9cc339f060e9d4cf4807ff3389b2a81a786b6f1b75',
    ('posts/80-dongzhi.html', 'counting'): 'd4ca5d8deafbf624dcde8779067d8a403993bd80aef53d4df0aa81f918fa93f6',
    ('posts/78-major-snow.html', 'lunisolar'): '012fdc507242560f1d46ad819fcc7baa41b17b407f48753869bb02168f7131fd',
    ('posts/78-major-snow.html', 'minor-term'): 'cb564a3fb73c949d3ebeb5670c80d2535bb2d1953fc22925a0e4f3db20f0ae4a',
    ('posts/78-major-snow.html', 'sources'): 'a72a945750d849448ad3bff587ba7b7bf40c7f102c3ec21075c7956d7f8c0c3b',
    ('posts/78-major-snow.html', 'translation'): '3e9196c2f7bb8f180409bc809a102886b6d9a4772937f6193bcad87550b8ab44',
    ('posts/80-dongzhi.html', 'calligraphy'): '9be3adb85f4e1f30d81fff051b9913753f42f0f9b7defa47b218a1d27b4a0b44',
    ('posts/80-dongzhi.html', 'first-petal'): '99edcb6302494ba91a9214b93db4cb29ab2af2ba7d9faadf2f55da8b6d8bd6df',
    ('posts/80-dongzhi.html', 'hemisphere'): '848e3c4c4ab6ab56bca912acb3e09e8dc480cf811918d9ff73343c346ea603fd',
    ('posts/80-dongzhi.html', 'lunar-date'): '53ad32dbfc35121be4c2b71048c583ca0888b010ee5ab0f60b6d84026c807d97',
    ('posts/80-dongzhi.html', 'missed-day'): 'c97ffb8dfab535bc4b37ed0313b91650fae77e6da88edd2c78cf04c71608e465',
    ('posts/80-dongzhi.html', 'sources'): '1faa9d700d4b4091ee9af2f501abf0235815b5115eb7521038b2964d9467ea15',
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def section(text, anchor):
    require(len(re.findall(r'\bid="' + re.escape(anchor) + r'"', text)) == 1,
            f"Missing or duplicate anchor: {anchor}")
    h = re.search(r'<(h[23])\b[^>]*\bid="' + re.escape(anchor) + r'"[^>]*>.*?</\1>', text, re.S)
    require(h, f"Missing section heading: {anchor}")
    tail = text[h.end():]
    if h[1] == "h3":
        stop = tail.find("</div>")
    elif anchor == "sources":
        end = tail.find("</ul>")
        stop = end + len("</ul>") if end >= 0 else -1
    else:
        nxt = re.search(r"<h2\b", tail)
        stop = nxt.start() if nxt else -1
    require(stop >= 0, f"Missing section boundary: {anchor}")
    block = text[h.start():h.end() + stop]
    require(anchor == "sources" or "<p>" in block, f"Empty section: {anchor}")
    return block


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def source_heading(block):
    h = re.match(r"<h[23]\b[^>]*>(.*?)</h[23]>", block, re.S)
    require(h, "Missing heading")
    return html.unescape(re.sub(r"<[^>]+>", "", h[1])).strip()


def public_text(site, path):
    require(path in (SNOW, WINTER), "Source outside the reviewed scope")
    source = site / path
    require(source.is_file() and not source.is_symlink(), f"Missing source: {path}")
    text = source.read_text(encoding="utf-8")
    for tag in re.findall(r"<meta\b[^>]*>", text, re.I):
        if re.search(r"""\bname=["']robots["']""", tag, re.I):
            require(not re.search(r"""\bcontent=["'][^"']*\bnoindex\b""", tag, re.I),
                    f"Source is noindex: {path}")
    require(text.count('<link rel="canonical" href="' + ORIGIN + path + '">') == 1,
            f"Canonical differs: {path}")
    return text


def render_archive_questions():
    require(set(ARCHIVE_PHRASES) == {row[0] for row in ITEMS}, "Archive phrases out of sync")
    links = []
    for anchor, path, _, _, question, *_ in ITEMS:
        aliases = html.escape("|".join(ARCHIVE_PHRASES[anchor]))
        links.append(
            f'<a href="/ask-ollie/#{anchor}" data-story="/{path}" data-aliases="{aliases}" hidden>'
            f'{html.escape(question)}</a>'
        )
    return (
        '<section id="archive-questions" aria-labelledby="question-heading" hidden>\n'
        '<h2 id="question-heading">Ask Ollie</h2>\n'
        + "\n".join(links) + "\n</section>"
    )


def render_catalog():
    escape = html.escape
    parts = []
    for anchor, path, topics, kind, question, origin, refs, scope in ITEMS:
        story = {SNOW: "Major Snow", WINTER: "Dongzhi"}[path]
        references = []
        seen = set()
        for source_path, url, label in refs:
            references.append(f'<li><a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(label)}</a></li>')
            if source_path != path and source_path not in seen:
                references.append(f'<li><a href="/{source_path}#sources">Related article’s source list</a></li>')
                seen.add(source_path)
        action = "Read answer in article" if origin == "FAQ" else "Read original section"
        parts.append(
            f'<article class="ask-card" id="{anchor}" tabindex="-1" data-topics="{topics}" data-question="{anchor}">\n'
            f'<p class="ask-kind">{story} · {kind}</p>\n'
            f'<h2>{escape(question)}</h2>\n'
            f'<div class="ask-actions"><a class="pill ask-original" href="/{path}#{anchor}">{action}</a></div>\n'
            f'<details class="ask-sources"><summary>View references</summary>\n'
            f'<p>{escape(scope)}</p><ul>{"".join(references)}'
            f'<li><a href="/{path}#sources">Sources in this article</a></li></ul></details>\n'
            '</article>')
    return "\n".join(parts)


def verify(site):
    page = site / CATALOG
    archive = (site / "archive.html").read_text(encoding="utf-8")
    if not page.exists():
        require('/ask-ollie/#' not in archive, "Dangling Ask Ollie entry: archive")
        # Deliberate removal is safe only when all entry links are removed too.
        for path in ("library/index.html", SNOW, WINTER):
            f = site / path
            require(not f.exists() or 'href="/ask-ollie/"' not in f.read_text(encoding="utf-8"),
                    f"Dangling Ask Ollie entry: {path}")
        return
    require(render_archive_questions() in archive and archive.count('/ask-ollie/#') == len(ITEMS),
            "Archive differs from reviewed question map")
    require(not page.is_symlink(), "Catalog is a symlink")
    text = page.read_text(encoding="utf-8")
    require('<meta name="robots" content="noindex,nofollow">' in text, "Catalog must be noindex")
    require(text.count(BEGIN) == text.count(END) == 1, "Catalog marker missing")
    require(text.split(BEGIN)[1].split(END)[0].strip() == render_catalog(), "Catalog differs from reviewed link map")
    require(re.search(r"<(?:form|input|textarea)\b", text, re.I) is None, "Unexpected free-text input")
    require('/js/tcm-measure.js' not in text and '/js/reader-events.js' not in text, "Unexpected tracking")
    root_links = {x.text for x in ET.parse(site / "sitemap.xml").findall(".//{*}loc")}
    rss_links = [x.findtext("link") for x in ET.parse(site / "rss.xml").findall("./channel/item")]
    require(not any(urlsplit(u or "").path.startswith("/ask-ollie") for u in list(root_links) + rss_links),
            "Catalog entered public indexes")
    require("ask-ollie/" not in (site / "llms.txt").read_text(encoding="utf-8"), "Catalog entered llms.txt")
    sources = {path: public_text(site,path) for path in (SNOW,WINTER)}
    for path in sources:
        url = ORIGIN + path
        require(url in root_links and rss_links.count(url) == 1, f"Source withdrawn or unlisted: {path}")
        require('href="/ask-ollie/"' in sources[path], f"Article entry missing: {path}")
    require('href="/ask-ollie/"' in (site / "library/index.html").read_text(encoding="utf-8"),
            "Library entry missing")
    require(len({item[0] for item in ITEMS}) == len(ITEMS), "Duplicate question ID")
    expected = {(path,anchor) for anchor,path,*_ in ITEMS} | {(path,"sources") for path in sources}
    require(set(PINS) == expected, "Public source pins incomplete")
    for path,anchor in expected:
        require(digest(section(sources[path],anchor)) == PINS[path,anchor],
                f"Reviewed source changed: {path}#{anchor}")
    for anchor,path,topics,kind,question,origin,refs,scope in ITEMS:
        require(text.count(f'id="{anchor}"') == 1, f"Duplicate question anchor: {anchor}")
        if origin == "FAQ":
            require(source_heading(section(sources[path],anchor)) == question, f"FAQ title changed: {anchor}")
        for source_path,url,_ in refs:
            links = [html.unescape(x) for x in re.findall(r'<a\b[^>]*href="([^"]+)"', section(sources[source_path],"sources"))]
            require(url in links, f"Source reference not cited: {anchor}")
    print(f"Ask Ollie gate PASS: {len(ITEMS)} question routes, {len(PINS)} reviewed section pins, original citations and noindex")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, help="Filtered staging directory")
    args = parser.parse_args()
    verify(args.site.resolve())
