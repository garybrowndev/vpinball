"""Top-down map of a VPX JSON pack (the folder -Convert writes), drawn over the playfield artwork.

Use it to see where lanes, walls, ramps and switches really are before placing a part, and to check an
edit afterwards. Coordinates are VPX units (table.json left/top/right/bottom), y grows downwards.

  python -I plot_pack.py <pack folder> <out.png> [--region x0 y0 x1 y1] [--highlight name ...]
                         [--labels all|switches|none] [--no-art] [--lights]

Colours: walls grey (dashed = not collidable), rubbers black, ramps orange (width drawn), triggers green,
spinners/gates magenta (bar = length at rotation), kickers blue, targets red, primitives dots (labels only when
highlighted), highlighted parts yellow.
"""
import argparse, glob, json, math, os, sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle


def load(pack):
    with open(os.path.join(pack, "table.json"), encoding="utf-8") as f:
        table = json.load(f)
    parts = {}
    for p in glob.glob(os.path.join(pack, "parts", "*.json")):
        with open(p, encoding="utf-8") as f:
            parts[os.path.splitext(os.path.basename(p))[0]] = json.load(f)
    return table, parts


def find_image(pack, name):
    if not name:
        return None
    for p in glob.glob(os.path.join(pack, "images", "*")):
        base, ext = os.path.splitext(os.path.basename(p))
        if base.lower() == name.lower() and ext.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
            return p
    return None


def pts(part):
    return [(d["center"]["x"], d["center"]["y"]) for d in part.get("dragpoints", [])]


def xy(part):
    c = part.get("center") or part.get("position")
    return (c["x"], c["y"]) if c else None


def bar(ax, c, rot_deg, length, color, lw=3):
    # Spinner/gate rotation 0 spans the x axis; the ball passes along y.
    a = math.radians(rot_deg)
    dx, dy = math.cos(a) * length / 2, math.sin(a) * length / 2
    ax.plot([c[0] - dx, c[0] + dx], [c[1] - dy, c[1] + dy], color=color, lw=lw, solid_capstyle="butt", zorder=6)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pack"); ap.add_argument("out")
    ap.add_argument("--region", nargs=4, type=float)
    ap.add_argument("--highlight", nargs="*", default=[])
    ap.add_argument("--labels", default="switches", choices=["all", "switches", "none"])
    ap.add_argument("--no-art", action="store_true")
    ap.add_argument("--lights", action="store_true")
    a = ap.parse_args()

    table, parts = load(a.pack)
    L, T, R, B = table["left"], table["top"], table["right"], table["bottom"]
    x0, y0, x1, y1 = a.region if a.region else (L, T, R, B)
    hl = {h.lower() for h in a.highlight}
    w = 10 if not a.region else 12
    h = w * (y1 - y0) / max(1.0, (x1 - x0))
    fig, ax = plt.subplots(figsize=(w, min(h, 40)), dpi=110)

    img = None if a.no_art else find_image(a.pack, table.get("image"))
    if img:
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        ax.imshow(Image.open(img).convert("RGB"), extent=(L, R, B, T), alpha=0.55, zorder=0)

    def label(name, c, color, force=False):
        if a.labels == "none" and not force:
            return
        if a.labels == "switches" and not force and not name.lower().startswith(("sw", "kicker", "magna", "mecha", "spinner", "target")):
            return
        ax.text(c[0] + 4, c[1] - 4, name, fontsize=7, color=color, zorder=9,
                bbox=dict(facecolor="white", alpha=0.6, lw=0, pad=0.5))

    for name, p in sorted(parts.items()):
        t = p.get("$type")
        on = name.lower() in hl
        hc = "yellow" if on else None
        if t == "surface":
            q = pts(p)
            if len(q) >= 3:
                solid = p.get("collidable", True)
                ax.add_patch(Polygon(q, closed=True, fill=on, facecolor="yellow", alpha=0.9 if solid else 0.5,
                                     edgecolor=hc or ("dimgray" if solid else "silver"), lw=2 if on else 1,
                                     ls="-" if solid else "--", zorder=3))
                if on or a.labels == "all":
                    cx = sum(v[0] for v in q) / len(q); cy = sum(v[1] for v in q) / len(q)
                    label(name, (cx, cy), "black", force=True)
        elif t == "rubber":
            q = pts(p)
            if q:
                ax.plot([v[0] for v in q] + [q[0][0]], [v[1] for v in q] + [q[0][1]], color=hc or "black", lw=1.5, zorder=4)
        elif t == "ramp":
            q = pts(p)
            if len(q) >= 2:
                wb = p.get("width_bottom", 20); wt = p.get("width_top", 20)
                ax.plot([v[0] for v in q], [v[1] for v in q], color=hc or "darkorange", lw=max(1.0, (wb + wt) / 2 / 8),
                        alpha=0.45, zorder=2, solid_capstyle="round")
                ax.plot([v[0] for v in q], [v[1] for v in q], color=hc or "darkorange", lw=0.8, zorder=5)
                ax.annotate("", xy=q[-1], xytext=q[-2], arrowprops=dict(arrowstyle="->", color="darkorange"), zorder=5)
                if on or a.labels == "all":
                    label(name, q[len(q) // 2], "darkorange", force=True)
        elif t in ("spinner", "gate"):
            c = xy(p)
            bar(ax, c, p.get("rotation", 0), p.get("length", 80), hc or "magenta")
            label(name, c, "purple", force=on or t == "spinner")
        elif t == "trigger":
            c = xy(p); q = pts(p)
            if p.get("shape", 1) == 0 and len(q) >= 3:  # shape 0 = invisible polygon trigger (assumed)
                ax.add_patch(Polygon(q, closed=True, fill=False, edgecolor=hc or "green", ls=":", zorder=5))
            ax.add_patch(Circle(c, p.get("radius", 25) * 0.4, color=hc or "green", alpha=0.8, zorder=6))
            label(name, c, "darkgreen", force=on)
        elif t == "kicker":
            c = xy(p)
            ax.add_patch(Circle(c, p.get("radius", 25), fill=False, edgecolor=hc or "blue", lw=2, zorder=6))
            label(name, c, "blue", force=on)
        elif t == "hittarget":
            c = xy(p)
            ax.add_patch(Circle(c, 10, color=hc or "red", zorder=6))
            label(name, c, "red", force=on)
        elif t in ("bumper", "flipper"):
            c = xy(p)
            ax.add_patch(Circle(c, p.get("radius", p.get("base_radius", 20)), fill=False, edgecolor=hc or "teal", lw=2, zorder=6))
            label(name, c, "teal", force=True)
        elif t == "primitive":
            c = xy(p)
            if c:
                ax.plot([c[0]], [c[1]], ".", color=hc or "gray", ms=6 if on else 2, zorder=5)
                if on:
                    label(name, c, "black", force=True)
        elif t == "light" and (a.lights or on):
            c = xy(p)
            if c:
                ax.plot([c[0]], [c[1]], "*", color=hc or "gold", ms=5, zorder=5)
                if on:
                    label(name, c, "black", force=True)

    missing = [h for h in a.highlight if h.lower() not in {n.lower() for n in parts}]
    ax.set_xlim(x0, x1); ax.set_ylim(y1, y0); ax.set_aspect("equal")
    ax.set_title(f"{os.path.basename(os.path.dirname(os.path.abspath(a.pack)))}  region {int(x0)},{int(y0)}-{int(x1)},{int(y1)}", fontsize=9)
    ax.grid(True, lw=0.3, alpha=0.5)
    fig.tight_layout(); fig.savefig(a.out)
    print(f"wrote {a.out}  parts={len(parts)}  art={'yes' if img else 'no'}" + (f"  NOT FOUND: {missing}" if missing else ""))


if __name__ == "__main__":
    sys.exit(main())
