# -*- coding: utf-8 -*-
import pathlib
from PIL import Image, ImageDraw, ImageFont

OUT = pathlib.Path(__file__).parent
FONT = r"C:\Windows\Fonts\arial.ttf"
BOLD = r"C:\Windows\Fonts\arialbd.ttf"

W, H = 2400, 1500
BG = (255, 255, 255)
INK = (28, 32, 40)
MUTED = (90, 98, 110)
BLUE = (37, 99, 235)
LIGHT = (239, 244, 255)
GREY = (246, 247, 249)
LINE = (180, 188, 200)


def font(size, bold=False):
    return ImageFont.truetype(BOLD if bold else FONT, size)


def canvas():
    img = Image.new("RGB", (W, H), BG)
    return img, ImageDraw.Draw(img)


def box(d, xy, title, subtitle="", fill=LIGHT, border=BLUE, title_size=42, sub_size=30):
    x1, y1, x2, y2 = xy
    d.rounded_rectangle(xy, radius=18, fill=fill, outline=border, width=4)
    tf = font(title_size, True)
    tw = d.textlength(title, font=tf)
    d.text(((x1 + x2 - tw) / 2, y1 + 18), title, font=tf, fill=INK)
    if subtitle:
        sf = font(sub_size)
        lines = subtitle.split("\n")
        total = len(lines) * (sub_size + 8)
        y = (y1 + y2) / 2 - total / 2 + sub_size
        for line in lines:
            lw = d.textlength(line, font=sf)
            d.text(((x1 + x2 - lw) / 2, y), line, font=sf, fill=MUTED)
            y += sub_size + 8


def arrow(d, start, end, color=MUTED, width=4):
    d.line([start, end], fill=color, width=width)
    ex, ey = end
    sx, sy = start
    if abs(ex - sx) >= abs(ey - sy):
        direction = 1 if ex > sx else -1
        d.polygon([(ex, ey), (ex - 18 * direction, ey - 10), (ex - 18 * direction, ey + 10)], fill=color)
    else:
        direction = 1 if ey > sy else -1
        d.polygon([(ex, ey), (ex - 10, ey - 18 * direction), (ex + 10, ey - 18 * direction)], fill=color)


def title(d, text):
    f = font(56, True)
    w = d.textlength(text, font=f)
    d.text(((W - w) / 2, 40), text, font=f, fill=INK)


def architecture():
    img, d = canvas()
    title(d, "Архитектура SiMu")

    box(d, (860, 150, 1540, 260), "Клиент", "браузер", fill=GREY, border=LINE)
    box(d, (900, 320, 1500, 430), "nginx (edge)", "точка входа, балансировка", fill=LIGHT)
    arrow(d, (1200, 260), (1200, 318))

    for i, x in enumerate((520, 960, 1400)):
        box(d, (x, 500, x + 380, 610), "api-gateway " + str(i + 1), "JWT, лимиты", fill=LIGHT)
        arrow(d, (1200, 430), (x + 190, 498))

    services = [
        ("auth-service", "вход, токены, OAuth", 260),
        ("user-service", "профиль", 660),
        ("music-service", "каталог, S3", 1060),
        ("playlist-service", "плейлисты", 1460),
    ]
    for name, sub, x in services:
        box(d, (x, 700, x + 360, 830), name, sub, fill=LIGHT)
        arrow(d, (x + 180, 612), (x + 180, 698))

    for name, x in (("auth-db", 260), ("user-db", 660), ("music-db", 1060), ("playlist-db", 1460)):
        box(d, (x, 950, x + 360, 1050), name, "PostgreSQL 16", fill=GREY, border=LINE)
        arrow(d, (x + 180, 832), (x + 180, 948))

    box(d, (1860, 500, 2280, 620), "Redis", "кэш, токены", fill=GREY, border=LINE)
    box(d, (1860, 680, 2280, 800), "Kafka", "события", fill=GREY, border=LINE)
    box(d, (1860, 860, 2280, 980), "MinIO", "аудиофайлы", fill=GREY, border=LINE)
    d.line([(1740, 765), (1858, 560)], fill=LINE, width=3)
    d.line([(1740, 765), (1858, 740)], fill=LINE, width=3)
    d.line([(1740, 765), (1858, 920)], fill=LINE, width=3)

    f = font(34)
    d.text((260, 1120), "Шлюз проверяет токен и маршрутизирует запрос;", font=f, fill=MUTED)
    d.text((260, 1180), "чтение каталога идёт в реплики music-service напрямую.", font=f, fill=MUTED)
    d.text((260, 1240), "У каждого сервиса своя база, общих таблиц нет.", font=f, fill=MUTED)
    img.save(OUT / "fig1-architecture.png")


def data():
    img, d = canvas()
    title(d, "Данные по сервисам")

    columns = [
        ("auth-service", ["users", "refresh_tokens", "email_tokens", "login_audit", "outbox_events"], 100),
        ("user-service", ["profiles", "outbox_events", "processed_events"], 640),
        ("music-service", ["music", "processed_events"], 1180),
        ("playlist-service", ["playlists", "playlist_music", "user_playlists", "idempotency_keys"], 1720),
    ]
    for name, tables, x in columns:
        box(d, (x, 200, x + 520, 340), name, "своя база PostgreSQL", fill=LIGHT)
        y = 400
        for table in tables:
            box(d, (x + 20, y, x + 500, y + 90), table, "", fill=GREY, border=LINE, title_size=36)
            y += 110
    f = font(34)
    d.text((150, 1080), "Связи между базами отсутствуют: сервисы обмениваются только идентификаторами", font=f, fill=MUTED)
    d.text((150, 1140), "и событиями. Аудит-поля created_at и updated_at есть во всех таблицах,", font=f, fill=MUTED)
    d.text((150, 1200), "удаление выполняется мягко через deleted_at.", font=f, fill=MUTED)
    img.save(OUT / "fig2-data.png")


def deployment():
    img, d = canvas()
    title(d, "Варианты развёртывания")

    box(d, (80, 150, 1120, 1280), "", "", fill=GREY, border=LINE)
    d.text((120, 180), "Docker Compose", font=font(44, True), fill=INK)
    box(d, (120, 260, 1080, 400), "nginx :8081", "точка входа", fill=LIGHT)
    box(d, (120, 440, 580, 580), "api-gateway", "реплики", fill=LIGHT)
    box(d, (620, 440, 1080, 580), "services", "auth, user, music, playlist", fill=LIGHT)
    box(d, (120, 620, 1080, 760), "PostgreSQL x4", "свои базы у каждого сервиса", fill=GREY, border=LINE)
    box(d, (120, 800, 580, 940), "Redis", "кэш и токены", fill=GREY, border=LINE)
    box(d, (620, 800, 1080, 940), "Kafka", "события", fill=GREY, border=LINE)
    box(d, (120, 980, 1080, 1120), "MinIO, MailHog, Prometheus, Grafana", "инфраструктура", fill=GREY, border=LINE)

    box(d, (1220, 150, 2320, 1280), "", "", fill=GREY, border=LINE)
    d.text((1260, 180), "Kubernetes (kind)", font=font(44, True), fill=INK)
    box(d, (1260, 260, 2280, 400), "Ingress", "nginx-ingress", fill=LIGHT)
    box(d, (1260, 440, 1740, 580), "Deployment: gateway", "3 реплики", fill=LIGHT)
    box(d, (1800, 440, 2280, 580), "Deployment: services", "по 1–2 реплики", fill=LIGHT)
    box(d, (1260, 620, 2280, 760), "Service + ConfigMap + Secret", "маршрутизация и конфигурация", fill=GREY, border=LINE)
    box(d, (1260, 800, 2280, 940), "HPA, PDB, NetworkPolicy", "автомасштабирование и изоляция", fill=GREY, border=LINE)
    box(d, (1260, 980, 2280, 1120), "Prometheus, Grafana, Jaeger", "мониторинг", fill=GREY, border=LINE)

    img.save(OUT / "fig3-deployment.png")


architecture()
data()
deployment()
print("figures written")