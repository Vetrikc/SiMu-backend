# -*- coding: utf-8 -*-
import pathlib
from docx import Document

SRC = pathlib.Path(r"C:\Users\vllad\Downloads\лист задания (1).docx")
OUT = pathlib.Path(r"C:\\Users\\vllad\\IdeaProjects\\SiMu-backend\\SiMu-backend\\docs\\Лист_задания_Синкевич.docx")
OUT2 = pathlib.Path(r"C:\Users\vllad\Downloads\лист задания (заполнен).docx")

d = Document(str(SRC))


def set_cell_text(cell, text):
    for p in cell.paragraphs[1:]:
        p._element.getparent().remove(p._element)
    p = cell.paragraphs[0]
    runs = p.runs
    if not runs:
        p.add_run(text)
        return
    runs[0].text = text
    for r in runs[1:]:
        r._element.getparent().remove(r._element)


paras = d.paragraphs

# P12: student name (feminine -> masculine, another student)
p = paras[12]
for i, r in enumerate(p.runs):
    if r.text == "йся":
        r.text = "гося"
    if r.text == "Сидорейко Полины":
        r.text = "Синкевича В.А."
    if r.text == " Олеговны":
        r.text = ""

# P14: topic
p = paras[14]
for r in p.runs:
    if r.text == "Разработка ":
        r.text = "Разработка сервиса стриминга музыки"
    if r.text == "приложения для планирования и учета ежедневных задач":
        r.text = ""

# table 1: initial data
t1 = d.tables[1]
set_cell_text(t1.cell(0, 0), "3.1 Система контроля версий Git, удалённый репозиторий GitHub.")
set_cell_text(t1.cell(1, 0), "3.2 Язык программирования высокого уровня: Java 21, платформа Spring Boot. "
                             "СУБД PostgreSQL 16, Redis, Apache Kafka, объектное хранилище MinIO.")
set_cell_text(t1.cell(2, 0), "3.3 Интегрированная среда разработки: IntelliJ IDEA.")
set_cell_text(t1.cell(3, 0), "3.4 Система сборки и управления зависимостями: Gradle. "
                             "Контейнеризация: Docker, Kubernetes.")

# table 2: contents of the explanatory note
contents = [
    "Лист задания",
    "Содержание",
    "Реферат",
    "Введение",
    "1 Анализ предметной области и требований",
    "2 Архитектура системы (паттерны, взаимодействие сервисов)",
    "3 Реализация (ООП, сериализация JSON, обработка текста)",
    "4 Тестирование (unit- и интеграционные тесты)",
    "5 Производительность и масштабирование",
    "6 Развёртывание и эксплуатация (Docker, Kubernetes)",
    "7 Клиентское приложение (локализация RU/EN)",
    "8 Инженерные решения бэкенда",
    "9 Заключение",
    "Список использованных источников",
    "Приложение А. Основные эндпоинты API",
    "Приложение Б. Конфигурация сервиса",
    "Приложение В. Пример запроса и ответа",
    "Приложение Г. Фрагмент схемы базы данных",
    "Приложение Д. Реализация TokenService",
    "Приложение Е. Схема outbox и служебных таблиц",
    "Приложения Ж–Н. Docker Compose, Kubernetes, тесты, глоссарий, нагрузка, примеры API",
]
t2 = d.tables[2]
for i, text in enumerate(contents):
    set_cell_text(t2.cell(i, 0), text)

# table 3: graphic material
t3 = d.tables[3]
set_cell_text(t3.cell(0, 0), "5 листов формата А4 (рисунки 1–5)")
set_cell_text(t3.cell(1, 0), "Архитектура системы, схема данных по сервисам, варианты развёртывания")
set_cell_text(t3.cell(2, 0), "Интерфейс пользователя: главная страница, страница входа")

# replace student name and year wherever they occur in tables
seen = set()
for table in d.tables:
    for row in table.rows:
        for cell in row.cells:
            if id(cell._tc) in seen:
                continue
            seen.add(id(cell._tc))
            txt = cell.text
            if "Сидорейко" in txt:
                set_cell_text(cell, txt.replace("Сидорейко П.О.", "Синкевич В.А.").replace("Сидорейко", "Синкевич В.А."))
            if "2025" in txt:
                set_cell_text(cell, txt.replace("2025", "2026"))

d.save(str(OUT))
OUT2.write_bytes(OUT.read_bytes())
print("saved", OUT)
