"""Calcula la página de cada sección del PDF para el índice (segunda pasada)."""
import json, subprocess
secs = json.load(open("herramientas/reporte_final/secciones.json"))
n = int(subprocess.check_output(["pdfinfo", "docs/reporte-final.pdf"]).decode().split("Pages:")[1].split()[0])
res = {}
for p in range(3, n + 1):
    t = subprocess.check_output(["pdftotext", "-f", str(p), "-l", str(p), "docs/reporte-final.pdf", "-"]).decode()
    if "......" in t:
        continue
    for s in secs:
        if s not in res and s in t.split("\n", 3)[0:3].__str__():
            res[s] = p
json.dump(res, open("herramientas/reporte_final/paginas.json", "w"), ensure_ascii=False)
print(res)
