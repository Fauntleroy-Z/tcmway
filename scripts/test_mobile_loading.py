"""Static safeguards for mobile delivery. No browser, network or encoder in CI."""
from html.parser import HTMLParser
from pathlib import Path
import re
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Tags(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.items = []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        self.items.append((tag, dict(attrs)))

    def by_id(self, name):
        [item] = [d for _, d in self.items if d.get('id') == name]
        return item


class MobileLoadingTests(unittest.TestCase):
    def test_archive_controls_keep_their_place_before_script(self):
        generate = runpy.run_path(str(ROOT / 'regenerate-archive.py'))['generate_archive']
        for page in ((ROOT / 'archive.html').read_text(), generate({}, {})):
            tags = Tags(page)
            panel = tags.by_id('archive-filters')
            self.assertNotIn('hidden', panel)
            self.assertIn('inert', panel)
            self.assertIn('disabled', tags.by_id('archive-search'))
            self.assertIn('disabled', tags.by_id('archive-topic'))
            self.assertIn('<noscript>', page)
            self.assertIn('data-term-lookup href="/terms/"', page)
            self.assertLess(page.index('id="archive-filters"'), page.index('id="archive-results"'))
            self.assertLess(page.index('/js/tcm-measure.js?'), page.index('/js/reader-events.js?'))

    def test_small_assets_are_local_and_have_a_fallback(self):
        used = set()
        paths = ('index.html', 'library/index.html', 'ask-ollie/index.html', 'terms/index.html',
                 'ollies-corner.html', 'podcast/index.html', 'posts/78-major-snow.html',
                 'posts/80-dongzhi.html')
        for path in paths:
            for tag, attrs in Tags((ROOT / path).read_text()).items:
                candidates = attrs.get('srcset', '')
                if '/images/mobile/' not in candidates:
                    continue
                if tag == 'img':
                    self.assertTrue((ROOT / attrs['src'].lstrip('/')).is_file(), path)
                    self.assertIn('alt', attrs)
                for candidate in candidates.split(','):
                    name, *descriptor = candidate.split()
                    self.assertTrue(name.startswith('/images/'), (name, path))
                    file = ROOT / name.lstrip('/')
                    self.assertTrue(file.is_file(), (name, path))
                    if file.parent != ROOT / 'images/mobile':
                        continue
                    used.add(file)
                    with file.open('rb') as stream:
                        self.assertEqual(stream.read(12)[8:], b'WEBP', file)
                    if descriptor and descriptor[0].endswith('w'):
                        self.assertTrue(file.stem.endswith('-' + descriptor[0][:-1]), name)
                        self.assertIn('sizes', attrs)
        self.assertTrue(used)
        self.assertEqual(used, set((ROOT / 'images/mobile').glob('*.webp')))

    def test_home_and_shelf_do_not_need_large_comics_on_phones(self):
        for path in ('index.html', 'library/index.html'):
            tags = Tags((ROOT / path).read_text())
            for tag, attrs in tags.items:
                if tag == 'img' and attrs.get('src', '').startswith('/images/comic-'):
                    self.assertRegex(attrs.get('srcset', ''), r'/images/mobile/[^,]+ \d+w')
                    self.assertIn('sizes', attrs)
                    if attrs.get('fetchpriority') != 'high':
                        self.assertEqual(attrs.get('loading'), 'lazy')
                    else:
                        self.assertNotEqual(attrs.get('loading'), 'lazy')

    def test_audio_only_on_request_and_downloads_keep_originals(self):
        snow = (ROOT / 'posts/78-major-snow.html').read_text()
        [clip] = [d for tag, d in Tags(snow).items if tag == 'audio'
                  and d.get('src', '').endswith('major-snow-sample.mp3')]
        self.assertEqual(clip.get('preload'), 'none')
        wallpaper = (ROOT / 'ollies-corner.html').read_text()
        for link in re.findall(r'<a [^>]*\bdownload\b[^>]*>', wallpaper):
            self.assertNotIn('/images/mobile/', link)
