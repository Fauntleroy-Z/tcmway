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

    def test_workflow_order(self):
        workflow = (gate.SOURCE / ".github/workflows/deploy.yml").read_text()
        checks = ["verify-category-registry.py", "scripts/verify-release.py", "du -sm",
                  "actions/upload-pages-artifact@", 'git add -- "$output"', "git push"]
        positions = [workflow.index(term) for term in checks]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn("git add -A", workflow)


if __name__ == "__main__":
    unittest.main()
