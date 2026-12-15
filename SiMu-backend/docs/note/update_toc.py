
# -*- coding: utf-8 -*-
import time, pathlib, sys
import uno
from com.sun.star.beans import PropertyValue

PORT = 2002
local = uno.getComponentContext()
resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
ctx = None
for _ in range(30):
    try:
        ctx = resolver.resolve("uno:socket,host=127.0.0.1,port=%d;urp;StarOffice.ComponentContext" % PORT)
        break
    except Exception:
        time.sleep(1)
if ctx is None:
    raise SystemExit("no connection")
desktop = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
src = pathlib.Path(r"C:\Users\vllad\IdeaProjects\SiMu-backend\SiMu-backend\docs\note") / "Пояснительная_записка_SiMu.docx"
url = uno.systemPathToFileUrl(str(src))
props = (PropertyValue("Hidden", 0, True, 0),)
doc = desktop.loadComponentFromURL(url, "_blank", 0, props)
indexes = doc.getDocumentIndexes()
for i in range(indexes.getCount()):
    indexes.getByIndex(i).update()
doc.store()
doc.close(True)
print("toc updated")
