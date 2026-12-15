
from docx import Document
p = r"C:\Users\vllad\IdeaProjects\SiMu-backend\SiMu-backend\docs\Лист_задания_Синкевич.docx"
d = Document(p)


def set_cell_text(cell, text):
    for par in cell.paragraphs[1:]:
        par._element.getparent().remove(par._element)
    par = cell.paragraphs[0]
    runs = par.runs
    if not runs:
        par.add_run(text)
        return
    runs[0].text = text
    for r in runs[1:]:
        r._element.getparent().remove(r._element)


# full name in the student line
for par in d.paragraphs:
    for r in par.runs:
        if r.text == "Синкевича В.А.":
            r.text = "Синкевича Владислава Александровича"

# full name in the signature cell
for table in d.tables:
    seen = set()
    for row in table.rows:
        for cell in row.cells:
            if id(cell._tc) in seen:
                continue
            seen.add(id(cell._tc))
            if "Синкевич В.А." in cell.text:
                set_cell_text(cell, cell.text.replace("Синкевич В.А.", "Синкевич Владислав Александрович"))

# remove yellow highlight everywhere
for par in d.paragraphs:
    for r in par.runs:
        r.font.highlight_color = None
for table in d.tables:
    for row in table.rows:
        for cell in row.cells:
            for par in cell.paragraphs:
                for r in par.runs:
                    r.font.highlight_color = None
d.save(p)
print("ok")
