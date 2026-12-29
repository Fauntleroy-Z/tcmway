"""The channel landing page must serve the same public sample, with fixed counters only."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1] / 'peilan'
BR = ROOT / 'betareader'


class PeilanSample(unittest.TestCase):
    def test_same_chapter(self):
        original = (ROOT / 'index.html').read_text()
        entry = (BR / 'index.html').read_text()
        def chapter(s):
            a, = re.findall(r'<article>(.*?)</article>', s, re.S)
            return a
        self.assertEqual(chapter(original), chapter(entry))
        self.assertIn('lang="en"', entry)
        self.assertIn('noindex,nofollow,noarchive', entry)
        self.assertIn('Peilan%20Next%20%28BetaReader%29', entry)
        self.assertIn('href="/peilan/"', entry)
        self.assertNotIn('/betareader/reading.js', original)
        self.assertNotIn('tcm-measure.js', entry)

    def test_fixed_aggregate_counters(self):
        labels = {'open', 'q25', 'q50', 'q75', 'end', 'next'}
        self.assertEqual({f.stem for f in (BR / 'count').glob('*.txt')}, labels)
        source = (BR / 'reading.js').read_text()
        for label in labels:
            self.assertIn("'" + label + "'", source)
        for part in ["method: 'HEAD'", "mode: 'same-origin'", "credentials: 'omit'",
                     "referrerPolicy: 'no-referrer'", "cache: 'no-store'", "redirect: 'error'",
                     'tcmway.analytics.off.v1', 'globalPrivacyControl', 'tcm_internal']:
            self.assertIn(part, source)
        for part in ['document.cookie', 'setItem(', 'sendBeacon(', 'randomUUID', 'Math.random(']:
            self.assertNotIn(part, source)
