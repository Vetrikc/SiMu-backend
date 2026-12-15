# -*- coding: utf-8 -*-
import pathlib
import markdown

base = pathlib.Path(__file__).parent
md_text = (base / "ONBOARDING.md").read_text(encoding="utf-8")

md = markdown.Markdown(extensions=["toc", "tables", "fenced_code", "sane_lists", "md_in_html"],
                       extension_configs={"toc": {"toc_depth": "2-3"}})
body = md.convert(md_text)
toc = md.toc

page = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SiMu — онбординг-манифест</title>
<style>
  :root { --ink:#1f2328; --muted:#57606a; --line:#d8dee4; --bg:#ffffff; --panel:#f6f8fa; --accent:#2563eb; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif; color:var(--ink); background:var(--bg); line-height:1.55; }
  .layout { display:grid; grid-template-columns:320px minmax(0,1fr); min-height:100vh; }
  aside { position:sticky; top:0; height:100vh; overflow:auto; padding:20px 16px; border-right:1px solid var(--line); background:var(--panel); font-size:13px; }
  aside h1 { font-size:16px; margin:0 0 12px; }
  aside ul { list-style:none; padding-left:0; margin:0; }
  aside ul ul { padding-left:14px; margin:4px 0 8px; }
  aside li { margin:3px 0; }
  aside a { color:var(--muted); text-decoration:none; }
  aside a:hover { color:var(--accent); }
  main { padding:32px 48px 80px; max-width:1050px; }
  h1 { font-size:30px; margin-top:0; }
  h2 { margin-top:42px; padding-bottom:6px; border-bottom:1px solid var(--line); font-size:23px; }
  h3 { margin-top:30px; font-size:18px; }
  a { color:var(--accent); }
  code { background:var(--panel); border:1px solid var(--line); border-radius:4px; padding:1px 5px; font-size:0.9em; }
  pre { background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:14px; overflow:auto; }
  pre code { background:none; border:none; padding:0; font-size:12.5px; }
  table { border-collapse:collapse; width:100%; margin:14px 0; font-size:14px; }
  th, td { border:1px solid var(--line); padding:7px 9px; text-align:left; vertical-align:top; }
  th { background:var(--panel); }
  blockquote { border-left:4px solid var(--line); margin:12px 0; padding:4px 14px; color:var(--muted); background:var(--panel); }
  @media (max-width:900px) { .layout { grid-template-columns:1fr; } aside { position:static; height:auto; border-right:none; border-bottom:1px solid var(--line); } main { padding:20px; } }
</style>
</head>
<body>
<div class="layout">
<aside>
<h1>SiMu · онбординг</h1>
__TOC__
</aside>
<main>
__BODY__
</main>
</div>
</body>
</html>
"""
page = page.replace("__TOC__", toc).replace("__BODY__", body)
(base / "ONBOARDING.html").write_text(page, encoding="utf-8")
print("html chars", len(page))
