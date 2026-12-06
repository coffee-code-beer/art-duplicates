import shutil
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from art_duplicates.report import write_report
from art_duplicates.scanner import scan


class ScannerTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name).resolve()
        self.image = Image.new("RGB", (640, 360), "lavender")
        drawing = ImageDraw.Draw(self.image)
        drawing.ellipse((35, 40, 350, 290), fill="darkred")
        drawing.rectangle((390, 52, 580, 280), fill="navy")
        self.image.save(self.root / "original.PNG")

    def test_exact_copies_in_subfolders(self):
        for folder in ("one", "two"):
            directory = self.root / folder
            directory.mkdir()
            shutil.copyfile(self.root / "original.PNG", directory / "copy.png")
        self.assertEqual(scan(self.root).matches, [])
        result = scan(self.root, recursive=True)
        self.assertEqual(result.checked, 3)
        self.assertEqual(len(result.matches), 3)
        self.assertTrue(all(match.exact for match in result.matches))

    def test_resize_and_jpeg_match_but_local_edits_remain_distinct(self):
        self.image.resize((320, 180), Image.Resampling.LANCZOS).save(
            self.root / "resaved.jpeg", quality=78
        )
        edited = self.image.copy()
        drawing = ImageDraw.Draw(edited)
        drawing.rectangle((112, 121, 132, 143), fill="white")
        edited.save(self.root / "edited.png")
        result = scan(self.root)
        self.assertEqual(len(result.matches), 1)
        match = result.matches[0]
        self.assertFalse(match.exact)
        self.assertEqual({match.first.name, match.second.name}, {"original.PNG", "resaved.jpeg"})

    def test_webp_matches_png_with_either_extension(self):
        for extension in (".webp", ".jpg"):
            with self.subTest(extension=extension):
                candidate = self.root / f"resaved{extension}"
                self.image.save(candidate, format="WEBP", lossless=True)
                result = scan(self.root)
                self.assertEqual(result.errors, [])
                self.assertEqual(result.checked, 2)
                self.assertEqual(len(result.matches), 1)
                match = result.matches[0]
                self.assertFalse(match.exact)
                self.assertEqual({match.first.name, match.second.name}, {"original.PNG", candidate.name})
                candidate.unlink()

    def test_transparency_change_remains_distinct(self):
        modified = self.image.convert("RGBA")
        ImageDraw.Draw(modified).rectangle((13, 16, 40, 55), fill=(0, 0, 0, 0))
        modified.save(self.root / "transparent.png")
        self.assertEqual(scan(self.root).matches, [])

    def test_failed_image_is_reported_without_interrupting_search(self):
        invalid = self.root / "invalid.jpg"
        invalid.write_text("invalid image", encoding="utf-8")
        shutil.copyfile(self.root / "original.PNG", self.root / "copy.png")
        result = scan(self.root)
        self.assertEqual(result.errors[0][0], invalid)
        self.assertEqual(len(result.matches), 1)

    def test_html_report_contains_local_image_links(self):
        copy = self.root / "copy & alt.png"
        shutil.copyfile(self.root / "original.PNG", copy)
        report = write_report(scan(self.root).matches, self.root)
        self.addCleanup(report.unlink)
        html = report.read_text(encoding="utf-8")
        self.assertIn(copy.as_uri(), html)
        self.assertIn("copy &amp; alt.png", html)
