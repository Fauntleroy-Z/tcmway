"""Check routes and the public-only search surface against the source checkout."""
import io
from contextlib import redirect_stdout
import unittest
import term_guide as guide

class GuideTests(unittest.TestCase):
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
