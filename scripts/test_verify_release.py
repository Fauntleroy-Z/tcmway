"""Release contract tests. Fixtures stay in temporary directories."""
from datetime import date
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("release_gate", Path(__file__).with_name("verify-release.py"))
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)

TODAY = date(2026, 12, 13)
NOTICE = '<meta name="robots" content="noindex,nofollow"><h1>Editorial correction</h1>'
POST = '<div class="meta">December 12, 2026 · By Ollie</div>{"datePublished":"2026-12-12"}'


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.site = self.root / "site"
        self.manifest = self.root / "approved.txt"
        (self.site / "posts").mkdir(parents=True)
        self.notice = self.site / "posts" / gate.HOLD
        self.notice.write_text(NOTICE)
        self.post = self.site / "posts/01-example.html"
        self.post.write_text(POST)
        self.categories = {name: {"slugs": []} for name in gate.CATEGORIES}
        self.categories["foundations"]["slugs"] = ["01-example"]
        self.categories["held"] = {"slugs": ["31-how-a-cold"], "archive_only": True}

    def inventory(self):
        return gate.inventory(self.site, self.categories, TODAY)

    def test_notice_needs_no_article_date(self):
        self.assertEqual(set(self.inventory()), {self.post.name})

    def test_hold_cannot_be_undone(self):
        for content in ("", NOTICE + "<article>withdrawn</article>", NOTICE + POST):
            with self.subTest(content=content), self.assertRaisesRegex(ValueError, "#31"):
                self.notice.write_text(content)
                self.inventory()

    def test_bad_dates(self):
        cases = {
            "missing": "<p>Undated</p>",
            "invalid": POST.replace("12, 2026", "32, 2026"),
            "schema": POST.replace("2026-12-12", "2026-12-14"),
            "invalid_schema": POST.replace('"2026-12-12"', "null"),
            "future": POST.replace("12, 2026", "14, 2026").replace("2026-12-12", "2026-12-14"),
        }
        for label, source in cases.items():
            with self.subTest(label=label), self.assertRaises(ValueError):
                self.post.write_text(source)
                self.inventory()

    def test_unregistered_and_ambiguous(self):
        for slugs in ([], ["01-example"]):
            with self.subTest(slugs=slugs), self.assertRaisesRegex(ValueError, "category"):
                self.categories["foundations"]["slugs"] = slugs
                self.categories["taiyang"]["slugs"] = slugs
                self.inventory()

    def test_size_boundary(self):
        total = self.post.stat().st_size + self.notice.stat().st_size
        with patch.object(gate, "MAX_BYTES", total):
            gate.validate_package(self.site)
            (self.site / "extra").write_bytes(b"x")
            with self.assertRaisesRegex(ValueError, "exceeds"):
                gate.validate_package(self.site)

    def test_private_files_rejected(self):
        (self.site / "draft.md").write_text("internal")
        with self.assertRaisesRegex(ValueError, "Internal"):
            gate.validate_package(self.site)

    def test_private_directories_even_for_public_file_types(self):
        for relative in (".hermes/image.png", ".workbuddy/state.json", "podcast/scripts/ep31-clean.txt",
                         "staging/page.html", "_preview/preview.html", "scripts/data.json", ".git/config"):
            with self.subTest(relative=relative):
                candidate = self.site / relative
                candidate.parent.mkdir(parents=True, exist_ok=True)
                candidate.write_text("fixture")
                with self.assertRaisesRegex(ValueError, "Internal directory"):
                    gate.validate_package(self.site)
                candidate.unlink()

    def test_writeback_is_narrow(self):
        before = {"rss.xml": "old"}
        self.assertEqual(gate.changes(before, {"rss.xml": "new"}), ["rss.xml"])
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            gate.changes(before, {**before, "posts/unreviewed.html": "new"})
        with self.assertRaisesRegex(ValueError, "deleted"):
            gate.changes(before, {})
        with self.assertRaisesRegex(ValueError, "Non-idempotent"):
            gate.changes(before, {"rss.xml": "new"}, repeat=True)

    def test_guard_failed_build_has_no_manifest(self):
        (self.site / "feed.xml").write_bytes(b"rss.xml")
        (self.site / "rss.xml").write_text("<rss/>")
        with patch.object(gate, "registry", return_value=self.categories), \
                patch.object(gate, "rebuild", side_effect=ValueError("failed generation")), \
                self.assertRaisesRegex(ValueError, "failed generation"):
            gate.release(self.site, self.manifest)
        self.assertFalse(self.manifest.exists())

    def test_index_membership_rejects_duplicates_and_omissions(self):
        for entries in (["01", "01"], [], ["01", "31"]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                gate.exact("archive", entries, {"01"})

    def test_rejects_hold_link_in_other_pages(self):
        (self.site / "index.html").write_text(f'<a href="/posts/{gate.HOLD}">Old</a>')
        with self.assertRaisesRegex(ValueError, "#31 returned"):
            gate.verify_indexes(self.site, self.inventory())

    def reader_scripts(self):
        (self.site / "js").mkdir()
        for name in gate.READER_SCRIPTS:
            (self.site / "js" / f"{name}.js").write_bytes(b"abc")

    def test_reader_cache_only_changes_local_source_attributes(self):
        self.reader_scripts()
        prefix = ('<!-- <script src="/js/term-lookup.js?v=comment"></script> -->\r\n'
                  '<script>const s = \'<script src="/js/read-aloud.js?v=demo">\';</script>'
                  '<script src="https://example.org/js/listen.js?v=third"></script>\r\n'
                  '<span>Yīn · 阴 — /js/reader-events.js?v=literal</span>\r\n')
        links = ('<script defer src="/js/reader-events.js?v=20261222-r1"></script>\r\n'
                 '<script\n src=\'/js/term-lookup.js\'></script>')
        self.post.write_bytes((prefix + links).encode())
        self.assertEqual(gate.version_readers(self.site), (1, 2))
        tagged = links.replace("20261222-r1", "ba7816bf8f01").replace("lookup.js", "lookup.js?v=ba7816bf8f01")
        self.assertEqual(self.post.read_bytes(), (prefix + tagged).encode())
        self.assertEqual(gate.version_readers(self.site), (0, 0))
        (self.site / "js/term-lookup.js").write_bytes(b"abcd")
        self.assertEqual(gate.version_readers(self.site), (1, 1))
        self.assertIn("term-lookup.js?v=88d4266fd4e6", self.post.read_text())
        self.assertIn("reader-events.js?v=ba7816bf8f01", self.post.read_text())

    def test_narration_fallback_uses_same_player_and_hash(self):
        self.reader_scripts()
        legacy = self.site / "js/listen.js"
        legacy.write_bytes(b"legacy")
        retry = self.site / "js/read-aloud-fallback.js"
        tag = """<script src="/js/read-aloud.js?v=old" onerror="this.onerror=null;this.src='/js/listen.js?v=old'"></script>"""
        expected = ("""<script src="/js/read-aloud.js?v=ba7816bf8f01" onerror="this.onerror=null;"""
                    """const retry=document.createElement('script');retry.src='/js/read-aloud-fallback.js?v=ba7816bf8f01';"""
                    """this.after(retry)"></script>""")
        self.post.write_text(tag)
        self.assertEqual(gate.version_readers(self.site), (1, 2))
        self.assertEqual(self.post.read_text(), expected)
        self.assertEqual(retry.read_bytes(), b"abc")
        self.assertEqual(gate.version_readers(self.site), (0, 0))
        (self.site / "js/read-aloud.js").write_bytes(b"abcd")
        self.assertEqual(gate.version_readers(self.site), (1, 2))
        self.assertEqual(self.post.read_text(), expected.replace("ba7816bf8f01", "88d4266fd4e6"))
        self.assertEqual(retry.read_bytes(), b"abcd")
        self.assertEqual(legacy.read_bytes(), b"legacy")

    def test_narration_fallback_only_for_real_legacy_handlers(self):
        self.reader_scripts()
        tag = """<script src="/js/read-aloud.js?v=old" onerror="this.onerror=null;this.src='/js/listen.js?v=old'"></script>"""
        self.notice.write_text(tag)
        self.post.write_text("<!-- " + tag + " -->")
        self.assertEqual(gate.version_readers(self.site), (0, 0))
        self.assertEqual(self.notice.read_text(), tag)
        self.assertFalse((self.site / gate.RETRY_FILE).exists())
        for invalid in (tag.replace("this.onerror=null;", ""), tag.replace("read-aloud", "reader-events"),
                        tag.replace("onerror=", 'onerror="extra" onerror='), tag.replace("v=old'", "v=old&extra'")):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "fallback"):
                self.post.write_text(invalid)
                gate.version_readers(self.site)

    def test_narration_fallback_cannot_shadow_existing_file(self):
        self.reader_scripts()
        retry = self.site / gate.RETRY_FILE
        retry.write_bytes(b"reserved")
        (self.site / "feed.xml").symlink_to("rss.xml")
        (self.site / "rss.xml").write_text("<rss/>")
        with self.assertRaisesRegex(ValueError, "reserved"):
            gate.release(self.site, self.manifest)
        self.assertEqual(retry.read_bytes(), b"reserved")
        self.assertFalse(self.manifest.exists())

    def test_reader_cache_excludes_hold_and_all_writeback_pages(self):
        self.reader_scripts()
        pages = [self.notice] + [self.site / name for name in gate.GENERATED if name.endswith(".html")]
        tag = '<script defer src="/js/reader-events.js?v=before"></script>'
        for page in pages:
            page.parent.mkdir(exist_ok=True, parents=True)
            page.write_text(tag)
        self.assertEqual(gate.version_readers(self.site), (0, 0))
        self.assertTrue(all(page.read_text() == tag for page in pages))
        (self.site / "archive.html").write_text("<article><a data-term-lookup></a></article>" + tag)
        with self.assertRaisesRegex(ValueError, "writeback"):
            gate.version_readers(self.site)

    def test_cache_rejects_invalid_script_or_unexpected_parameters(self):
        self.reader_scripts()
        self.post.write_text('<script src="/js/term-lookup.js?v=1&amp;mode=two"></script>')
        with self.assertRaisesRegex(ValueError, "Unexpected reader script URL"):
            gate.version_readers(self.site)
        (self.site / "js/term-lookup.js").unlink()
        with self.assertRaisesRegex(ValueError, "Invalid reader script"):
            gate.version_readers(self.site)

    def test_workflow_order(self):
        workflow = (gate.SOURCE / ".github/workflows/deploy.yml").read_text()
        checks = ["verify-category-registry.py", "scripts/verify-release.py", "du -sm",
                  "actions/upload-pages-artifact@", 'git add -- "$output"', "git push"]
        positions = [workflow.index(term) for term in checks]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn("git add -A", workflow)


if __name__ == "__main__":
    unittest.main()
