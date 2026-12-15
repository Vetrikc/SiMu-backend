# -*- coding: utf-8 -*-
import os
import pathlib
import subprocess
import sys

from docx import Document

HERE = pathlib.Path(__file__).parent
os.environ.setdefault("NOTE_DOCS", str(HERE.parent))
sys.path.insert(0, str(HERE))

import note_style as s
import note_part1 as p1
import note_part2 as p2
import note_extra as e
import note_backend as b
import note_backend2 as b2
import note_figures as fig
import note_appendices as ap
import note_backend3 as b3
import note_backend4 as b4
import note_appendices2 as ap2

OUT = HERE / "Пояснительная_записка_SiMu.docx"

doc = Document()
s.setup(doc)

p1.title_page(doc)
b2.referat(doc)
p1.toc(doc)
p1.introduction(doc)
p1.analysis(doc)
e.extra_analysis(doc)
p1.architecture(doc)
e.extra_architecture(doc)
e.extra_request_path(doc)
p2.implementation(doc)
e.extra_implementation(doc)
e.extra_idempotency(doc)
p2.testing(doc)
e.extra_testing(doc)
p2.performance(doc)
e.extra_performance(doc)
p2.deployment(doc)
e.extra_deployment(doc)
e.frontend(doc)
b.backend(doc)
b2.backend_more(doc)
b3.backend_more2(doc)
b4.backend_more3(doc)
p2.conclusion(doc)
p2.sources(doc)
p2.appendices(doc)
e.extra_appendix(doc)
e.extra_schema(doc)
ap.appendices_more(doc)
ap2.appendices_extra(doc)
fig.figures_appendix(doc)

doc.save(str(OUT))
print("saved", OUT, OUT.stat().st_size // 1024, "KB")

soffice = r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"
if pathlib.Path(soffice).exists():
    subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(HERE), str(OUT)],
                   check=False, capture_output=True, timeout=300)
    pdf = OUT.with_suffix(".pdf")
    if pdf.exists():
        data = pdf.read_bytes()
        pages = data.count(b"/Type /Page") - data.count(b"/Type /Pages")
        print("pdf pages:", pages)