"""Check the exact packaged shelf, including its local-only recovery document."""
from base64 import b64encode
from hashlib import sha256
import gzip
import importlib.util
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('library_pack', Path(__file__).with_name('library_pack.py'))
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


def constant(worker, name):
    prefix = 'const ' + name + ' = '
    entry, = (line for line in worker.splitlines() if line.startswith(prefix))
    return json.loads(entry[len(prefix):].removesuffix(';'))


class LibraryDeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.online, cls.worker = pack.build(pack.SOURCE)
        cls.offline = constant(cls.worker, 'shelf')
        cls.policy = constant(cls.worker, 'policy')

    def stage(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        site = Path(temp.name).resolve()
        for name in pack.STYLES + pack.SCRIPTS + pack.STORIES + ('library/index.html',):
            (site / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pack.SOURCE / name, site / name)
        return site

    def test_repeatable_and_bounded(self):
        self.assertEqual(pack.build(self.stage()), (self.online, self.worker))
        for resource in (self.online, self.worker):
            self.assertLessEqual(len(gzip.compress(resource.encode(), mtime=0)), 18 * 1024)

    def test_one_document_and_no_script_path(self):
        self.assertFalse(pack.Inventory(self.online).sources)
        self.assertLess(self.online.index('<template'), self.online.index(pack.ATTACH))
        fallback = self.online.split('<noscript>')[1].split('</noscript>')[0]
        for path in ['/posts/78-major-snow.html', '/posts/80-dongzhi.html', '/podcast/#ep28', '/podcast/#ep29', '/ask-ollie/']:
            self.assertIn('href="' + path + '"', fallback)
        self.assertEqual(self.online.count(pack.REGISTER), 1)
        self.assertIn('name="tcm-shelf-package"', self.online)

    def test_recovery_uses_only_embedded_resources(self):
        self.assertFalse(pack.Inventory(self.offline).urls)
        self.assertIn('href="/library/?retry=1"', self.offline)
        for marker in ('navigator.serviceWorker', 'googletagmanager', 'tcm-measure', 'data-cf-beacon',
                       'caches.open(', '<article', '<audio', '<form', '<iframe'):
            self.assertNotIn(marker, self.offline)
        self.assertNotIn('caches.', self.worker)

    def test_recovery_csp_matches_actual_inline_code(self):
        scripts = re.findall(r'<script>(.*?)</script>', self.offline, re.S)
        self.assertEqual(len(scripts), 2)
        self.assertIn("default-src 'none'", self.policy)
        self.assertIn("form-action 'none'", self.policy)
        self.assertIn("frame-ancestors 'none'", self.policy)
        self.assertEqual(self.policy.split('script-src ')[1].split(';')[0].split(), [
            "'sha256-" + b64encode(sha256(s.encode()).digest()).decode() + "'" for s in scripts
        ])

    def test_shortcuts_are_opt_in_and_limited_to_both_approved_stories(self):
        for page in [self.online, self.offline]:
            self.assertIn('<meta name="robots" content="noindex,nofollow">', page)
            self.assertIn('id="resume-list" aria-label="Pick up where you left off" hidden', page)
            self.assertEqual(re.findall(r'<a data-continue="(\d+)" href="([^"]+)" hidden>', page), [
                ('78', '/posts/78-major-snow.html#resume-reading'),
                ('80', '/posts/80-dongzhi.html#resume-reading'),
            ])

    def test_story_and_metadata_are_unchanged(self):
        site = self.stage()
        for name in pack.STORIES:
            original = (site / name).read_text()
            page = pack.package_reader(site, name)
            self.assertEqual(page, pack.package_reader(site, name))
            for pattern in (r'<article>.*?</article>', r'<script type="application/ld\+json">.*?</script>',
                            r'<link rel="canonical" [^>]+>', r'<title>.*?</title>'):
                self.assertEqual(re.search(pattern, page, re.S)[0], re.search(pattern, original, re.S)[0])
            self.assertLess(page.index(pack.EARLY_GESTURE), page.index('<link rel="stylesheet"'))
            self.assertLess(page.index('</article>'), page.index('id="tcm-reader"'))
            self.assertLess(page.index('id="tcm-reader"'), page.index('src="/js/read-aloud.js'))
            self.assertNotIn('src="/js/library.js', page)
            self.assertEqual(page.count((site / 'js/library.js').read_text().strip()), 1)

    def test_only_approved_stories_can_be_packaged(self):
        site = self.stage()
        with self.assertRaisesRegex(ValueError, 'Unapproved reader'):
            pack.package_reader(site, 'posts/other.html')
        f = site / pack.STORIES[0]
        f.write_text(f.read_text().replace('/js/library.js', '/js/renamed.js'))
        with self.assertRaisesRegex(ValueError, 'Missing or ambiguous'):
            pack.package_reader(site, pack.STORIES[0])

    def test_rejects_extra_dependencies_and_changed_order(self):
        site = self.stage()
        f = site / 'library/index.html'
        html = f.read_text()
        for new in [html.replace('js/library.js', 'js/other.js'),
                    html.replace('js/ollie-winter.js', 'js/library.js'),
                    html.replace('</head>', '<script defer src="/extra.js"></script></head>'),
                    html.replace('</body>', '<script>extra()</script></body>'),
                    html.replace('</body>', '<img onerror="track()"></body>'),
                    html.replace('noindex,nofollow', 'index,follow')]:
            f.write_text(new)
            with self.assertRaises(ValueError):
                pack.build(site)

    def test_rejects_stylesheet_fetches_and_script_breakout(self):
        site = self.stage()
        for name, extra in [('css/library.css', '@import "remote.css"'),
                            ('css/library.css', 'body { background: url(/extra.png) }'),
                            ('js/library.js', 'const marker = "</SCRIPT>";')]:
            f = site / name
            original = f.read_text()
            f.write_text(original + '\n' + extra)
            with self.assertRaises(ValueError):
                pack.build(site)
            f.write_text(original)

    def test_rejects_symlinked_input(self):
        site = self.stage()
        (site / 'js/library.js').unlink()
        (site / 'js/library.js').symlink_to(pack.SOURCE / 'js/library.js')
        with self.assertRaises(ValueError):
            pack.build(site)

    def test_never_pack_source_or_overwrite_a_worker(self):
        with self.assertRaisesRegex(ValueError, 'staged copy'):
            pack.pack(pack.SOURCE)
        site = self.stage()
        path = site / 'library/return.js'
        path.write_text('existing worker')
        with self.assertRaisesRegex(ValueError, 'pre-existing'):
            pack.pack(site)
        self.assertEqual(path.read_text(), 'existing worker')


if __name__ == '__main__':
    unittest.main()
