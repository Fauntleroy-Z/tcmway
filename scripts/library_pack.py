"""Package the shelf and its two opt-in readers, only in the filtered Pages artifact."""
from base64 import b64encode
from hashlib import sha256
from html.parser import HTMLParser
import gzip
import json
from pathlib import Path
import re
import sys

SOURCE = Path(__file__).resolve().parents[1]
STYLES = ('css/mobile-accessibility.css', 'assets/journal/theme.css', 'css/library.css', 'css/ask-ollie.css')
SCRIPTS = ('js/library.js', 'js/ollie-winter.js', 'js/app-navigation.js')
STORIES = ('posts/78-major-snow.html', 'posts/80-dongzhi.html')

# A long document can already be scrollable when its last bytes have not arrived.
# Honor a reader's gesture during this interval without mistaking a reload for one.
EARLY_GESTURE = """(() => {
  const hash = location.hash;
  if (hash !== '#resume-reading' && hash !== '#start-reading') return;
  function release(event) {
    if (location.hash !== hash || document.getElementById('tcm-reader')) return;
    if (event.type === 'keydown' && !['ArrowDown','ArrowUp','PageDown','PageUp','Home','End',' '].includes(event.key)) return;
    try { history.replaceState(history.state, '', location.pathname + location.search); } catch (_) {}
  }
  const events = ['wheel','touchmove','pointerdown','keydown'];
  for (const name of events) window.addEventListener(name, release, {capture:true, passive:true});
  document.addEventListener('DOMContentLoaded', () => {
    for (const name of events) window.removeEventListener(name, release, true);
  }, {once:true});
})();"""

# iOS may paint between chunks of a single document. Keep the masthead available
# immediately, then attach the personal section and apply local progress in one task.
OPEN_TEMPLATE = """<noscript>
  <p>Turn on JavaScript to save your place. You can still read and listen.</p>
  <p class="book-actions"><a class="pill" href="/posts/78-major-snow.html">Major Snow</a>
  <a class="pill" href="/posts/80-dongzhi.html">Winter Solstice</a>
  <a class="pill" href="/posts/80-dongzhi.html#chart">Open winter chart</a>
  <a class="pill" href="/podcast/#ep28">Listen to episode 28</a>
  <a class="pill" href="/podcast/#ep29">Listen to episode 29</a>
  <a class="pill" href="/ask-ollie/">Ask Ollie</a><a href="/privacy.html">Privacy policy</a></p>
</noscript>
<template id="shelf-content">"""
ATTACH = """(() => {
  const section = document.getElementById('shelf-content');
  section.replaceWith(section.content);
})();"""
REGISTER = """(() => {
  if (!(navigator.standalone === true || matchMedia('(display-mode: standalone)').matches)) return;
  if (!isSecureContext || !('serviceWorker' in navigator)) return;
  if (!['/library/', '/library/index.html'].includes(location.pathname)) return;
  navigator.serviceWorker.register('/library/return.js', {
    scope: '/library/', updateViaCache: 'none'
  }).catch(() => { /* The online shelf remains usable without a worker. */ });
})();"""

# The recovery copy contains the same controls and allowlisted titles, never article bodies or media.
NOTICE = """<aside class="connection-note" aria-labelledby="connection-title">
<div><h2 id="connection-title">Connection interrupted</h2>
<p>You can check your saved places here. Reconnect to read or listen.</p></div>
<a class="pill" href="/library/?retry=1">Try again</a>
</aside>"""
RECOVERY_CSS = """
.connection-note{display:flex;align-items:center;gap:16px;padding:18px 20px;margin:22px 0 0;background:#e5eddf;border:1px solid #bdcbb2;border-left:4px solid #254b3e}
.shelf .connection-note h2{font-size:24px;margin:0;letter-spacing:-.025em}
.shelf .connection-note p{font-size:16px;margin:5px 0 0}
.connection-note .pill{flex:none;margin-left:auto}
.shelf-head .wordmark{font:600 20px/1.25 var(--serif);color:#254b3e;letter-spacing:-.03em}
.shelf-head>div{min-height:65px}
.shelf .story,.shelf .shelf-audio{grid-template-columns:1fr}
.shelf .shelf-audio .book-actions{grid-column:1}
@media(max-width:620px){.connection-note{align-items:flex-start;flex-direction:column;gap:12px;padding:16px}.connection-note .pill{margin:0}.shelf-head .wordmark{font-size:17px}}
"""


def require(ok, why):
    if not ok:
        raise ValueError(why)


def replace_once(text, old, new):
    require(text.count(old) == 1, 'Unexpected shelf markup: ' + old[:70])
    return text.replace(old, new, 1)


def read(site, name):
    p = site / name
    require(p.is_file() and not p.is_symlink() and site in p.resolve().parents, 'Invalid library input: ' + name)
    return p.read_text(encoding='utf-8')


class Inventory(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.sources = []
        self.inline = []
        self.in_script = False
        self.urls = []
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attributes):
        attr = dict(attributes)
        require(tag not in ('iframe', 'object', 'embed', 'form', 'base', 'audio', 'video', 'article'),
                'Unexpected shelf element: ' + tag)
        require(not any(k.startswith('on') for k in attr), 'Unexpected shelf event attribute')
        if tag == 'script' and 'src' not in attr:
            self.in_script = True
            self.inline.append('')
        if tag == 'script' and 'src' in attr or tag == 'link' and attr.get('rel') == 'stylesheet':
            self.sources.append(self.get_starttag_text() + ('</script>' if tag == 'script' else ''))
        if 'src' in attr or 'srcset' in attr or tag == 'link':
            self.urls.append(tag)

    def handle_endtag(self, tag):
        if tag == 'script':
            self.in_script = False

    def handle_data(self, data):
        if self.in_script:
            self.inline[-1] += data


def build(site):
    html = read(site, 'library/index.html')
    require('<meta name="robots" content="noindex,nofollow">' in html, 'Shelf must stay private to search')
    tags = Inventory(html).sources
    require(len(tags) == len(STYLES + SCRIPTS), 'Unexpected shelf dependencies')
    html = replace_once(html, '<noscript>Turn on JavaScript to save your place. You can still read both stories below.</noscript>', OPEN_TEMPLATE)
    html = replace_once(html, '</main>', '</template>\n</main>')
    scripts = [ATTACH]
    for tag, name in zip(tags, STYLES + SCRIPTS):
        url = '/' + re.escape(name) + r'(?:\?v=[a-z0-9.-]+)?'
        contents = read(site, name).strip()
        if name in STYLES:
            require(re.fullmatch('<link rel="stylesheet" href="' + url + '">', tag), tag)
            require(not re.search(r'</style|@import|url\s*\(', contents, re.I), 'Unexpected CSS resource')
            html = replace_once(html, tag, '<style>\n' + contents + '\n</style>')
        else:
            require(re.fullmatch('<script defer src="' + url + '"></script>', tag), tag)
            require('</script' not in contents.lower(), 'Unsafe script end tag')
            html = replace_once(html, tag, '')
            scripts.append(contents)
    html = replace_once(html, '</head>', '<meta name="tcm-shelf-package" content="1">\n</head>')
    html = replace_once(html, '</body>', '<script>\n' + '\n'.join(scripts) + '\n</script>\n</body>')
    online = replace_once(html, '</body>', '<script>\n' + REGISTER + '\n</script>\n</body>')
    require(not Inventory(online).sources, 'Shelf must not wait for subresources')
    require(len(gzip.compress(online.encode(), mtime=0)) <= 18 * 1024, 'Shelf exceeds the 18 KiB compressed budget')

    # Retain no third party code, server headers, cookies, images, tracking or browser state.
    local = re.sub(r'<link [^>]+>|<aside id="install-tip"[^>]*>.*?</aside>|'
                   r'<script>if \(!\(navigator\.standalone.*?</script>', '', html)
    local = re.sub(r'<img [^>]+>', '', local)
    local = replace_once(local, 'aria-label="TCM Way home"></a>',
                         'aria-label="TCM Way home" class="wordmark">TCM Way</a>')
    local = replace_once(local, '</head>', '<style>' + RECOVERY_CSS + '</style>\n</head>')
    local = replace_once(local, '<section class="shelf-intro">', NOTICE + '\n<section class="shelf-intro">')
    inv = Inventory(local)
    require(not inv.urls and len(inv.inline) == 2 and all(inv.inline), 'Unexpected recovery dependencies')
    for item in ('install-tip', 'serviceWorker.register', '/js/tcm-measure', 'data-cf-beacon', 'googletagmanager'):
        require(item not in local, 'Unexpected recovery code: ' + item)
    hashes = ' '.join("'sha256-" + b64encode(sha256(x.encode()).digest()).decode() + "'" for x in inv.inline)
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; "
              "style-src 'unsafe-inline'; script-src " + hashes)
    worker = Path(__file__).with_name('library-return.js').read_text(encoding='utf-8')
    worker = replace_once(worker, '__LIBRARY_POLICY__', json.dumps(policy))
    worker = replace_once(worker, '__LIBRARY_SHELL__', json.dumps(local, ensure_ascii=False))
    require(len(gzip.compress(worker.encode(), mtime=0)) <= 18 * 1024, 'Recovery worker exceeds budget')
    return online, worker


def package_reader(site, name):
    # Keep the article and its structured data verbatim. Once the closing article
    # tag arrives, restoring a place does not wait on a second JS request or TTS.
    require(name in STORIES, 'Unapproved reader')
    page = read(site, name)
    tag = re.findall(r'<script defer src="/js/library\.js\?v=[a-z0-9.-]+"></script>', page)
    require(len(tag) == 1, 'Missing or ambiguous reader: ' + name)
    code = read(site, 'js/library.js').strip()
    require('</script' not in code.lower() and 'id="tcm-reader"' not in page, 'Unexpected reader code')
    # Put the small gesture guard before linked styles, not behind a slow stylesheet.
    page = replace_once(page, tag[0], '')
    point = '<meta charset="UTF-8">'
    page = replace_once(page, point, point + '\n<script>\n' + EARLY_GESTURE + '\n</script>')
    reader = '<script id="tcm-reader">\n'
    page = replace_once(page, '</article>', '</article>\n' + reader + code + '\n</script>')
    require(len(gzip.compress(page.encode(), mtime=0)) <= 20 * 1024, 'Reader exceeds compressed budget')
    return page


def pack(site):
    site = site.resolve()
    require(site != SOURCE and SOURCE not in site.parents and not (site / '.git').exists(), 'Use only a staged copy')
    target = site / 'library/return.js'
    require(not target.exists() and not target.is_symlink(), 'Unexpected pre-existing shelf worker')
    online, worker = build(site)
    require((online, worker) == build(site), 'Shelf generation is not deterministic')
    readers = {story: package_reader(site, story) for story in STORIES}
    for story, page in readers.items():
        (site / story).write_text(page, encoding='utf-8')
    (site / 'library/index.html').write_text(online, encoding='utf-8')
    target.write_text(worker, encoding='utf-8')
    print('Library package: one document, no external CSS/JS, gzip bytes',
          len(gzip.compress(online.encode(), mtime=0)), 'recovery worker', len(gzip.compress(worker.encode(), mtime=0)))


if __name__ == '__main__':
    pack(Path(sys.argv[1]))
