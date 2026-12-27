"""Release checks for the catalog player. No network, media downloads or npm install."""
import re
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Catalog(HTMLParser):
    def __init__(self):
        super().__init__()
        self.players = []
        self.sources = []

    def handle_starttag(self, tag, attrs):
        if tag == 'audio':
            self.players.append(dict(attrs))
        elif tag == 'source' and dict(attrs).get('type') == 'audio/mpeg':
            self.sources.append(dict(attrs)['src'])


class CatalogAudioTests(unittest.TestCase):
    def test_existing_controls_and_audio_paths(self):
        page = (ROOT / 'podcast/index.html').read_text()
        parsed = Catalog()
        parsed.feed(page)
        self.assertIn('ep28.mp3', parsed.sources)
        self.assertEqual(len(parsed.players), len(parsed.sources))
        for player, src in zip(parsed.players, parsed.sources):
            self.assertIn('controls', player)
            self.assertNotIn('autoplay', player)
            self.assertEqual(player.get('preload'), 'none')
            self.assertRegex(src, r'^ep[0-9]{2,4}\.mp3(?:\?v=\d+)?$')
        self.assertFalse(re.search(r'<link\b[^>]+\bas="audio"', page))

    def test_same_worker_as_dedicated_episode_and_scoped_registration(self):
        index = (ROOT / 'podcast/index.html').read_text()
        story = (ROOT / 'podcast/three-days-four-stories.html').read_text()
        self.assertIn("'/podcast/ep26-range.js'", index)
        self.assertIn("'ep26-range.js'", story)
        self.assertIn("scope: '/podcast/'", index)
        self.assertIn('scope: location.pathname', story)
        self.assertLess(index.index('workers.register('), index.index('rel="stylesheet"'))
        self.assertRegex(index, r'<script defer src="/js/catalog-resume\.js\?v=[a-z0-9-]+">')

    @unittest.skipUnless(shutil.which('node'), 'Node required for the worker harness')
    def test_worker_requests_and_fallbacks(self):
        subprocess.run(['node', str(Path(__file__).with_name('catalog_audio_checks.cjs'))],
                       cwd=ROOT, check=True, timeout=12)


if __name__ == '__main__':
    unittest.main()
