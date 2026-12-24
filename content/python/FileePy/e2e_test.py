"""End-to-end conversion tests for FileePy (uses installed deps)."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fileepy import convert

tmp = Path(tempfile.mkdtemp(prefix="fileepy-e2e-"))
print("workdir:", tmp)

def check(name, job, expect_ok=True):
    ok = job.state.value == "completed"
    print(f"  [{'PASS' if ok == expect_ok else 'FAIL'}] {name}: {job.state.value} {job.error or ''}")
    assert ok == expect_ok, name
    return job

# 1. Image PNG -> JPG -> WEBP
from PIL import Image
img = tmp / "sample.png"
Image.new("RGB", (40, 30), (200, 30, 60)).save(img)
j = check("png->jpg", convert(img, "jpg", tmp / "out.jpg"))
check("jpg->webp", convert(j.outputs[0], "webp", tmp / "out.webp"))

# 2. TXT -> MD -> PDF
txt = tmp / "note.txt"
txt.write_text("# Hello\nworld line", encoding="utf-8")
check("txt->pdf", convert(txt, "pdf", tmp / "note.pdf"))

# 3. CSV -> XLSX -> CSV
csv = tmp / "table.csv"
csv.write_text("name,age\nann,30\nbob,25", encoding="utf-8")
j = check("csv->xlsx", convert(csv, "xlsx", tmp / "table.xlsx"))
check("xlsx->csv", convert(j.outputs[0], "csv", tmp / "table2.csv"))

# 4. TXT -> DOCX -> HTML
j = check("txt->docx", convert(txt, "docx", tmp / "note.docx"))
check("docx->html", convert(j.outputs[0], "html", tmp / "note.html"))

# 5. SRT -> ASS via pysubs2
srt = tmp / "sub.srt"
srt.write_text("1\n00:00:01,000 --> 00:00:03,000\nhello\n", encoding="utf-8")
check("srt->ass", convert(srt, "ass", tmp / "sub.ass"))

# 6. JSON -> YAML (route through data converter)
js = tmp / "data.json"
js.write_text('{"a": 1, "b": [2, 3]}', encoding="utf-8")
check("json->yaml", convert(js, "yaml", tmp / "data.yaml"))

# 7. multi-step PDF -> TXT (pypdf)
pdf = tmp / "note.pdf"
check("pdf->txt", convert(pdf, "txt", tmp / "back.txt"))

# 8. HTML -> Markdown (stdlib)
htm = tmp / "page.html"
htm.write_text("<h1>Title</h1><p>Hello <b>world</b></p>", encoding="utf-8")
check("html->md", convert(htm, "md", tmp / "page.md"))

print("E2E ALL PASS")
