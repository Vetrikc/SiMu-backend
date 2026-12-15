
import pathlib, re
pdf = pathlib.Path(r"C:\Users\vllad\IdeaProjects\SiMu-backend\SiMu-backend\docs\note").joinpath("Пояснительная_записка_SiMu.pdf")
if not pdf.exists():
    print("no pdf"); raise SystemExit
data = pdf.read_bytes()
pages = len(re.findall(rb"/Type\s*/Page[^s]", data))
print("pdf bytes", len(data), "pages", pages)
