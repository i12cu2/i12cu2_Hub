"""Real conversion tests (skip gracefully when a dependency is absent)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fileepy import convert
from fileepy.core.errors import MissingDependency


class ConversionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="fileepy-tests-"))

    def do_convert(self, src: Path, target_fmt: str, name: str) -> Path:
        job = convert(src, target_fmt, self.tmp / name)
        if job.state.value == "failed" and "Missing dependency" in (job.error or ""):
            self.skipTest(job.error)
        self.assertEqual(job.state.value, "completed", job.error)
        self.assertTrue(job.outputs)
        return job.outputs[0]

    def test_png_to_jpg_and_webp(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow not installed")
        img = self.tmp / "img.png"
        Image.new("RGB", (32, 24), (10, 120, 200)).save(img)
        jpg = self.do_convert(img, "jpg", "out.jpg")
        self.do_convert(jpg, "webp", "out.webp")

    def test_txt_to_pdf(self):
        txt = self.tmp / "note.txt"
        txt.write_text("hello world", encoding="utf-8")
        self.do_convert(txt, "pdf", "note.pdf")

    def test_csv_xlsx_roundtrip(self):
        csv = self.tmp / "t.csv"
        csv.write_text("name,age\nann,30", encoding="utf-8")
        xlsx = self.do_convert(csv, "xlsx", "t.xlsx")
        self.do_convert(xlsx, "csv", "t2.csv")

    def test_docx_html(self):
        txt = self.tmp / "d.txt"
        txt.write_text("line one", encoding="utf-8")
        docx = self.do_convert(txt, "docx", "d.docx")
        self.do_convert(docx, "html", "d.html")

    def test_srt_ass(self):
        srt = self.tmp / "s.srt"
        srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nhi\n", encoding="utf-8")
        self.do_convert(srt, "ass", "s.ass")

    def test_json_yaml(self):
        js = self.tmp / "j.json"
        js.write_text('{"a": 1, "b": [2, 3]}', encoding="utf-8")
        self.do_convert(js, "yaml", "j.yaml")

    def test_html_markdown(self):
        htm = self.tmp / "p.html"
        htm.write_text("<h1>Title</h1><p>Hello <b>world</b></p>", encoding="utf-8")
        out = self.do_convert(htm, "md", "p.md")
        self.assertIn("Title", out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
