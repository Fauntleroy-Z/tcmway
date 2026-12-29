"""Check routes and the public-only search surface against the source checkout."""
import io
import html
import json
import re
import runpy
from contextlib import redirect_stdout
import unittest
import term_guide as guide

class GuideTests(unittest.TestCase):
    def test_single_concept_toolbar(self):
        markup = '<head></head><div class="reader-tools"></div>'
        for entry in guide.ENTRIES:
            label = 'Look up jin and ye' if entry.key == 'fluids' else 'Look up a term'
            result = guide.patch_article(markup, [entry])
            self.assertIn(f'href="/terms/#{entry.key}">{label}</a>', result)
            self.assertEqual(guide.patch_article(result, [entry]), result)
            restored = guide.patch_article(result, [])
            self.assertEqual(restored.count("data-term-lookup"), 1)
            self.assertIn('>Look up a term</a>', restored)
        self.assertIn('>Look up a term</a>', guide.patch_article(markup, list(guide.ENTRIES)))

    def test_rebuild(self):
        with redirect_stdout(io.StringIO()):
            guide.main()

    def test_podcast_needs_no_network_during_playback(self):
        html = (guide.ROOT / 'terms/index.html').read_text()
        bundle = guide.podcast_lookup(html)
        self.assertIn('frame.srcdoc = ', bundle)
        self.assertNotIn("frame.src = '/terms/'", bundle)
        self.assertNotIn('srcdoc = selected', bundle)
        self.assertEqual(bundle, (guide.ROOT / 'js/podcast-term-lookup.js').read_text())
        for e in guide.ENTRIES:
            self.assertIn(e.name, bundle)
        with self.assertRaises(ValueError):
            guide.podcast_lookup(html.replace('</main>', '<script src="/other"></script></main>'))

    def test_public_sources(self):
        for source in [*guide.DIRECTORY, *(s for entry in guide.ENTRIES for s in entry.refs)]:
            self.assertIn('rel="noopener noreferrer" target="_blank"',guide.source_link(source))
        for url in ('//example.org/', 'http://example.org/', 'https://example.org/?q=word'):
            with self.assertRaises(ValueError):
                guide.source_link(('bad', 'address', url))

    def test_no_query_collection(self):
        html=(guide.ROOT/'terms/index.html').read_text()
        self.assertIn('<html lang="en">',html)
        self.assertIn('noindex,nofollow',html)
        self.assertNotRegex(html,r'<(?:form|textarea)\b|tcm-measure|reader-events')
        js=(guide.ROOT/'js/terms.js').read_text()
        self.assertNotRegex(js,r'\b(?:fetch|gtag|localStorage|sessionStorage|sendBeacon|XMLHttpRequest)\b|\.innerHTML\b')

    def test_routes(self):
        page=(guide.ROOT/'podcast/index.html').read_text()
        for entry in guide.ENTRIES:
            self.assertNotIn(entry.post,guide.HOLD)
            self.assertRegex(entry.key, '^[a-z][a-z-]*$')
            for key in entry.related:
                self.assertIn(key,guide.BY_KEY)
            if entry.episode:
                segment=page.split('class="episode" id="ep'+entry.episode+'">')[1].split('class="episode"')[0]
                self.assertIn('data-term-lookup',segment)
            if entry.check:
                self.assertIn(entry.check[2],range(len(entry.check[1])))
        for id in guide.HOLD:
            path=next((guide.ROOT/'posts').glob(id+'-*.html'))
            self.assertNotIn('data-term-lookup',path.read_text())

    def test_migration_fails_closed(self):
        with self.assertRaises(ValueError):
            guide.patch_article('<article>No original toolbar</article>',[])
        text='<head></head><div class="reader-tools"></div>'
        changed=guide.patch_article(text,[])
        self.assertEqual(guide.patch_article(changed,[]),changed)
        self.assertEqual(changed.count('data-term-lookup'),1)

    def test_asset_order_and_duplicates(self):
        html = '<head>' + guide.ASSETS + '<style></style></head><div class="reader-tools"></div>'
        ready = guide.patch_article(html, [])
        self.assertIn(guide.ASSETS + '<style>', ready)
        self.assertEqual(guide.patch_article(ready, []), ready)
        for invalid in (ready.replace(guide.CSS, ''), ready + guide.SCRIPT, ready.replace(guide.ASSETS, '') + guide.ASSETS):
            with self.assertRaisesRegex(ValueError, 'assets'):
                guide.patch_article(invalid, [])

    def test_archive_projects_only_public_forms(self):
        # Check the generator as well as the committed page. No definitions,
        # questions, votes, URLs or external sources belong in the search hint.
        expected = [[e.key, e.name, e.han, e.reading, e.aliases, e.post.lstrip("0")]
                    for e in guide.ENTRIES]
        generator = runpy.run_path(str(guide.ROOT / 'regenerate-archive.py'))
        for page in ((guide.ROOT/'archive.html').read_text(), generator['generate_archive']({}, {})):
            indexes = re.findall(r'data-term-index="([^"]*)"', page)
            self.assertEqual(len(indexes), 1)
            self.assertEqual(json.loads(html.unescape(indexes[0])), expected)
            self.assertLess(page.index('/js/terms.js?'), page.index('/js/archive-search.js?'))

    def test_latest_episode_pairs(self):
        for key, episode in [('dongzhi', '29'), ('fluids', '30')]:
            self.assertEqual(guide.BY_KEY[key].episode, episode)
            guide_html = (guide.ROOT/'terms/index.html').read_text()
            entry = guide_html.split('class="entry" id="'+key+'"')[1].split('</details>')[0]
            self.assertIn('href="/podcast/#ep'+episode+'"', entry)

    def test_explicit_feedback_only(self):
        panel = guide.vote_panel()
        self.assertIn('hidden id="guide-vote"',panel)
        self.assertIn('/privacy.html#term-votes',panel)
        self.assertIn('id="term-votes"',(guide.ROOT/'privacy.html').read_text())
        vote = (guide.ROOT/'js/guide-votes.js').read_text()
        self.assertNotRegex(vote, r"\b(?:gtag|dataLayer|sendBeacon|XMLHttpRequest|setItem|innerHTML)\b|\.value\b")
        for guard in ('event.isTrusted', "credentials:'omit'", "referrerPolicy:'no-referrer'",
                      "mode:'same-origin'", "method:'HEAD'", "redirect:'error'", "cache:'no-store'"):
            self.assertIn(guard,vote)
        self.assertEqual(vote.count('fetch('),1)
        self.assertIn("fetch('/terms/tally/' + code + '.txt'",vote)
        self.assertNotIn('check.txt',vote)
        self.assertIn('guide-votes.js', (guide.ROOT/'terms/index.html').read_text())
