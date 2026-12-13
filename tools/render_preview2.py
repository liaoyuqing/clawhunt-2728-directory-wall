import fitz, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(ROOT, "evidence", "preview")
jobs = [("print/wall-alpha.pdf", "wall-alpha", 0.42),
        ("digital/screen-landscape-p01.pdf", "screen-landscape-p01", 0.55),
        ("digital/screen-portrait-p01.pdf", "screen-portrait-p01", 0.32)]
for src, name, zoom in jobs:
    doc = fitz.open(os.path.join(ROOT, src))
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    p = os.path.join(out, name + ".png")
    pix.save(p)
    print(name, pix.width, "x", pix.height)
    doc.close()