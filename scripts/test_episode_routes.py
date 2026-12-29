"""Keep episode, source article and any linked term connected on every release."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
import unittest
import re
import xml.etree.ElementTree as ET

from term_guide import BY_KEY, ROOT


class Routes(HTMLParser):
    """Only read links inside episode cards. Ignore footer, script strings and examples."""

    def __init__(self, text):
        super().__init__()
        self.cards = {}
        self.links = set()
        self.depth = 0
        self.label = False
        self.current = None
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'div':
            if 'episode' in a.get('class', '').split():
                key = a.get('id')
                if self.depth or not key or key in self.cards:
                    raise ValueError(f'Invalid or duplicate episode card {key}')
                self.current = self.cards[key] = {'articles': [], 'terms': [], 'pages': [], 'audio': [], 'time': ''}
                self.depth = 1
            elif self.depth:
                self.depth += 1
                if 'date' in a.get('class', '').split():
                    self.label = True
        if self.depth and tag == 'source':
            self.current['audio'].append(Path(urlparse(a['src']).path).stem)
        if tag != 'a' or 'href' not in a:
            return
        path = a['href']
        self.links.add(path)
        if not self.depth:
            return
        if path.startswith('/posts/') and 'read-article' in a.get('class', '').split():
            self.current['articles'].append(path)
        if 'data-term-lookup' in a and path.startswith('/terms/#'):
            self.current['terms'].append(urlparse(path).fragment)
        if path.startswith('/podcast/') and path.endswith('.html'):
            self.current['pages'].append(path)

    def handle_data(self, data):
        if self.label and self.depth:
            self.current['time'] += data

    def handle_endtag(self, tag):
        if self.depth and tag == 'div':
            self.depth -= 1
            self.label = False


class EpisodeRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = Routes((ROOT / 'podcast/index.html').read_text()).cards
        items = ET.parse(ROOT / 'podcast/feed.xml').findall('./channel/item')
        cls.items = items
        cls.audio_ids = [Path(urlparse(item.find('enclosure').get('url')).path).stem for item in items]

    def test_catalog_covers_feed(self):
        self.assertTrue(self.audio_ids)
        self.assertCountEqual(self.audio_ids, list(self.cards))
        for ep, card in self.cards.items():
            with self.subTest(episode=ep):
                self.assertEqual(card['audio'], [ep])

    def test_displayed_time_is_duration(self):
        for ep, item in zip(self.audio_ids, self.items):
            with self.subTest(episode=ep):
                value = item.findtext('{http://www.itunes.com/dtds/podcast-1.0.dtd}duration')
                duration = sum(int(n)*60**i for i, n in enumerate(reversed(value.split(':'))))
                label = self.cards[ep]['time'].split('·')[-1].strip()
                mmss = re.fullmatch(r'(\d+):([0-5]\d)', label)
                if mmss:
                    self.assertEqual(int(mmss[1])*60+int(mmss[2]), duration)
                else:
                    whole = re.fullmatch(r'(\d+) min', label)
                    self.assertIsNotNone(whole, label)
                    self.assertLessEqual(abs(int(whole[1])*60-duration), 30)

    def test_source_articles_return_to_their_episode(self):
        for ep, card in self.cards.items():
            with self.subTest(episode=ep):
                self.assertEqual(len(card['articles']), 1)
                article = ROOT / card['articles'][0].lstrip('/')
                links = Routes(article.read_text()).links
                targets = {'/podcast/#' + ep, *card['pages']}
                self.assertTrue(links & targets, f'{article.name} must link to {ep} or its own episode page')

    def test_term_shortcuts_are_reciprocal(self):
        for ep, card in self.cards.items():
            for key in card['terms']:
                with self.subTest(episode=ep, term=key):
                    self.assertIn(key, BY_KEY)
                    self.assertEqual('ep' + BY_KEY[key].episode, ep)
                    self.assertEqual(Path(card['articles'][0]).name.split('-')[0], BY_KEY[key].post)


if __name__ == '__main__':
    unittest.main()
