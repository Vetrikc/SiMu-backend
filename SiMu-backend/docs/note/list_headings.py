
from docx import Document
d = Document(r"C:\Users\vllad\IdeaProjects\SiMu-backend\SiMu-backend\docs\note\Пояснительная_записка_SiMu.docx")
for p in d.paragraphs:
    if p.style.name.startswith("Heading 1"):
        print("H1:", p.text)
