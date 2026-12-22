"""Render the public reference guide. Run with --write after editing term_entries.py."""
from pathlib import Path
from html import escape as esc
import argparse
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
    text = re.sub(r'<a data-term-lookup(?: class="article-episode")? href="/terms/[^"]*">Look up a term</a>', '', text)
    text = text.replace(ASSETS, '')
    text = text.replace('/js/reader-events.js?v=20261220-r1', '/js/reader-events.js?v=20261222-r1')
    text = text.replace('</head>', ASSETS + '</head>', 1)
    key = '#' + entries[0].key if entries else ''
    special = 'data-reading-controls' in text
    extra = ' class="article-episode"' if special else ''
    link = f'<a data-term-lookup{extra} href="/terms/{key}">Look up a term</a>'
    marker = '<div class="article-tools" data-reading-controls>' if special else '<div class="reader-tools">'
    if text.count(marker) != 1:
        raise ValueError('Expected exactly one reader toolbar')
    start = text.index(marker)+len(marker)
    pos = text.index('<span class="article-audio-status"', start) if special else text.index('</div>',start)
    text = text[:pos]+link+text[pos:]
    for e in entries:
        if not e.heading.startswith('#'):
            pattern = r'<(h[23])>(?='+re.escape(e.heading)+r'</h[23]>)'
            text = re.sub(pattern, r'<\1 id="term-'+e.key+r'">', text, count=1)
    return text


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
                segment = podcast.split(f'class="episode" id="ep{e.episode}">')[-1].split('class="episode"')[0]
                if f'href="/posts/{path.name}"' not in segment or not re.search(rf'src="ep{e.episode}\.mp3(?:\?[^"]*)?"',segment):
                    raise ValueError(f'Check podcast route for {e.key}')
            if e.ask and f'data-question="{e.ask}"' not in ask:
                raise ValueError(f'Check question for {e.key}')
            cards[e.key] = render(e,path.name,anchor)
    file = site/'terms/index.html'
    top, rest = file.read_text().split(BEGIN)
    bottom = rest.split(END)[1]
    content = '\n'.join(cards[e.key] for e in ENTRIES)
    directory = '\n'.join(source_link(s) for s in DIRECTORY)
    edits[file] = (top+BEGIN+'\n'+content+'\n</section>\n'
                   '<details id="directory"><summary>Search beyond TCM Way</summary>\n'
                   '<p>Choose a library or institution. Enter your own words there. Source links open in a new tab.</p>\n'
                   +directory+'\n</details>\n'+END+bottom)
    for path,text in edits.items():
        if path.read_text()!=text:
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
