#!/usr/bin/env python3
"""Builds the interactive playbook: src/*.md -> PLAYBOOK.md + index.html."""
import html
import re
import pathlib
import markdown

HERE = pathlib.Path(__file__).parent
SRC = HERE / "src"

parts = sorted(SRC.glob("part-*.md"))
md_text = "\n\n".join(p.read_text(encoding="utf-8") for p in parts)
(HERE / "PLAYBOOK.md").write_text(md_text, encoding="utf-8")

md = markdown.Markdown(extensions=["toc", "tables", "fenced_code", "sane_lists"])
body = md.convert(md_text)

# raw anchors like <a id="x"></a> are wrapped into an empty paragraph by markdown
body = re.sub(r'<p><a id="([^"]+)"></a></p>', r'<a id="\1"></a>', body)

def strip_tags(s: str) -> str:
    return html.escape(re.sub(r"<[^>]+>", "", s)).strip()

# --- headings for the sidebar -------------------------------------------------
heads = []
for m in re.finditer(r'<h([123]) id="([^"]+)"[^>]*>(.*?)</h\1>', body, re.S):
    level, hid, title = int(m.group(1)), m.group(2), strip_tags(m.group(3))
    heads.append({"level": level, "id": hid, "title": title})

nav_items = []
for h in heads:
    if h["level"] == 1:
        if h["id"] == heads[0]["id"]:
            continue          # the document title is already in the page header
        nav_items.append(f'<a class="nav-h1" href="#{h["id"]}">{h["title"]}</a>')
    elif h["level"] == 2:
        nav_items.append(f'<a class="nav-h2" href="#{h["id"]}">{h["title"]}</a>')
    else:
        nav_items.append(f'<a class="nav-h3" href="#{h["id"]}">{h["title"]}</a>')

# --- quick cards for the main blocks -----------------------------------------
cards = []
for h in heads:
    if h["level"] == 1 and h["title"].startswith("Блок"):
        rest = h["title"].split(". ", 1)
        letter = rest[0].replace("Блок", "").strip().rstrip(".")
        label = rest[1] if len(rest) > 1 else h["title"]
        cards.append(f'<a class="card" href="#{h["id"]}"><span class="card-letter">{letter}</span>'
                     f'<span>{html.escape(label)}</span></a>')
if not cards:
    cards = [f'<a class="card" href="#{h["id"]}">{h["title"]}</a>' for h in heads if h["level"] == 1]

# --- task checkboxes ----------------------------------------------------------
counter = {"n": 0}
def checkbox(m):
    counter["n"] += 1
    return (f'<li class="task"><label><input type="checkbox" data-task="{counter["n"]}">'
            f'<span>{m.group(1)}</span></label></li>')
body = re.sub(r"<li>\[ \] (.*?)</li>", checkbox, body, flags=re.S)
total_tasks = counter["n"]

# --- html --------------------------------------------------------------------
page = f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Плейбук разработки сервиса</title>
<style>
  :root {{
    --bg: #ffffff; --fg: #1a1a1a; --muted: #667085; --line: #e4e7ec;
    --accent: #2563eb; --accent-soft: #eff4ff; --code-bg: #f8fafc;
    --task: #12b76a; --warn: #b54708;
  }}
  * {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  body {{
    margin: 0; background: var(--bg); color: var(--fg);
    font: 16px/1.65 -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  }}
  header.top {{
    position: sticky; top: 0; z-index: 30; display: flex; align-items: center; gap: 16px;
    padding: 12px 24px; background: rgba(255,255,255,.92); backdrop-filter: blur(8px);
    border-bottom: 1px solid var(--line);
  }}
  header.top h1 {{ font-size: 16px; margin: 0; white-space: nowrap; }}
  header.top .spacer {{ flex: 1; }}
  .progress {{ font-size: 13px; color: var(--muted); white-space: nowrap; }}
  .progress b {{ color: var(--task); }}
  #search {{
    width: 260px; padding: 8px 12px; border: 1px solid var(--line); border-radius: 8px;
    font-size: 14px; outline: none;
  }}
  #search:focus {{ border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }}
  .layout {{ display: grid; grid-template-columns: 300px minmax(0, 1fr); gap: 32px; max-width: 1400px; margin: 0 auto; padding: 24px; }}
  aside {{
    position: sticky; top: 64px; align-self: start; max-height: calc(100vh - 88px);
    overflow-y: auto; padding-right: 8px; font-size: 14px;
  }}
  aside a {{ display: block; text-decoration: none; color: var(--muted); border-radius: 6px; padding: 3px 8px; }}
  aside a:hover {{ color: var(--accent); background: var(--accent-soft); }}
  aside a.active {{ color: var(--accent); background: var(--accent-soft); font-weight: 600; }}
  aside .nav-h1 {{ margin-top: 12px; font-weight: 700; color: var(--fg); font-size: 14px; }}
  aside .nav-h2 {{ padding-left: 8px; }}
  aside .nav-h3 {{ padding-left: 22px; font-size: 13px; }}
  main {{ min-width: 0; }}
  main h1 {{ font-size: 28px; margin: 40px 0 12px; padding-top: 8px; }}
  main h1:first-child {{ margin-top: 0; }}
  main h2 {{ font-size: 21px; margin: 32px 0 10px; }}
  main h3 {{ font-size: 17px; margin: 24px 0 8px; }}
  main p, main li {{ max-width: 900px; }}
  a {{ color: var(--accent); }}
  table {{ border-collapse: collapse; width: 100%; margin: 14px 0; font-size: 14px; }}
  th, td {{ border: 1px solid var(--line); padding: 8px 10px; text-align: left; vertical-align: top; }}
  th {{ background: #f9fafb; font-weight: 600; }}
  tr:nth-child(even) td {{ background: #fcfcfd; }}
  pre {{
    position: relative; background: var(--code-bg); border: 1px solid var(--line);
    border-radius: 10px; padding: 14px 16px; overflow-x: auto; font-size: 13px; line-height: 1.5;
  }}
  code {{ font-family: "JetBrains Mono", Consolas, monospace; font-size: 13px; }}
  :not(pre) > code {{ background: #f2f4f7; padding: 1px 5px; border-radius: 4px; }}
  .copy {{
    position: absolute; top: 8px; right: 8px; border: 1px solid var(--line); background: #fff;
    border-radius: 6px; padding: 2px 8px; font-size: 12px; cursor: pointer; color: var(--muted);
  }}
  .copy:hover {{ color: var(--accent); border-color: var(--accent); }}
  ul.tasks {{ list-style: none; padding-left: 0; }}
  li.task {{ margin: 4px 0; }}
  li.task label {{ display: flex; gap: 10px; align-items: flex-start; cursor: pointer; }}
  li.task input {{ margin-top: 4px; width: 16px; height: 16px; accent-color: var(--task); }}
  li.task input:checked + span {{ color: var(--muted); text-decoration: line-through; }}
  blockquote {{ margin: 16px 0; padding: 10px 16px; border-left: 3px solid var(--accent); background: var(--accent-soft); }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 10px; margin: 16px 0 8px; }}
  .card {{
    display: flex; gap: 10px; align-items: center; text-decoration: none; color: var(--fg);
    border: 1px solid var(--line); border-radius: 10px; padding: 12px; font-size: 14px;
  }}
  .card:hover {{ border-color: var(--accent); background: var(--accent-soft); }}
  .card-letter {{
    display: inline-flex; width: 26px; height: 26px; align-items: center; justify-content: center;
    background: var(--accent); color: #fff; border-radius: 8px; font-weight: 700; font-size: 13px;
  }}
  .hidden {{ display: none !important; }}
  @media (max-width: 900px) {{
    .layout {{ grid-template-columns: 1fr; }}
    aside {{ display: none; }}
    #search {{ width: 140px; }}
  }}
  @media print {{
    header.top, aside, .copy {{ display: none; }}
    .layout {{ display: block; padding: 0; }}
    pre {{ white-space: pre-wrap; }}
  }}
</style>
</head>
<body>
<header class="top">
  <h1>Плейбук разработки сервиса</h1>
  <input id="search" type="search" placeholder="Поиск по разделам…">
  <span class="spacer"></span>
  <span class="progress">Задачи: <b id="done">0</b> / {total_tasks}</span>
</header>
<div class="layout">
  <aside id="toc">
    <div class="cards">{''.join(cards)}</div>
    {''.join(nav_items)}
  </aside>
  <main id="content">
{body}
  </main>
</div>
<script>
  const STORE = 'simu-playbook-tasks';
  const saved = JSON.parse(localStorage.getItem(STORE) || '{{}}');
  const boxes = [...document.querySelectorAll('input[type=checkbox][data-task]')];
  const doneEl = document.getElementById('done');
  function refresh() {{
    const n = boxes.filter(b => b.checked).length;
    doneEl.textContent = n;
    localStorage.setItem(STORE, JSON.stringify(Object.fromEntries(boxes.map(b => [b.dataset.task, b.checked]))));
  }}
  boxes.forEach(b => {{
    b.checked = !!saved[b.dataset.task];
    b.addEventListener('change', refresh);
  }});
  refresh();

  document.querySelectorAll('pre').forEach(pre => {{
    const btn = document.createElement('button');
    btn.className = 'copy';
    btn.textContent = 'копировать';
    btn.onclick = async () => {{
      await navigator.clipboard.writeText(pre.querySelector('code')?.innerText || pre.innerText);
      btn.textContent = 'скопировано';
      setTimeout(() => btn.textContent = 'копировать', 1200);
    }};
    pre.appendChild(btn);
  }});

  const search = document.getElementById('search');
  search.addEventListener('input', () => {{
    const q = search.value.trim().toLowerCase();
    document.querySelectorAll('#toc a').forEach(a => {{
      a.classList.toggle('hidden', q.length > 0 && !a.textContent.toLowerCase().includes(q));
    }});
  }});

  const links = [...document.querySelectorAll('#toc a')];
  const byId = new Map(links.map(a => [a.getAttribute('href').slice(1), a]));
  const observer = new IntersectionObserver(entries => {{
    entries.forEach(e => {{
      if (!e.isIntersecting) return;
      links.forEach(l => l.classList.remove('active'));
      byId.get(e.target.id)?.classList.add('active');
    }});
  }}, {{ rootMargin: '-70px 0px -70% 0px' }});
  document.querySelectorAll('main h1, main h2, main h3').forEach(h => observer.observe(h));
</script>
</body>
</html>
"""
(HERE / "index.html").write_text(page, encoding="utf-8")
print(f"PLAYBOOK.md: {len(md_text)} chars, {md_text.count(chr(10))+1} lines")
print(f"index.html: {len(page)} chars, sections={len(heads)}, tasks={total_tasks}, cards={len(cards)}")