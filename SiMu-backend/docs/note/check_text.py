
import pathlib
base = pathlib.Path(r"C:\Users\vllad\IdeaProjects\SiMu-backend\SiMu-backend\docs\note")
for p in sorted(base.glob("*.py")):
    txt = p.read_text(encoding="utf-8")
    bad = txt.count("\ufffd")
    if bad:
        print(p.name, "bad chars:", bad)
print("checked")
