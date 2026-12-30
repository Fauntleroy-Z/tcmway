#!/usr/bin/env python3
"""Regenerate archive.html + category pages + homepage counts from posts directory.
Run after every new article push. No hardcoded numbers.
"""
import os, re, glob, json
from datetime import datetime
from xml.sax.saxutils import escape as xml_escape

BLOG = os.environ.get("GITHUB_WORKSPACE", os.path.expanduser("~/tcmway-blog"))
POSTS_DIR = os.path.join(BLOG, "posts")
CAT_DIR = os.path.join(BLOG, "category")

# ─── Category Definitions ───
CATEGORIES = {
    "foundations": {
        "name": "Foundations",
        "subtitle": "基础概念",
        "desc": "Qi, Yin-Yang, Five Elements, diagnosis — the building blocks of classical Chinese medicine.",
        "slugs": [
            "01-why-i-share", "02-exhausted-after-sleep", "03-qi-is-not-magic",
            "04-traffic-jam", "07-six-signs-of-health", "13-medicine-character",
            "14-ten-questions", "15-your-tongue-knows", "16-yin-yang-not-good",
            "17-five-elements-not", "18-your-body-is-a-kingdom", "19-jing-qi-shen",
            "33-how-ancient-china", "34-eat-with-the-sun", "35-the-season-your-body",
            "36-surviving-the-hottest", "37-move-like-water", "38-the-one-ingredient",
            "39-what-tcm-can-learn", "40-spring-neijing-reinvention",
            "41-why-the-ancients-said", "42-the-season-of-letting-go",
            "44-li-qiu", "45-san-fu-tian", "46-why-your-acupuncturist",
            "47-moxibustion-vs", "48-what-are-meridians", "49-chu-shu",
            "50-the-yellow-emperors", "51-the-physics-of-acupuncture",
            "52-baduanjin-and-blood-pressure", "53-white-dew",
            "54-reading-the-tongue",
            "55-he-gu-li4", "56-does-burning-weeds-work",
            "57-gui-zhi-cinnamon-twig", "58-why-grief-lives-in-your-lungs",
            "59-gua-sha-isnt-just-a-beauty-hack",
            "60-the-8-extraordinary-vessels",
            "61-are-you-wood-fire-earth-metal-or-water",
            "62-how-to-explain-moxibustion",
            "63-overthinking-is-a-spleen-problem",
            "64-shen-hun-po-tcm-map-of-the-mind",
            "65-your-insomnia-has-a-type-a-tcm-field-guide",
            "66-what-classical-chinese-medicine-means-by-escorting-out-an-illness",
            "67-frosts-descent-the-last-15-days-of-autumn",
            "68-appetite-is-your-body-health-barometer",
            "69-cold-feet-more-than-poor-circulation",
            "70-blood-is-not-just-red-liquid",
            "71-your-poop-is-a-morning-report",
            "72-the-kidney-essence-bank",
            "73-at-the-wrist-tcm-pulse-reading",
            "81-listening-and-smelling",
            "74-minor-snow",
            "78-major-snow", "79-jin-and-ye", "80-dongzhi", "82-xiaohan", "83-four-examinations",
            "75-the-six-channels-are-not-a-disease-timeline",
            "fn01-drink-more-hot-water",
            "fn02-chu-shu-end-of-heat",
            "fn05-cupping-isnt-bruising", "fn06-your-spice-rack",
            "fn07-dont-zip-up-yet"
        ]
    },
    "taiyang": {
        "name": "Cold & Defense",
        "subtitle": "太阳 · Taiyang",
        "desc": "Wind-cold, fever, the body's surface — the first line of defense.",
        "slugs": [
            "08-why-cold-hands", "09-six-layer-defense", "11-cold-is-never-just",
            "22-wind-cold-is-not", "76-taiyang-and-wei-qi"
        ]
    },
    "yangming": {
        "name": "Heat & Digestion",
        "subtitle": "阳明 · Yangming",
        "desc": "Internal Heat · Dampness · Fever",
        "slugs": [
            "06-that-heavy-feeling", "23-your-fever-might", "25-yangming-fire",
            "fn04-shang-huo-the-fire", "77-yangming-heat-digestion-foundations"
        ]
    },
    "shaoyang": {
        "name": "Balance & Emotions",
        "subtitle": "少阳 · Shaoyang",
        "desc": "Stuck Qi · Liver · Emotions",
        "slugs": [
            "05-body-clock", "10-stop-feeding", "12-liver-rules",
            "21-stop-fighting-start-warming", "24-when-your-body", "32-your-anxiety-is-not",
            "fn03-is-your-body-breaking-down"
        ]
    },
    "six-stages": {
        "name": "Six Stages Deep Dive",
        "subtitle": "",
        "desc": "",
        "slugs": [
            "20-what-zhang-zhongjing", "26-when-food-stops", "27-the-most-dangerous",
            "28-yang-tonics", "29-the-fire-inside", "30-when-the-body-reaches",
            "31-how-a-cold-becomes"
        ],
        "archive_only": True
    }
}

# ─── Scan All Articles ───
def sitemap_modified_date(html, published_date, today):
    """Use the article's declared revision date when it is valid."""
    for block in re.findall(
        r'<script\b[^>]*\btype=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        re.I | re.S,
    ):
        try:
            schema = json.loads(block)
        except json.JSONDecodeError:
            continue
        if not isinstance(schema, dict) or schema.get("@type") not in ("Article", "BlogPosting"):
            continue
        raw_date = schema.get("dateModified")
        if not isinstance(raw_date, str):
            continue
        try:
            modified_date = datetime.fromisoformat(raw_date.replace("Z", "+00:00")).date()
        except ValueError:
            continue
        if published_date <= modified_date <= today:
            return modified_date
    return published_date


def scan_articles():
    articles = {}
    fn_counter = 200  # FN 短文伪编号起始（不占长文编号，archive 显示 FN01/FN02...）
    for f in sorted(glob.glob(os.path.join(POSTS_DIR, "*-*.html"))):
        prefix = os.path.basename(f).split("-")[0]
        if prefix.lower().startswith("fn"):
            fn_counter += 1
            num = fn_counter
            display = f"FN{int(prefix[2:]):02d}"
            is_note = True
        else:
            num = int(prefix)
            display = str(num)
            is_note = False
        with open(f) as fh:
            html = fh.read()
        # Trust gate: noindex pages stay publicly accessible for transparency,
        # but must not be re-added to archive, categories, homepage, or RSS.
        if re.search(
            r'<meta\s+name=["\']robots["\']\s+content=["\'][^"\']*\bnoindex\b',
            html,
            re.I,
        ):
            print(f"  ⏭ 跳过编辑复审中的 noindex 文章: {os.path.basename(f)}")
            continue
        # 2026-08-27 修复：h1 内含 <br> 时旧正则 `([^<]+)` 匹配失败，
        # 会回退取到第一个 h2（章节小标题），导致 archive 显示错误标题。
        # 改以 <title> 标签为索引标题源（archive/RSS/分类页三者一致）；
        # 无 <title> 时回退到 h1 去标签文本。
        tmatch = re.search(r'<title>(.*) — TCM Way</title>', html, re.S)
        if tmatch:
            title = tmatch.group(1).strip()
        else:
            hmatch = re.search(r'<article>.*?<h1>(.*?)</h1>', html, re.S) or re.search(r'<h2>(.*?)</h2>', html)
            title = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', hmatch.group(1))).strip() if hmatch else "Untitled"
        # 2026-10-13 修复（GM 巡检）：部分旧文 meta 用字面 "·" 而非 &middot;，
        # 旧解析 split("&")[0] 得到 "July 2, 2026 · By Ollie" → strptime 失败 →
        # date_obj 兜底 1970-01-01，RSS/首页 Recent 排序错位（实测 7 篇：
        # 08/09/10/20/21/22/33）。改为优先提取行首 "Month D, YYYY"，
        # 顺带消灭 archive 卡片 "· By Ollie" 的显示不一致。
        date = re.search(r'class="meta">\s*([A-Z][a-z]+ \d{1,2}, \d{4})', html) or re.search(r'class="meta">([^<]+)', html)
        # 2026-08-27：分类页卡片 desc 复用文章 meta description（与手写卡片口径一致）
        mdesc = re.search(r'<meta name="description" content="(.*?)">', html, re.S)
        desc = mdesc.group(1).strip() if mdesc else ""
        # 2026-08-19：正文词数（reading time 用，220 wpm）
        mbody = re.search(r'<article>(.*?)</article>', html, re.S)
        body_content = mbody.group(1) if mbody else html
        body_content = re.sub(r'<div class="reader-(?:context|tools)">.*?</div>', ' ', body_content, flags=re.S)
        # The optional reading aids must not change the story's word count or opening.
        if 'data-reader-extra' in body_content:
            body_content = re.sub(
                r'<(aside|section|nav)\b[^>]*\bdata-reader-extra\b[^>]*>.*?</\1>',
                ' ', body_content, flags=re.S)
            body_content = body_content.replace('<div id="story" class="ollie-take-badge">', '<div class="ollie-take-badge">')
        plain = re.sub(r'<[^>]+>', ' ', body_content)
        wc = len(plain.split())
        # 2026-08-21：首页 excerpt 取文章正文开头文本（剔除 meta/last-updated，
        # 兼容历史文章正文无 <p> 包裹的情况；截 150 字符）
        excerpt = ""
        if mbody:
            body_txt = re.sub(
                r'<div class="meta">.*?</div>|<div class="last-updated".*?</div>',
                " ",
                body_content,
                flags=re.S,
            )
            body_txt = re.sub(r'<h1>.*?</h1>|<h2>.*?</h2>', " ", body_txt, flags=re.S)
            body_txt = re.sub(r'<span class="note-badge">.*?</span>|<div class="ollie-take-badge">.*?</div>', " ", body_txt, flags=re.S)
            body_txt = re.sub(r'<[^>]+>', " ", body_txt)
            excerpt = re.sub(r'\s+', " ", body_txt).strip()[:150]
        articles[num] = {
            "num": num,
            "display": display,
            "file": os.path.basename(f),
            "title": title,
            "date": date.group(1).split("&")[0].strip() if date else "",
            "wc": wc,
            "excerpt": excerpt,
            "desc": desc or excerpt,
            "is_note": is_note,
        }
        try:
            articles[num]["date_obj"] = datetime.strptime(articles[num]["date"], "%B %d, %Y")
        except (ValueError, TypeError):
            print(f"  ⚠️  日期解析失败，按 1970-01-01 兜底（会错位 RSS/首页 Recent 排序）: {os.path.basename(f)} raw={articles[num]['date']!r}")
            articles[num]["date_obj"] = datetime(1970, 1, 1)
        # 2026-08-26 根除：未来日期（Asia/Shanghai）文章不进入任何索引，
        # 防止未确认/未到发布日的文章被 deploy 带上线（#50/#51 事故复盘）
        try:
            from zoneinfo import ZoneInfo
            _today = datetime.now(ZoneInfo("Asia/Shanghai")).date()
        except Exception:
            _today = datetime.now().date()
        if articles[num]["date_obj"].date() > _today:
            print(f"  ⏭ 跳过未来日期文章（未到发布日）: {os.path.basename(f)} ({articles[num]['date']})")
            del articles[num]
            continue
        articles[num]["sitemap_lastmod"] = sitemap_modified_date(
            html, articles[num]["date_obj"].date(), _today
        )
    return articles


def reading_time(wc: int) -> int:
    """220 wpm 四舍五入取整，最低 1 分钟。"""
    return max(1, round(wc / 220))

# ─── Assign Categories ───
def assign_categories(articles):
    cat_map = {cat: [] for cat in CATEGORIES}
    uncategorized = {}

    for num, art in articles.items():
        matched = False
        for cat, info in CATEGORIES.items():
            for slug in info["slugs"]:
                if slug in art["file"]:
                    cat_map[cat].append(num)
                    matched = True
                    break
            if matched:
                break
        if not matched:
            uncategorized[num] = art

    return cat_map, uncategorized

# ─── Generate Archive ───
# Search spellings not always present in English headlines or summaries.
ARCHIVE_TERMS = {
    "05": "waking at 3am",
    "09": "Shanghan Lun six stages",
    "16": "yinyang",
    "17": "wu xing five phases",
    "19": "san bao",
    "20": "Shanghan Lun",
    "36": "da shu solar term",
    "44": "li qiu solar term",
    "45": "san fu tian",
    "49": "chu shu solar term",
    "50": "Huangdi Neijing Huang Di Nei Jing",
    "52": "ba duan jin eight brocades",
    "53": "bai lu solar term",
    "55": "he gu LI 4",
    "57": "gui zhi",
    "67": "shuang jiang solar term",
    "70": "xue",
    "74": "xiao xue solar term",
    "75": "Shang Han Lun six stages",
    "76": "tai yang wei qi",
    "77": "yang ming constipation",
    "78": "da xue solar term 大雪 255 degrees",
    "79": "jin ye Ling Shu 津液",
    "81": "wen zhen wén zhěn wèn zhěn 闻诊 聞診 问诊 問診",
    "80": "dong zhi winter solstice solar term 冬至 winter chart nine nines 数九 81 petals 八十一瓣 jiujiu xiaohantu 九九消寒图",
}


def generate_archive(articles, cat_map, uncategorized=None):
    from html import escape, unescape
    from pathlib import Path
    from runpy import run_path

    # The cron wrapper can resolve "scripts" to a different package.
    source = Path(__file__).resolve().parent / "scripts" / "ask_ollie_catalog.py"
    catalog = run_path(str(source))
    # Ship only fixed lookup forms. Definitions and source lists stay in the guide.
    entries = run_path(str(source.with_name("term_entries.py")))["ENTRIES"]
    term_index = escape(json.dumps(
        [[e.key, e.name, e.han, e.reading, e.aliases, e.post.lstrip("0")] for e in entries],
        ensure_ascii=False, separators=(",", ":")))
    questions = ""
    if (Path(BLOG) / catalog["CATALOG"]).is_file():
        questions = catalog["render_archive_questions"]()
    uncategorized = uncategorized or {}
    header = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<link rel="icon" type="image/png" sizes="32x32" href="/images/brand/favicon.png">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>All Articles — TCM Way</title>
<meta name="description" content="Browse all articles from TCM Way — articles on classical Chinese medicine, organized by category.">
<meta property="og:title" content="All Articles — TCM Way">
<meta property="og:description" content="Browse all articles from TCM Way, organized by category.">
<meta property="og:image" content="https://tcmway.net/images/brand/og-card.png">
<meta property="og:url" content="https://tcmway.net/archive.html">
<meta property="og:type" content="website">
<meta property="og:site_name" content="TCM Way">
<meta name="twitter:card" content="summary">
<link rel="canonical" href="https://tcmway.net/archive.html">
<link rel="alternate" type="application/rss+xml" title="TCM Way RSS Feed" href="https://tcmway.net/rss.xml">
<link rel="stylesheet" href="/assets/journal/theme.css">
<link rel="stylesheet" href="/assets/journal/archive.css?v=20261227-m1">
<noscript><style>.archive-library .archive-filters { display: none; }</style></noscript>
<link rel="stylesheet" href="/css/term-lookup.css?v=1">
<script type="application/ld+json">
{"@context":"https://schema.org","@graph":[{"@type":"WebSite","name":"TCM Way","url":"https://tcmway.net/","description":"Ancient wisdom, modern life — classical Chinese medicine translated for the modern mind."},{"@type":"Organization","name":"TCM Way","url":"https://tcmway.net/","logo":"https://tcmway.net/images/brand/logo-tcmway-header.png"}]}
</script>
<link rel="stylesheet" href="/css/mobile-accessibility.css?v=20261128-skip-link">
<link rel="stylesheet" href="/assets/journal/brand-restoration.css?v=20261213">
<script defer src="/js/terms.js?v=c02b25b57420" fetchpriority="high"></script>
<script defer src="/js/archive-search.js?v=20261227-m1" fetchpriority="high"></script>
<script defer src="/js/tcm-measure.js?v=20261220" data-site-tag="G-G9S528TPWH"></script>
<script defer src="/js/reader-events.js?v=20261222-r1"></script>
<script defer src="/js/term-lookup.js?v=1"></script>
<script defer src="/js/app-navigation.js?v=20261220-r1"></script>
</head>
<body>
<a class="tcm-skip" href="#main-content">Skip to content</a>
<header class="tcm-masthead"><div class="tcm-shell">
<div class="tcm-topline"><a class="tcm-wordmark" href="/" aria-label="TCM Way home"><img src="/images/brand/logo-tcmway-header.png" width="300" height="300" alt="TCM Way — hand-drawn yin-yang pendant and brush lettering"></a>
<nav class="tcm-navigation" aria-label="Primary"><a href="/archive.html" aria-current="page">Archive</a><a href="/start-here.html">Start Here</a><a href="/podcast/">Podcast</a><a href="/about.html"><img width="26" height="26" loading="lazy" src="/images/ollie-mini-80.png" alt=""> About</a></nav></div></div></header>

<main id="main-content" class="archive-library" tabindex="-1">
<h1>Article archive</h1>
<div id="archive-filters" class="archive-filters" role="search" aria-label="Archive search" inert>
  <label>Search articles, questions and terms
    <input id="archive-search" type="search" disabled placeholder="Browse all articles below" data-hint="Try qi, 81 petals or #76" autocomplete="off" spellcheck="false" autocapitalize="off" aria-controls="archive-results archive-questions">
  </label>
  <label>Topic
    <select id="archive-topic" disabled aria-controls="archive-results archive-questions">
      <option value="">All topics</option>
'''
    groups = [(key, info["name"], sorted(cat_map[key]))
              for key, info in CATEGORIES.items() if cat_map.get(key)]
    if uncategorized:
        groups.append(("other", "More Articles", sorted(uncategorized)))
    for key, name, _ in groups:
        header += f'      <option value="{key}">{escape(name)}</option>\n'
    header += f'''    </select>
  </label>
  <button type="button">Clear</button>
</div>
<a data-term-lookup href="/terms/">Look up this term and check sources ↗</a>
<p id="archive-count" class="archive-status" role="status" aria-live="polite" aria-atomic="true">{len(articles)} articles</p>
{questions}
<p id="archive-empty" class="archive-empty" hidden>No matches. Try a broader keyword such as “sleep” or choose All topics.</p>
<div id="archive-results" data-term-index="{term_index}">
'''
    body = ""
    for key, name, nums in groups:
        body += f'<section class="archive-group" data-topic="{key}" aria-labelledby="topic-{key}">\n'
        body += f'<h2 id="topic-{key}">{escape(name)}</h2>\n<ul class="article-list">\n'
        for num in nums:
            art = articles[num]
            number = art.get("display", str(num))
            prefix = art["file"].split("-")[0]
            keywords = escape(unescape(art.get("desc", "")) + " " + ARCHIVE_TERMS.get(prefix, ""))
            badge = '<span class="note-badge">Field Note · </span>' if art.get("is_note") else ""
            label = str(number) if art.get("is_note") else f"#{number}"
            body += (
                f'  <li data-number="{number}" data-keywords="{keywords.strip()}">'
                f'<span class="art-num">{label}</span><span class="art-info">'
                f'<a href="/posts/{escape(art["file"])}">{escape(unescape(art["title"]))}</a>'
                f'<span class="art-date">{badge}{escape(art["date"])} &middot; '
                f'{reading_time(art["wc"])} min read</span></span></li>\n'
            )
        body += '</ul>\n</section>\n'
    body += '</div>\n'

    footer = '''
</main>
<footer class="tcm-footer"><div class="tcm-shell"><span class="tcm-signature">© 2026 TCM Way</span><nav class="tcm-footnav" aria-label="More from TCM Way"><a href="/start-here.html">Start Here</a><a href="/archive.html">Archive</a><a href="/podcast/">All podcast episodes</a><a href="/ollies-corner.html">Ollie’s Corner</a><a href="/about.html">About</a><a href="/subscribe/">Subscribe</a><a href="/editorial-policy.html">Editorial Policy</a><a href="/disclaimer.html">Medical Disclaimer</a><a href="/privacy.html">Privacy</a><a href="/contact.html">Contact</a><a href="/rss.xml">Blog RSS</a><a href="/podcast/feed.xml">Podcast RSS</a></nav></div></footer>
</body>
</html>'''

    return header + body + footer

# ─── Update Homepage Counts ───
def update_homepage(cat_map, articles):
    with open(os.path.join(BLOG, "index.html")) as f:
        html = f.read()

    # --- Category counts ---
    for cat, nums in cat_map.items():
        count = len(nums)
        if cat in CATEGORIES:
            pattern = rf'(<a href="/category/{cat}.html">.*?<div class="card-count">)\d+ articles'
            repl = rf'\g<1>{count} articles'
            html = re.sub(pattern, repl, html, count=1, flags=re.DOTALL)

    total = len(articles)

    # --- Hero card: update to latest article ---
    # 2026-08-20 修复：FN 短文伪编号(200+) > 长文编号，按 max(key) 排序会把短文排在长文前面。
    # 改为按发布日期排序（同日期按伪编号降序兜底）。
    latest_art = max(articles.values(), key=lambda a: (a["date_obj"], a["num"]))
    art = latest_art
    # 2026-08-13 修复：旧逻辑只替换编号前缀（45→46），slug 保留旧文章的，
    # 生成 46-san-fu-tian-... 幽灵链接（#45 实战#46 首页 Latest 404）。
    # 改为整体替换为最新文章的完整文件名。
    hero_pattern = r'(<a href=")posts/[^"]*(" class="hero-card">)'
    html = re.sub(hero_pattern, rf'\g<1>posts/{art["file"]}\2', html)
    hero_title = r'(<div class="hero-title">)[^<]*(</div>)'
    html = re.sub(hero_title, rf'\g<1>{art["title"]}\2', html)
    hero_meta = r'(<div class="hero-meta">)[^<]*(</div>)'
    html = re.sub(hero_meta, rf'\g<1>{art["date"]} &middot; By Ollie &middot; {reading_time(art["wc"])} min read · Read →\2', html)
    if re.search(r'<div class="hero-excerpt">', html):
        hero_excerpt = r'(<div class="hero-excerpt">)[^<]*(</div>)'
        html = re.sub(hero_excerpt, rf'\g<1>{art["excerpt"]}\2', html, count=1)
    else:
        hero_excerpt = r'(<div class="hero-title">[^<]*</div>)(\s*)'
        html = re.sub(hero_excerpt, rf'\g<1>\n    <div class="hero-excerpt">{art["excerpt"]}</div>\2', html, count=1)

    if 'id="latest-articles"' in html:
        from html import escape, unescape
        latest = sorted(articles.values(), key=lambda item: (item["date_obj"], item["num"]), reverse=True)[:5]
        links = [f'<li><a href="/posts/{item["file"]}">{escape(unescape(item["title"]))}</a></li>' for item in latest]
        html = re.sub(r'(<ul id="latest-articles">).*?(</ul>)',
                      lambda match: match[1] + "\n" + "\n".join(links) + "\n" + match[2], html, count=1, flags=re.S)

        # The cover keeps its article/episode pair. Refresh the independent
        # Latest link with the same ordering and escaped text as the list.
        if '<div class="front-latest">' in html:
            new = latest[0]
            banner = (f'<div class="front-latest"><a href="/posts/{new["file"]}">'
                      f'<span>Latest</span><b>{escape(unescape(new["title"]))}</b>'
                      '<i aria-hidden="true">↗</i></a></div>')
            html, count = re.subn(r'<div class="front-latest">.*?</div>', lambda _: banner, html, flags=re.S)
            if count != 1:
                raise ValueError("Expected one current article in the cover")

    # --- Recent posts: rebuild the next 5 after the hero ---
    # The hero owns the latest article. Recent must start at #2 so the same
    # article never appears twice on the homepage.
    recent_nums = [
        a["num"] for a in sorted(
            articles.values(),
            key=lambda a: (a["date_obj"], a["num"]),
            reverse=True,
        )[1:6]
    ]
    recent_pattern = r'(<!-- ═══ RECENT POSTS ═══ -->\n<h2[^>]*>Recent Articles</h2>\n\n).*?(<div class="view-all">)'
    recent_html = '\n'.join([
        (f'<div class="post">\n  <h2><a href="posts/{articles[n]["file"]}"><img src="images/ollie-mini-80.png" width="80" height="80" class="mini-owl" alt="">{articles[n]["title"]}</a></h2>\n'
         + ('  <span class="note-badge">Field Note</span>\n' if articles[n].get("is_note") else '')
         + f'  <div class="date">{articles[n]["date"]} &middot; By Ollie &middot; {reading_time(articles[n]["wc"])} min read</div>\n  <div class="excerpt"><p>{articles[n].get("excerpt", "")}</p></div>\n</div>')
        for n in recent_nums
    ])
    html = re.sub(recent_pattern, rf'\g<1>\n{recent_html}\n\n\2', html, count=1, flags=re.DOTALL)

    # --- View all count ---
    html = re.sub(r'View all \d+ articles', f'View all {total} articles', html)

    with open(os.path.join(BLOG, "index.html"), "w") as f:
        f.write(html)
    return total

# ─── Update Category Pages ───
def update_category_pages(cat_map, articles):
    """只重建分类页的卡片区（2026-08-27 修复：分类页与 archive 不同步）。

    页面骨架（title/meta/h2/intro/nav/footer）为精编内容，保持原样不动；
    卡片区由 CATEGORIES + 各文章 meta description 确定性重建。
    """
    card_pat = re.compile(r'<div class="card">.*</div>\n(?=\s*<p class="back">)', re.S)
    for cat, info in CATEGORIES.items():
        if info.get("archive_only"):
            continue
        path = os.path.join(CAT_DIR, f"{cat}.html")
        if not os.path.exists(path):
            print(f"⚠️  分类页不存在，跳过: {cat}")
            continue
        with open(path, encoding="utf-8") as f:
            html = f.read()
        m = card_pat.search(html)
        if not m:
            print(f"⚠️  未找到卡片区，跳过: {cat}")
            continue
        nums = sorted(cat_map.get(cat, []))
        cards = ""
        for i, num in enumerate(nums):
            art = articles[num]
            desc = art.get("desc") or art.get("excerpt", "")
            indent = "    " if i else ""
            cards += (f'{indent}<div class="card">\n'
                      f'      <h3><a href="/posts/{art["file"]}">{art["title"]}</a></h3>\n'
                      f'      <p class="desc">{desc}</p>\n'
                      f'    </div>\n')
        new_html = html[:m.start()] + cards + html[m.end():]
        with open(path, "w", encoding="utf-8") as f:
            f.write(new_html)
        print(f"✅ category/{cat}.html 卡片区重建 — {len(nums)} cards")


def sync_rss(articles):
    """2026-09-01：RSS 增量补全——发布新文章后 rss.xml 长期漏条目（#50/#51 两次手动补），
    现自动对比 posts/ 与现有 guid，补缺失 item 并按日期倒序重排，更新 lastBuildDate。
    现有 item 的描述保留原样，不覆盖手写内容。"""
    rss_path = os.path.join(BLOG, "rss.xml")
    if not os.path.exists(rss_path):
        print("⚠️  rss.xml not found")
        return
    with open(rss_path, encoding="utf-8") as f:
        rss = f.read()

    head = rss
    items = []
    first = re.search(r'<item>.*?</item>', rss, re.DOTALL)
    if first:
        head = rss[:first.start()]
        items = re.findall(r'<item>.*?</item>', rss, re.DOTALL)

    def xml_escape(s):
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    seen = set()
    out_items = []
    noindex_guids = set()
    for p in glob.glob(os.path.join(POSTS_DIR, "*.html")):
        with open(p, encoding="utf-8") as f:
            html = f.read()
        if re.search(
            r'<meta\s+name=["\']robots["\']\s+content=["\'][^"\']*\bnoindex\b',
            html,
            re.I,
        ):
            noindex_guids.add(f'https://tcmway.net/posts/{os.path.basename(p)}')

    for art in sorted(articles.values(), key=lambda a: (a["date_obj"], a["num"]), reverse=True):
        guid = f'https://tcmway.net/posts/{art["file"]}'
        if guid in seen:
            continue
        seen.add(guid)
        existing = next((it for it in items if f'<guid>{guid}</guid>' in it), None)
        if existing:
            # 2026-10-14（主人批准）：全站日期口径统一为「文章页日期」——
            # 已存在条目保留描述等原样，但 pubDate 一律刷新为页面解析值
            # （修 #31/#33/#34/#36/#59 五篇历史 RSS 与页面不一致；幂等：
            #  页面日期不变时输出不变，本地 cron 与 GitHub Actions 双写不冲突）。
            if art["date_obj"].year > 1970:
                _pd = art["date_obj"].strftime("%a, %d %b %Y 00:00:00 +0800")
                existing = re.sub(r'<pubDate>.*?</pubDate>',
                                  f'<pubDate>{_pd}</pubDate>', existing,
                                  count=1, flags=re.S)
            out_items.append(existing)
            continue
        pd = art["date_obj"].strftime("%a, %d %b %Y 00:00:00 +0800")
        desc = xml_escape(art.get("desc") or art.get("excerpt", "")).strip()
        out_items.append(
            f'  <item>\n'
            f'    <title>{xml_escape(art["title"])}</title>\n'
            f'    <link>{guid}</link>\n'
            f'    <description>{desc}</description>\n'
            f'    <pubDate>{pd}</pubDate>\n'
            f'    <guid>{guid}</guid>\n'
            f'  </item>'
        )

    # 防御性兜底：保留 posts/ 中已不存在的历史 item（不应发生）
    for it in items:
        g = re.search(r'<guid>(.*?)</guid>', it)
        if g and g.group(1) not in seen and g.group(1) not in noindex_guids:
            seen.add(g.group(1))
            out_items.append(it)

    # 2026-09-05（防重犯）：lastBuildDate 用最新文章 pubDate（幂等）。
    # 此前每次刷新为当前时间 → 本地 03:00 cron 与 GitHub Actions 双写 rss.xml 永远不一致，
    # 曾致 9/4 三次 pin 的 pull --rebase --autostash 在 rss.xml 上残留冲突（UU）而全部失败。
    # 内容不变时 lastBuildDate 不再变化，本地/云端 regenerate 输出一致。
    if articles:
        latest = sorted(articles.values(), key=lambda a: (a["date_obj"], a["num"]), reverse=True)[0]
        now = latest["date_obj"].strftime("%a, %d %b %Y 00:00:00 +0800")
    else:
        now = datetime.now().strftime("%a, %d %b %Y %H:%M:%S +0800")
    head = re.sub(
        r'<lastBuildDate>.*?</lastBuildDate>',
        f'<lastBuildDate>{now}</lastBuildDate>',
        head,
        flags=re.S,
    )
    with open(rss_path, "w", encoding="utf-8") as f:
        f.write(head + "\n".join(out_items) + "\n</channel>\n</rss>\n")
    print(f"✅ rss.xml synced — {len(out_items)} items")


def sync_sitemap(articles, sitemap_path=None):
    """Keep sitemap article URLs in sync with the noindex-aware scan.

    Static pages retain their existing order and metadata, with the podcast
    entry using its canonical URL. Article entries are rebuilt in stable
    article-number order so local runs and GitHub Actions produce the same file.
    """
    path = sitemap_path or os.path.join(BLOG, "sitemap.xml")
    if not os.path.exists(path):
        print("⚠️  sitemap.xml not found")
        return
    with open(path, encoding="utf-8") as f:
        sitemap = f.read()

    header_match = re.search(r'(<\?xml.*?<urlset[^>]*>)', sitemap, re.S)
    if not header_match or "</urlset>" not in sitemap:
        print("⚠️  sitemap.xml has an unexpected root structure; skipped")
        return

    static_blocks = []
    podcast_loc = "<loc>https://tcmway.net/podcast/</loc>"
    podcast_alias = "<loc>https://tcmway.net/podcast/index.html</loc>"
    podcast_listed = podcast_loc in sitemap
    for block in re.findall(r'^[ \t]*<url>.*?</url>', sitemap, re.M | re.S):
        loc_match = re.search(r'<loc>.*?</loc>', block, re.S)
        if not loc_match or "/posts/" in loc_match.group():
            continue
        if loc_match.group() == podcast_alias:
            if podcast_listed:
                continue
            block = block.replace(podcast_alias, podcast_loc, 1)
            podcast_listed = True
        static_blocks.append(block)

    post_blocks = []
    for art in sorted(articles.values(), key=lambda a: a["num"]):
        loc = f'https://tcmway.net/posts/{art["file"]}'
        lastmod = art["sitemap_lastmod"].isoformat()
        post_blocks.append(
            "  <url>\n"
            f"    <loc>{xml_escape(loc)}</loc>\n"
            f"    <lastmod>{lastmod}</lastmod>\n"
            "    <changefreq>monthly</changefreq>\n"
            "    <priority>0.8</priority>\n"
            "  </url>"
        )

    rebuilt = header_match.group(1) + "\n"
    rebuilt += "\n".join(static_blocks + post_blocks)
    rebuilt += "\n</urlset>\n"
    if rebuilt != sitemap:
        with open(path, "w", encoding="utf-8") as f:
            f.write(rebuilt)
        print(f"✅ sitemap.xml synced — {len(static_blocks)} static + {len(post_blocks)} posts")
    else:
        print(f"✅ sitemap.xml already synced — {len(static_blocks)} static + {len(post_blocks)} posts")


# ─── Main ───
def main():
    articles = scan_articles()
    cat_map, uncategorized = assign_categories(articles)

    print(f"Articles: {len(articles)}")
    print(f"Categories:")
    for cat, nums in cat_map.items():
        print(f"  {cat}: {len(nums)} articles")

    if uncategorized:
        print(f"\n⚠️  Uncategorized ({len(uncategorized)}):")
        for num, art in sorted(uncategorized.items()):
            print(f"  #{num}: {art['title'][:60]}")

    # Generate archive
    archive_html = generate_archive(articles, cat_map, uncategorized)
    with open(os.path.join(BLOG, "archive.html"), "w") as f:
        f.write(archive_html)
    print(f"\n✅ archive.html regenerated")

    # Update homepage counts + hero + recent
    total = update_homepage(cat_map, articles)
    print(f"✅ index.html updated — {total} articles")

    # Update category page cards (2026-08-27: keep category pages in sync with archive)
    update_category_pages(cat_map, articles)

    # 2026-09-01：RSS 增量补全（防发布漏条目）
    sync_rss(articles)
    sync_sitemap(articles)

if __name__ == "__main__":
    main()
