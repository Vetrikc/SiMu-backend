# -*- coding: utf-8 -*-
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

FONT = "Times New Roman"
MONO = "Consolas"

TABLE_CAPTIONS = {
    ("Требование", "Описание"): "Функциональные требования к системе",
    ("Показатель", "Значение"): "Нефункциональные требования",
    ("Признак", "Облачный сервис", "SiMu"): "Сравнение с облачными музыкальными сервисами",
    ("Сервис", "Ответственность", "База"): "Назначение сервисов и их базы данных",
    ("Событие", "Издатель", "Потребитель", "Ключ"): "События и их потребители",
    ("Угроза", "Мера"): "Основные угрозы и меры защиты",
    ("Компонент", "Версия", "Назначение"): "Технологический стек",
    ("Таблица", "Ключевые поля", "Индексы"): "Основные таблицы базы данных",
    ("Код", "HTTP", "Когда"): "Формат и коды ошибок API",
    ("Профиль", "RPS", "p50, мс", "p99, мс"): "Результаты нагрузочных испытаний",
    ("Уровень", "Что проверяет", "Время"): "Уровни тестирования",
    ("Сценарий", "RPS", "p99", "Комментарий"): "Текущие показатели производительности",
    ("Конфигурация", "RPS", "Онлайн", "MAU"): "Оценка ёмкости по пользователям",
    ("Механизм", "Что защищает"): "Механизмы идемпотентности",
    ("Параметр", "Значение", "Зачем"): "Параметры виртуальных потоков и таймаутов",
    ("Кэш", "TTL", "Инвалидация"): "Кэши и их инвалидация",
    ("Решение", "Эффект", "Цена"): "Эффект и цена инженерных решений",
    ("Метрика", "До", "После"): "Показатели до и после оптимизации",
    ("Отказ", "Поведение системы"): "Поведение системы при отказах компонентов",
    ("Критерий", "Монолит", "Микросервисы"): "Сравнение монолитной и микросервисной архитектуры",
    ("Метод", "Путь", "Назначение"): "Основные эндпоинты API",
}

_table_no = 0


def reset_tables():
    global _table_no
    _table_no = 0



def setup(document):
    reset_tables()
    section = document.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(3.0)
    section.right_margin = Cm(1.5)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.header_distance = Cm(1.27)
    section.footer_distance = Cm(1.27)

    normal = document.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(11)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    normal.paragraph_format.line_spacing = 1.2
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.first_line_indent = Cm(1.25)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # page number in the footer, no number on the title page
    section.different_first_page_header_footer = True
    footer_par = section.footer.paragraphs[0]
    footer_par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer_par.add_run()
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)

    for name, size, before, after in (
            ("Heading 1", 16, 20, 6),
            ("Heading 2", 14, 18, 6),
            ("Heading 3", 13, 16, 4)):
        style = document.styles[name]
        style.font.name = FONT
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True
        if name == "Heading 1":
            style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            style.paragraph_format.first_line_indent = Cm(1.2)


def h1(document, text):
    p = document.add_heading(text, level=1)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    return p


def h2(document, text):
    return document.add_heading(text, level=2)


def p(document, text, bold=False, italic=False, first_indent=True):
    par = document.add_paragraph()
    par.paragraph_format.first_line_indent = Cm(1.25) if first_indent else Cm(0)
    par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run = par.add_run(text)
    run.bold = bold
    run.italic = italic
    return par


def bullets(document, items):
    for item in items:
        par = document.add_paragraph(style="List Bullet")
        par.paragraph_format.left_indent = Cm(1.0)
        par.add_run(item)


def numbered(document, items):
    for item in items:
        par = document.add_paragraph(style="List Number")
        par.paragraph_format.left_indent = Cm(1.0)
        par.add_run(item)


def table(document, header, rows, widths=None, caption=None):
    global _table_no
    _table_no += 1
    if caption is None:
        caption = TABLE_CAPTIONS.get(tuple(header), " / ".join(header))

    t = document.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, title in enumerate(header):
        hdr[i].text = ""
        run = hdr[i].paragraphs[0].add_run(title)
        run.bold = True
        run.font.size = Pt(11)
    for row in rows:
        cells = t.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(value))
            run.font.size = Pt(11)
    if widths:
        total = sum(widths)
        scale = 16.0 / total if total > 16.0 else 1.0
        for row in t.rows:
            for i, width in enumerate(widths):
                row.cells[i].width = Cm(width * scale)

    cap = document.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.first_line_indent = Cm(0)
    cap.paragraph_format.space_before = Pt(2)
    cap.paragraph_format.space_after = Pt(6)
    cap_run = cap.add_run("Таблица " + str(_table_no) + " — " + caption)
    cap_run.italic = True
    cap_run.font.name = FONT
    cap_run.font.size = Pt(11)

    document.add_paragraph()
    return t


def code(document, text):
    for line in text.strip("\n").split("\n"):
        par = document.add_paragraph()
        par.paragraph_format.line_spacing = 1.0
        par.paragraph_format.space_after = Pt(0)
        par.paragraph_format.left_indent = Cm(0.6)
        run = par.add_run(line if line else " ")
        run.font.name = MONO
        run.font.size = Pt(9)
        run.element.rPr.rFonts.set(qn("w:eastAsia"), MONO)
    document.add_paragraph()


def image(document, path, width_cm, caption):
    par = document.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.first_line_indent = Cm(0)
    par.add_run().add_picture(path, width=Cm(min(width_cm, 16.0)))
    cap = document.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = cap.add_run(caption)
    run.font.size = Pt(11)
    run.italic = True


def page_break(document):
    document.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

def toc_field(document):
    """Word TOC field: fills itself when the document is opened or F9 is pressed."""
    par = document.add_paragraph()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = 'TOC \\o "1-3" \\h \\z \\u'
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")

    r1 = par.add_run()
    r1._r.append(begin)
    r2 = par.add_run()
    r2._r.append(instr)
    r3 = par.add_run()
    r3._r.append(sep)
    par.add_run("Оглавление обновится при открытии документа или по клавише F9.")
    r5 = par.add_run()
    r5._r.append(end)

    settings = document.settings.element
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    settings.append(update)
