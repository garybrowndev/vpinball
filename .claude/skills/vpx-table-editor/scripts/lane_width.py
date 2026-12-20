"""Where do collidable walls cross a horizontal line? Use it to measure a lane before placing a spinner, gate or trigger.

  python -I lane_width.py <pack folder> --y 1100 1115 1130 [--x 600 860]

Prints, per y, every crossing of a collidable surface or rubber outline (x, part name) inside the x range, sorted.
A lane is the gap between two neighbouring crossings; a ball is 50 units across.
"""
import argparse, glob, json, os


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pack"); ap.add_argument("--y", type=float, nargs="+", required=True)
    ap.add_argument("--x", type=float, nargs=2, default=(-1e9, 1e9))
    a = ap.parse_args()
    polys = []
    for f in glob.glob(os.path.join(a.pack, "parts", "*.json")):
        with open(f, encoding="utf-8") as fh:
            j = json.load(fh)
        if j.get("$type") not in ("surface", "rubber") or not j.get("collidable", True):
            continue
        q = [(d["center"]["x"], d["center"]["y"]) for d in j.get("dragpoints", [])]
        if len(q) >= 2:
            polys.append((os.path.basename(f)[:-5], q))
    for y in a.y:
        hits = []
        for name, q in polys:
            for i in range(len(q)):
                (x1, y1), (x2, y2) = q[i], q[(i + 1) % len(q)]
                if (y1 - y) * (y2 - y) < 0:
                    x = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                    if a.x[0] < x < a.x[1]:
                        hits.append((round(x, 1), name))
        hits.sort()
        gaps = [f"{hits[i][0]}..{hits[i + 1][0]} ({hits[i + 1][0] - hits[i][0]:.0f})" for i in range(len(hits) - 1)]
        print(f"y={y:g}: {hits}\n   gaps: {', '.join(gaps)}")


if __name__ == "__main__":
    main()
