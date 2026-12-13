import fitz, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(ROOT, "evidence", "preview")
os.makedirs(out, exist_ok=True)
jobs = [("print/wall-floor.pdf", "wall-floor", 0.42),
        ("print/board-standing-f05.pdf", "board-standing-f05", 0.30),
        ("print/board-wall-f05.pdf", "board-wall-f05", 0.36),
        ("print/plate-200x60.pdf", "plate-200x60", 4.0),
        ("print/replacement-guide.pdf", "guide-p1", 1.3),
        ("print/replacement-guide.pdf", "guide-p2", 1.3, 1)]
for job in jobs:
    src, name, zoom = job[0], job[1], job[2]
    pageno = job[3] if len(job) > 3 else 0
    doc = fitz.open(os.path.join(ROOT, src))
    page = doc[pageno]
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    path = os.path.join(out, name + ".png")
    if max(pix.width, pix.height) > 2200:
        zoom2 = 2200.0 / max(pix.width, pix.height) * zoom
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom2, zoom2), alpha=False)
    pix.save(path)
    print(name, pix.width, "x", pix.height)
    doc.close()