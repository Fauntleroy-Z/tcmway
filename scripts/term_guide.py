"""Render the public reference guide. Run with --write after editing term_entries.py."""
from pathlib import Path
from html import escape as esc
import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from term_entries import DIRECTORY, ENTRIES

ROOT = Path(__file__).resolve().parents[1]
BY_KEY = {item.key:item for item in ENTRIES}
HOLD = {'24','30','31','67','74'}
SCRIPT = '<script defer src="/js/term-lookup.js?v=1"></script>'
CSS = '<link rel="stylesheet" href="/css/term-lookup.css?v=1">'
ASSETS = CSS + '\n' + SCRIPT + '\n'
BEGIN, END = '<!-- REFERENCE CARDS -->', '<!-- END REFERENCE CARDS -->'


def source_link(source):
    name, where, url = source
    if not url.startswith('https://') or '?' in url:
        raise ValueError(f'Expected a fixed HTTPS source, got {url}')
    return (f'<a class="ref-link" href="{esc(url)}" rel="noopener noreferrer" target="_blank">'
            f'<strong>{esc(name)} <span aria-hidden="true">↗</span></strong><span>{esc(where)}</span></a>')


def render(entry, post, anchor):
    e = entry
    parts = [
        f'<details class="entry" id="{e.key}" data-group="{esc(e.group)}" data-aliases="{esc(e.aliases)}">',
        f'<summary><span class="entry-name">{esc(e.name)}</span>'
        f'<span class="reading"><span lang="zh-Hans">{e.han}</span> · {esc(e.reading)}</span></summary>',
        '<div class="entry-body">',
        f'<h3>{esc(e.question)}</h3><p>{esc(e.note)}</p>',
        '<div class="routes">',
        f'<a class="go-read" href="/posts/{post}#{anchor}">Read the passage · {e.post.upper()}</a>'
    ]
    if e.episode:
        parts.append(f'<a href="/podcast/#ep{e.episode}">Listen · Ep {e.episode}</a>')
    if e.ask:
        parts.append(f'<a href="/ask-ollie/#{e.ask}">Ask Ollie</a>')
    parts += ['</div>', '<h4>Check the source</h4>', *(source_link(s) for s in e.refs)]
    if e.check:
        question, choices, correct, feedback = e.check
        parts += [f'<fieldset class="try" data-answer="{correct}" hidden><legend>{esc(question)}</legend>',
                  *(f'<button type="button" aria-pressed="false">{esc(c)}</button>' for c in choices),
                  f'<p role="status" data-feedback="{esc(feedback)}"></p></fieldset>']
    if e.related:
        parts.append('<div class="related"><span>Compare</span>')
        parts += [f'<a href="#{k}">{esc(BY_KEY[k].name)}</a>' for k in e.related]
        parts.append('</div>')
    parts.append(f'<a class="permalink" href="/terms/#{e.key}">Link to this entry</a></div></details>')
    return '\n'.join(parts)


def patch_article(text, entries):
    """Only toolbar links and heading IDs. Keep both existing article templates intact."""
    text = re.sub(r'<a data-term-lookup(?: class="article-episode")? href="/terms/[^"]*">(?:Look up a term|Look up jin and ye)</a>', '', text)
    # Templates can legitimately add styles or structured data after our assets.
    # Never move an intact pair or silently duplicate malformed/partial markup.
    if text.count('</head>') != 1:
        raise ValueError('Expected one document head')
    head = text.split('</head>', 1)[0]
    if '/js/term-lookup.js' in text or '/css/term-lookup.css' in text:
        if (ASSETS not in head or text.count('/js/term-lookup.js') != 1
                or text.count('/css/term-lookup.css') != 1):
            raise ValueError('Check duplicate or incomplete term lookup assets')
    else:
        text = text.replace('</head>', ASSETS + '</head>', 1)
    text = text.replace('/js/reader-events.js?v=20261220-r1', '/js/reader-events.js?v=20261222-r1')
    key = '#' + entries[0].key if entries else ''
    special = 'data-reading-controls' in text
    extra = ' class="article-episode"' if special else ''
    # Name the linked concept only for the single article in the wording trial.
    pilot = len(entries) == 1 and entries[0].post == '79' and entries[0].key == 'fluids'
    label = 'Look up jin and ye' if pilot else 'Look up a term'
    link = f'<a data-term-lookup{extra} href="/terms/{key}">{label}</a>'
    marker = '<div class="article-tools" data-reading-controls>' if special else '<div class="reader-tools">'
    if text.count(marker) != 1:
        raise ValueError('Expected exactly one reader toolbar')
    start = text.index(marker)+len(marker)
    pos = text.index('<span class="article-audio-status"', start) if special else text.index('</div>',start)
    # Keep the original entry discoverable and its visual and keyboard order consistent.
    after = re.search(r'<a\b[^>]*\bdata-after-lookup\b', text[start:pos])
    if after:
        pos = start + after.start()
    text = text[:pos]+link+text[pos:]
    for e in entries:
        if not e.heading.startswith('#'):
            pattern = r'<(h[23])>(?='+re.escape(e.heading)+r'</h[23]>)'
            text = re.sub(pattern, r'<\1 id="term-'+e.key+r'">', text, count=1)
    return text


def vote_panel():
    topics = json.loads((ROOT / 'terms/topics.json').read_text())
    if [t['code'] for t in topics] != [f'v{i:02}' for i in range(1,56)]:
        raise ValueError('Keep existing topic codes stable')
    if (len({t['key'] for t in topics}) != len(topics)
            or {t['key']:t['name'] for t in topics if t['kind']=='hit'} != {e.key:e.name for e in ENTRIES}
            or [t['key'] for t in topics if t['kind']=='other'] != ['unlisted']):
        raise ValueError('Check the editorial topic list')
    for t in topics:
        if t['kind'] not in ('hit','gap','other') or not re.fullmatch('[a-z-]+',t['key']):
            raise ValueError('Invalid topic')
        if (ROOT / 'terms/tally' / (t['code']+'.txt')).read_text() != 'ok\n':
            raise ValueError('Missing vote target')
    data = esc(json.dumps(topics, ensure_ascii=False, separators=(',',':')))
    return (f'<aside hidden id="guide-vote" data-topics="{data}" aria-labelledby="vote-title">\n'
            '<p class="kicker" id="vote-title">Optional feedback</p><p class="vote-question"></p>\n'
            '<p id="vote-privacy">A vote sends a fixed topic code. A missing-term report sends one general code. Our hosts may log the code with your IP address. '
            '<a href="/privacy.html#term-votes">Privacy</a></p>\n'
            '<div class="vote-choices"></div><p role="status"></p></aside>\n')


def podcast_lookup(guide):
    """Ship the same reviewed guide with the player, without an in-play request.

    The frame is a build-time literal. Never interpolate reader text or URL
    parameters into it. The lookup script passes selections as properties only.
    """
    css = '\n'.join((ROOT / name).read_text() for name in (
        'css/mobile-accessibility.css', 'assets/journal/theme.css', 'css/terms.css'))
    js = '\n'.join((ROOT / name).read_text() for name in ('js/guide-votes.js', 'js/terms.js'))
    main = guide[guide.index('<main '):guide.index('</main>') + len('</main>')]
    main = re.sub(r'<img\b[^>]*>', '', main)
    if re.search(r'<(?:script|iframe|object|embed|link|style)\b|\son[a-z]+\s*=|\ssrc\s*=', main, re.I):
        raise ValueError('Unexpected active content in podcast notes')
    if re.search(r'</(?:script|style)', css + js, re.I):
        raise ValueError('Unexpected closing tag in embedded assets')
    doc = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
           '<meta name="viewport" content="width=device-width,initial-scale=1">'
           '<meta name="referrer" content="no-referrer"><title>Words in context · TCM Way</title>'
           '<style>' + css + '</style></head><body>' + main + '<script>' + js + '</script></body></html>')
    lookup = (ROOT / 'js/term-lookup.js').read_text()
    marker = "frame.src = '/terms/';"
    if lookup.count(marker) != 1:
        raise ValueError('Check the lookup frame initializer')
    return ('// Generated from the public guide by scripts/term_guide.py. Do not edit.\n'
            + lookup.replace(marker, 'frame.srcdoc = ' + json.dumps(doc, ensure_ascii=False) + ';'))


def main(write=False):
    site = ROOT
    if len(ENTRIES)!=len(BY_KEY):
        raise ValueError('Duplicate reference key')
    listed = {el.text for el in ET.parse(site/'sitemap.xml').findall('.//{*}loc')}
    articles = {}
    for path in sorted((site/'posts').glob('*.html')):
        id = path.name.split('-')[0]
        if id in HOLD or f'https://tcmway.net/posts/{path.name}' not in listed:
            continue
        articles[id] = path
    if set(x.post for x in ENTRIES)-articles.keys():
        raise ValueError('An entry points to an unlisted or held article')
    changed, cards, edits = [], {}, {}
    podcast = (site/'podcast/index.html').read_text()
    ask = (site/'ask-ollie/index.html').read_text()
    for id,path in articles.items():
        entries = [x for x in ENTRIES if x.post == id]
        text = patch_article(path.read_text(),entries)
        edits[path] = text
        for e in entries:
            anchor = e.heading[1:] if e.heading.startswith('#') else 'term-'+e.key
            if text.count(f'id="{anchor}"') != 1:
                raise ValueError(f'Check passage in {path.name}: {anchor}')
            if not e.heading.startswith('#') and f'id="{anchor}">{e.heading}</h' not in text:
                raise ValueError(f'Changed heading for {e.key}')
            if e.episode:
                marker = f'class="episode" id="ep{e.episode}">'
                if podcast.count(marker) != 1:
                    raise ValueError(f'Expected a unique episode for {e.key}')
                segment = podcast.split(marker)[1].split('class="episode"')[0]
                if f'href="/posts/{path.name}"' not in segment or not re.search(rf'src="ep{e.episode}\.mp3(?:\?[^"]*)?"',segment):
                    raise ValueError(f'Check podcast route for {e.key}')
                if e.key in ('dongzhi', 'fluids') and f'data-term-lookup href="/terms/#{e.key}"' not in segment:
                    raise ValueError(f'Missing return route for {e.key}')
            if e.ask and f'data-question="{e.ask}"' not in ask:
                raise ValueError(f'Check question for {e.key}')
            cards[e.key] = render(e,path.name,anchor)
    file = site/'terms/index.html'
    top, rest = file.read_text().split(BEGIN)
    bottom = rest.split(END)[1]
    content = '\n'.join(cards[e.key] for e in ENTRIES)
    directory = '\n'.join(source_link(s) for s in DIRECTORY)
    edits[file] = (top+BEGIN+'\n'+content+'\n</section>\n'+vote_panel()+
                   '<details id="directory"><summary>Search beyond TCM Way</summary>\n'
                   '<p>Choose a library or institution. Enter your own words there. Source links open in a new tab.</p>\n'
                   +directory+'\n</details>\n'+END+bottom)
    # Match the initial filter dimensions before the search script is ready.
    groups = dict.fromkeys(["All", *(entry.group for entry in ENTRIES)])
    buttons = ''.join(f'<button type="button">{esc(group)}</button>' for group in groups)
    for pattern, value in (
            (r'(<div class="filters" role="group" aria-label="Browse by topic">).*?(</div>)',buttons),
            (r'(<p id="status" role="status" aria-live="polite">).*?(</p>)',f'{len(ENTRIES)} entries')):
        edits[file], count = re.subn(pattern,lambda m:m[1]+value+m[2],edits[file])
        if count != 1:
            raise ValueError('Expected one term search panel')
    player = site / 'podcast/index.html'
    bundle = podcast_lookup(edits[file])
    edits[site / 'js/podcast-term-lookup.js'] = bundle
    version = hashlib.sha256(bundle.encode()).hexdigest()[:12]
    edits[player], count = re.subn(r'/js/(?:podcast-)?term-lookup\.js\?v=[a-z0-9]+',
                                   '/js/podcast-term-lookup.js?v=' + version, podcast)
    if count != 1:
        raise ValueError('Expected one podcast lookup script')
    for path,text in edits.items():
        if not path.exists() or path.read_text()!=text:
            changed.append(path.relative_to(ROOT))
            if write:
                path.write_text(text)
    if changed and not write:
        raise ValueError(f'Run scripts/term_guide.py --write to update {changed}')
    print(f'Term guide: {len(cards)} cards, {len(articles)} article lookups, {len(changed)} files changed')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    main(parser.parse_args().write)
