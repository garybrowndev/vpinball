"""Render a manual's top-view playfield figure so that 1 pixel = 1 VPX unit, plus a gridded copy for reading positions.

    python -I -X utf8 render_figure.py render <manual.pdf> <page> <x0> <y0> <x1> <y1> <width VPU> <out stem>
    python -I render_figure.py zoom <image.png> <x0> <y0> <x1> <y1> <scale> <out.png>

render: x0..y1 is the playfield's wood frame on that page in PDF points. Find it from the figure's longest vertical
and horizontal lines (PyMuPDF page.get_drawings()); for Elvira's p17 switch figure it is 195.98, 124.16, 450.06,
686.52. Width is the playfield width in VPX units (952 for a 20.25 in Stern playfield: def.h, 47.06 units per inch);
the height follows from the frame's aspect. Writes <stem>.png and <stem>_grid.png (lines every 50, labels every 100).
zoom: crop a region of a rendered figure and enlarge it with a 10-unit grid, to read a part's position to +-3 units.
Only vector figures render sharply this way: check page.get_drawings() returns thousands of paths, not a few images.
"""
import sys


def render(pdf, page, x0, y0, x1, y1, width, stem):
    import fitz
    from PIL import Image, ImageDraw
    x0, y0, x1, y1, width = map(float, (x0, y0, x1, y1, width))
    k = width / (x1 - x0)                      # pixels per PDF point
    d = fitz.open(pdf)
    pm = d[int(page) - 1].get_pixmap(matrix=fitz.Matrix(k, k), clip=fitz.Rect(x0, y0, x1, y1))
    pm.save(stem + '.png')
    im = Image.open(stem + '.png').convert('RGB')
    g = im.copy()
    dr = ImageDraw.Draw(g)
    for x in range(0, im.size[0], 50):
        dr.line([(x, 0), (x, im.size[1])], fill=(255, 0, 0) if x % 100 == 0 else (255, 180, 180))
        if x % 100 == 0:
            for y in range(0, im.size[1], 200):
                dr.text((x + 2, y + 2), str(x), fill=(255, 0, 0))
    for y in range(0, im.size[1], 50):
        dr.line([(0, y), (im.size[0], y)], fill=(0, 0, 255) if y % 100 == 0 else (180, 180, 255))
        if y % 100 == 0:
            for x in range(0, im.size[0], 200):
                dr.text((x + 2, y + 2), str(y), fill=(0, 0, 255))
    g.save(stem + '_grid.png')
    print('rendered', im.size, 'at %.2f dpi' % (k * 72))


def zoom(src, x0, y0, x1, y1, scale, out):
    from PIL import Image, ImageDraw
    x0, y0, x1, y1, k = map(int, (x0, y0, x1, y1, scale))
    im = Image.open(src).convert('RGB').crop((x0, y0, x1, y1)).resize(((x1 - x0) * k, (y1 - y0) * k), Image.NEAREST)
    dr = ImageDraw.Draw(im)
    for x in range((x0 // 10 + 1) * 10, x1, 10):
        dr.line([((x - x0) * k, 0), ((x - x0) * k, im.size[1])], fill=(255, 0, 0) if x % 50 == 0 else (255, 200, 200))
        if x % 50 == 0:
            dr.text(((x - x0) * k + 2, 2), str(x), fill=(255, 0, 0))
    for y in range((y0 // 10 + 1) * 10, y1, 10):
        dr.line([(0, (y - y0) * k), (im.size[0], (y - y0) * k)], fill=(0, 0, 255) if y % 50 == 0 else (200, 200, 255))
        if y % 50 == 0:
            dr.text((2, (y - y0) * k + 2), str(y), fill=(0, 0, 255))
    im.save(out)
    print('zoom written', out)


if __name__ == '__main__':
    {'render': render, 'zoom': zoom}[sys.argv[1]](*sys.argv[2:])
