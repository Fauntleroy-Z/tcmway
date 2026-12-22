"""Regression tests for the static catalog. Fixtures never alter the checkout."""
import os
import runpy
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import ask_ollie_catalog as catalog

class CatalogTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.site = Path(scratch.name)
        for name in (catalog.SNOW,catalog.WINTER,catalog.CATALOG,"archive.html","library/index.html","rss.xml","sitemap.xml","llms.txt"):
            target=self.site/name
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(catalog.ROOT/name,target)

    def edit(self,name,old,new):
        p=self.site/name
        text=p.read_text()
        self.assertIn(old,text)
        p.write_text(text.replace(old,new,1))

    def reject(self,pattern):
        with self.assertRaisesRegex(ValueError,pattern):
            catalog.verify(self.site)

    def test_reviewed_catalog(self):
        catalog.verify(self.site)

    def test_template_only_change(self):
        self.edit(catalog.SNOW,"<body","<!-- template QA -->\n<body")
        catalog.verify(self.site)

    def test_content_drift(self):
        self.edit(catalog.SNOW,"All three labels point","Two labels point")
        self.reject("Reviewed source changed")

    def test_missing_anchor(self):
        self.edit(catalog.SNOW,'id="translation"','id="renamed"')
        self.reject("Missing or duplicate anchor")

    def test_duplicate_anchor(self):
        self.edit(catalog.WINTER,'id="faq"','id="calligraphy"')
        self.reject("Missing or duplicate anchor")

    def test_reordered_noindex(self):
        self.edit(catalog.SNOW,"</head>",'<meta content="noindex" name="robots"></head>')
        self.reject("Source is noindex")

    def test_canonical_drift(self):
        self.edit(catalog.SNOW,'<link rel="canonical" href="'+catalog.ORIGIN+catalog.SNOW+'">','<link rel="canonical" href="https://example.invalid/">')
        self.reject("Canonical differs")

    def test_unlisted_source(self):
        self.edit("sitemap.xml","<loc>"+catalog.ORIGIN+catalog.SNOW+"</loc>","<loc>https://example.invalid/</loc>")
        self.reject("Source withdrawn or unlisted")

    def test_missing_rss_source(self):
        self.edit("rss.xml","<link>"+catalog.ORIGIN+catalog.WINTER+"</link>","<link>https://example.invalid/</link>")
        self.reject("Source withdrawn or unlisted")

    def test_catalog_added_to_index(self):
        self.edit("sitemap.xml","</urlset>","<url><loc>"+catalog.ORIGIN+"ask-ollie/index.html</loc></url></urlset>")
        self.reject("Catalog entered public indexes")

    def test_source_reference_removed(self):
        self.edit(catalog.SNOW,'href="'+catalog.HKO+'"','href="https://example.invalid/"')
        # Change the actual source list if this URL also occurs in the introductory box.
        p=self.site/catalog.SNOW;text=p.read_text()
        start=text.index('<h2 id="sources">')
        text=text[:start]+text[start:].replace(catalog.HKO,"https://example.invalid/",1)
        p.write_text(text)
        self.reject("Reviewed source changed")

    def test_catalog_link_mutation(self):
        self.edit(catalog.CATALOG,"/"+catalog.SNOW+"#translation","/private/notes.html")
        self.reject("Catalog differs from reviewed link map")

    def test_free_text(self):
        self.edit(catalog.CATALOG,"</main>","<input></main>")
        self.reject("Unexpected free-text input")

    def test_tracking(self):
        self.edit(catalog.CATALOG,"</head>",'<script src="/js/tcm-measure.js"></script></head>')
        self.reject("Unexpected tracking")

    def test_catalog_deleted_but_entry_remains(self):
        (self.site/catalog.CATALOG).unlink()
        self.reject("Dangling Ask Ollie entry")

    def test_archive_via_cron_without_importable_scripts_package(self):
        with patch.dict(os.environ, GITHUB_WORKSPACE=str(self.site)), \
             patch.dict("sys.modules", {"scripts.ask_ollie_catalog": None}):
            generator = runpy.run_path(str(catalog.ROOT / "regenerate-archive.py"))
            archive = generator["generate_archive"]({}, {})
        self.assertIn(catalog.render_archive_questions(), archive)

    def test_archive_route_drift(self):
        self.edit("archive.html", "/ask-ollie/#translation", "/ask-ollie/#counting")
        self.reject("Archive differs")

    def test_archive_orphan(self):
        (self.site/catalog.CATALOG).unlink()
        self.reject("Dangling Ask Ollie entry: archive")

    def test_duplicate_card_target(self):
        self.edit(catalog.CATALOG, "</main>", '<div id="counting"></div></main>')
        self.reject("Duplicate question anchor")

    def test_deliberate_removal(self):
        self.edit("archive.html", catalog.render_archive_questions(), "")
        (self.site/catalog.CATALOG).unlink()
        for name in (catalog.SNOW,catalog.WINTER,"library/index.html"):
            self.edit(name,'href="/ask-ollie/"','href="/library/"')
        catalog.verify(self.site)

if __name__ == "__main__":
    unittest.main()
