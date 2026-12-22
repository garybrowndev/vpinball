"""Apply an edit recipe (JSON) to an unpacked VPX pack and its sidecar script.

  python -I apply_recipe.py <recipe.json> --pack <pack folder> [--vbs-in <sidecar.vbs> --vbs-out <EDIT.vbs>] [--dry-run] [--test]
  python -I apply_recipe.py <recipe.json> --pack <edited pack> --orig <untouched pack> --back <pack unpacked from the new .vpx>
        the read-back: every value of the recipe as it was, as written and as the finished table has it, and that nothing else changed (exit 1)

Recipe format (see references/recipes/*.json):
{
  "table_set": {"angle_tilt_min": 6.6, "angle_tilt_max": 6.6},
  "parts": [
    {"op": "clone",  "from": "sw62", "to": "ShieldSpinner", "set": {"center": {"x": 702, "y": 1112}, "rotation": 12}},
    {"op": "set",    "name": "sw21", "set": {"enabled": false}},
    {"op": "move",   "name": "Post_LOutlaneAdj", "by": [0, 12.3]},
    {"op": "delete", "name": "OldThing"}
  ],
  "drawn": [{"at": [39, 1318.2], "radius": 14, "by": [0, 12.3], "meshes": ["Hw2Metal", "Hw2Rubber"]}],
  "script": [
    {"find": "exact text", "replace": "new text", "count": 1, "why": "..."},
    {"append": "Sub ShieldSpinner_Spin : ... : End Sub", "why": "..."}
  ],
  "test_script": [ like "script", only with --test: lines for a test copy, e.g. one that logs the new value while the table plays ]
}

Rules it enforces, so a recipe fails loudly instead of half-applying:
- every "find" must occur exactly "count" times (default 1) in each script it edits, or nothing is written;
- "set" and "table_set" keys must already exist (a misspelt key would be silently ignored by VPX's loader);
  prefix a key with "+" to add a key on purpose;
- a cloned name must not exist yet; it is added to table.json "parts" right after its source;
- "move" shifts a part's centre, position and every drag point; "drawn" shifts what several parts' shared meshes show there: every piece
  (connected triangles) that lies wholly within "radius" of "at" (VPX units, seen from above). It names the pieces that only reach into the
  circle and stay. It refuses a mesh with no piece there, and one whose part is itself moved, turned or scaled.
Script edits go to the pack's embedded script.vbs AND to the sidecar copy, so both stay in step
(VPX runs the sidecar when one sits beside the table; the embedded copy is the fallback).
Files are read and written as bytes-through-latin-1, so the original encoding and line endings survive.
"""
import argparse, copy, filecmp, json, math, os, struct, sys

VPU_M = 0.0254 * 1.0625 / 50   # one VPX unit in metres: the unit of a pack's .glb files (src/math/MeshGLTF.cpp, VPUTOM)
SAVE_FIELDS = {"date_saved", "save_rev"}   # table.json: VPX writes them at every save


def read_text(p):
    with open(p, "rb") as f:
        return f.read().decode("latin-1")


def write_text(p, s):
    with open(p, "wb") as f:
        f.write(s.encode("latin-1"))


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def merge(dst, src, path=""):
    for k, v in src.items():
        add = k.startswith("+")
        key = k[1:] if add else k
        if key not in dst and not add:
            raise SystemExit(f"set: key '{path}{key}' does not exist in the part (prefix with + to add it)")
        if isinstance(v, dict) and isinstance(dst.get(key), dict):
            merge(dst[key], v, f"{path}{key}.")
        else:
            dst[key] = v


def shift(j, by, name):
    """Move a part: its centre, its position and every drag point."""
    spots = [j[k] for k in ("center", "position") if isinstance(j.get(k), dict) and "x" in j[k]]
    spots += [d["center"] for d in j.get("dragpoints", [])]
    if not spots:
        raise SystemExit(f"move: '{name}' has no centre, position or drag points")
    for s in spots:
        s["x"] = round(s["x"] + by[0], 4)
        s["y"] = round(s["y"] + by[1], 4)


def edit_script(text, steps, label):
    for s in steps:
        if "append" in s:
            nl = "\r\n" if "\r\n" in text else "\n"
            text = text.rstrip("\r\n") + nl + nl + s["append"].replace("\n", nl) + nl
            continue
        n = text.count(s["find"])
        want = s.get("count", 1)
        if n != want:
            raise SystemExit(f"{label}: expected {want} of {s['find']!r}, found {n}")
        text = text.replace(s["find"], s["replace"])
    return text


# ---- meshes: a pack's .glb, one mesh, POSITION = x, height, y in metres
class Glb:
    def __init__(self, path):
        with open(path, "rb") as f:
            self.b = bytearray(f.read())
        n = struct.unpack_from("<I", self.b, 12)[0]
        self.j = json.loads(bytes(self.b[20:20 + n]))
        self.bin = 20 + n + 8
        prim = self.j["meshes"][0]["primitives"]
        if len(prim) != 1:
            raise SystemExit(f"{path}: {len(prim)} primitives in the mesh, 1 expected")
        self.pos = self.j["accessors"][prim[0]["attributes"]["POSITION"]]
        self.idx = self.j["accessors"][prim[0]["indices"]]

    def _off(self, acc):
        return self.bin + self.j["bufferViews"][acc["bufferView"]].get("byteOffset", 0) + acc.get("byteOffset", 0)

    def points(self):
        """[(x, y, height)] in VPX units"""
        o = self._off(self.pos)
        return [(x / VPU_M, y / VPU_M, z / VPU_M) for x, z, y in (struct.unpack_from("<3f", self.b, o + 12 * i) for i in range(self.pos["count"]))]

    def triangles(self):
        size, code = {5121: (1, "B"), 5123: (2, "H"), 5125: (4, "I")}[self.idx["componentType"]]
        n = self.idx["count"]
        v = struct.unpack_from("<%d%s" % (n, code), self.b, self._off(self.idx))
        return [v[i:i + 3] for i in range(0, n, 3)]

    def pieces(self):
        """The mesh's connected pieces, as lists of vertex numbers. Vertices at one place are one: a hard edge has several"""
        up = list(range(self.pos["count"]))

        def top(i):
            while up[i] != i:
                up[i] = up[up[i]]; i = up[i]
            return i
        first = {}
        for i, p in enumerate(self.points()):
            up[top(i)] = top(first.setdefault(tuple(round(c, 3) for c in p), i))
        for a, b, c in self.triangles():
            up[top(b)] = top(a); up[top(c)] = top(a)
        out = {}
        for i in range(len(up)):
            out.setdefault(top(i), []).append(i)
        return list(out.values())

    def move(self, which, by):
        o = self._off(self.pos)
        for i in which:
            x, z, y = struct.unpack_from("<3f", self.b, o + 12 * i)
            struct.pack_into("<3f", self.b, o + 12 * i, x + by[0] * VPU_M, z, y + by[1] * VPU_M)
        v = [struct.unpack_from("<3f", self.b, o + 12 * i) for i in range(self.pos["count"])]
        self.pos["min"], self.pos["max"] = [min(c) for c in zip(*v)], [max(c) for c in zip(*v)]

    def bytes(self):
        js = json.dumps(self.j, separators=(",", ":")).encode()
        js += b" " * (-len(js) % 4)
        rest = bytes(self.b[self.bin - 8:])   # the binary chunk with its header
        return struct.pack("<4sII", b"glTF", 2, 20 + len(js) + len(rest)) + struct.pack("<I4s", len(js), b"JSON") + js + rest


def move_drawn(pack, d, glbs):
    """One "drawn" step. glbs: path -> Glb, the meshes changed so far (written by main once everything is checked)"""
    for name in d["meshes"]:
        part = load(os.path.join(pack, "parts", name + ".json"))
        still = all(abs(part["position"][k]) < 1e-6 and abs(part["size"][k] - 1) < 1e-6 for k in "xyz") \
            and all(abs(part[k]) < 1e-6 for k in part if k.startswith(("prim_rot", "prim_trans")))
        if not still:
            raise SystemExit(f"drawn: '{name}' is itself moved, turned or scaled: its mesh does not lie in table coordinates")
        path = os.path.join(pack, *part["mesh"].split("/"))
        g = glbs[path] if path in glbs else Glb(path)
        far = [math.hypot(x - d["at"][0], y - d["at"][1]) for x, y, _ in g.points()]
        whole, partly = [], 0
        for piece in g.pieces():
            r = [far[i] for i in piece]
            if max(r) <= d["radius"]:
                whole.append(piece)
            elif min(r) <= d["radius"]:
                partly += 1
        if not whole:
            raise SystemExit(f"drawn: mesh '{name}' has no piece within {d['radius']} of {d['at']} ({partly} reach into it)")
        near = [i for piece in whole for i in piece]
        g.move(near, d["by"])
        glbs[path] = g
        print(f"drawn {name}: {len(whole)} pieces ({len(near)} of {g.pos['count']} vertices) round {d['at']} moved by {d['by']}"
              + (f"; {partly} more reach into the circle and stay" if partly else ""))


# ---- the read-back
def flat(v, path=""):
    if isinstance(v, dict):
        for k in v:
            yield from flat(v[k], f"{path}.{k}" if path else k)
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from flat(x, f"{path}[{i}]")
    else:
        yield path, v


def same(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(a - b) <= 1e-5 * max(1, abs(a), abs(b))   # VPX stores 32-bit floats: 0.9 comes back as 0.8999999761581421
    return a == b


def show(v):
    return f"{v:g}" if isinstance(v, float) else repr(v) if isinstance(v, str) else str(v)


def read_back(pack, orig, back):
    """Compare the untouched pack, the edited one and the one unpacked from the finished .vpx. Returns the number of faults."""
    files = lambda r: {os.path.relpath(os.path.join(d, f), r) for d, _, fs in os.walk(r) for f in fs}
    fo, fp, fb = files(orig), files(pack), files(back)
    bad = 0
    for f in sorted(fp - fb):
        print(f"FAULT {f}: in the edited pack, not in the finished table"); bad += 1
    for f in sorted(fb - fp):
        print(f"FAULT {f}: in the finished table, not in the edited pack"); bad += 1
    for f in sorted(fo - fp):
        print(f"deleted {f}")
    changed = 0
    for f in sorted(fp & fb):
        o, p, b = (os.path.join(r, f) for r in (orig, pack, back))
        if f in fo and filecmp.cmp(o, b, shallow=False):
            if not filecmp.cmp(o, p, shallow=False):
                print(f"FAULT {f}: edited, but the finished table has the old one"); bad += 1
            continue
        if f.endswith(".json"):
            jo, jp, jb = (dict(flat(load(x))) if os.path.exists(x) else {} for x in (o, p, b))
            dots = []   # a moved outline: one line, not one for each drag point
            for k in sorted(set(jo) | set(jp) | set(jb)):
                vo, vp, vb = (j.get(k, "(none)") for j in (jo, jp, jb))
                if k in SAVE_FIELDS and os.path.basename(f) in ("table.json", "manifest.json") or k == "save_date":
                    continue
                if not same(vp, vb):
                    print(f"FAULT {f} {k}: written {show(vp)}, read back {show(vb)}"); bad += 1
                elif not same(vo, vb) and k.startswith("dragpoints[") and vo != "(none)" != vb:
                    dots.append((k, vo, vb)); changed += 1
                elif not same(vo, vb):
                    print(f"{f} {k}: was {show(vo)}, written {show(vp)}, read back {show(vb)}"); changed += 1
            for axis in "xy":
                by = [vb - vo for k, vo, vb in dots if k.endswith(".center." + axis)]
                if by:
                    print(f"{f} outline: {len(by)} drag points read back {min(by):+.2f} to {max(by):+.2f} in {axis}")
            for k, vo, vb in dots:
                if ".center." not in k:
                    print(f"{f} {k}: was {show(vo)}, read back {show(vb)}")
        elif f.endswith(".vbs"):
            to, tp, tb = (read_text(x).splitlines() if os.path.exists(x) else [] for x in (o, p, b))
            if tp != tb:
                print(f"FAULT {f}: the finished table's script is not the edited one"); bad += 1
            for line in [x for x in tb if x not in set(to)]:
                print(f"{f}: new line read back: {line.strip()[:200]}"); changed += 1
        elif f.endswith(".glb") and f in fo:
            vo, vp, vb = (Glb(x).points() for x in (o, p, b))
            far = max((math.dist(a, c) for a, c in zip(vp, vb)), default=0) if len(vp) == len(vb) else 9e9
            moved = [math.dist(a, c) for a, c in zip(vo, vb) if math.dist(a, c) > 0.01]
            if far > 0.01:
                print(f"FAULT {f}: up to {far:.2f} units off what was written"); bad += 1
            elif moved:
                print(f"{f}: {len(moved)} vertices moved by {min(moved):.2f} to {max(moved):.2f} units"); changed += 1
        elif not filecmp.cmp(p, b, shallow=False):
            print(f"FAULT {f}: differs from the edited pack"); bad += 1
    print(f"read back: {changed} changes, {bad} faults, {len(fb)} files looked at")
    if not changed:
        print("FAULT the finished table is the old one"); bad += 1
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("recipe"); ap.add_argument("--pack", help="omit for a script-only recipe (no parts): only the sidecar is edited")
    ap.add_argument("--vbs-in"); ap.add_argument("--vbs-out"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--test", action="store_true", help='also apply "test_script": for a test copy only')
    ap.add_argument("--orig"); ap.add_argument("--back")
    a = ap.parse_args()
    r = load(a.recipe)
    if a.back:
        return 1 if read_back(a.pack, a.orig, a.back) else 0
    steps = r.get("script", []) + (r.get("test_script", []) if a.test else [])

    writes = {}  # path -> json object, or None to delete
    if not a.pack:
        if r.get("parts") or r.get("table_set") or r.get("drawn"):
            raise SystemExit("recipe has edits of the table or its parts: --pack is required")
        if not a.vbs_in:
            raise SystemExit("script-only recipe needs --vbs-in")
        new_side = edit_script(read_text(a.vbs_in), steps, os.path.basename(a.vbs_in))
        if a.dry_run:
            print("dry run: all checks passed, nothing written"); return
        out = a.vbs_out or a.vbs_in
        write_text(out, new_side); print(f"script edits: {len(steps)} -> {out} (no pack)")
        return
    pdir = os.path.join(a.pack, "parts")
    tpath = os.path.join(a.pack, "table.json")
    table = load(tpath)
    if r.get("table_set"):
        merge(table, r["table_set"]); print(f"table: {r['table_set']}")

    def part(name):
        p = os.path.join(pdir, name + ".json")
        if p in writes:
            return writes[p]
        if not os.path.exists(p):
            raise SystemExit(f"part '{name}' not found in {pdir}")
        return load(p)

    for op in r.get("parts", []):
        if op["op"] == "clone":
            dst = os.path.join(pdir, op["to"] + ".json")
            if os.path.exists(dst):
                raise SystemExit(f"clone: '{op['to']}' already exists")
            j = copy.deepcopy(part(op["from"]))
            merge(j, op.get("set", {}))
            writes[dst] = j
            i = table["parts"].index(op["from"]) if op["from"] in table["parts"] else len(table["parts"]) - 1
            table["parts"].insert(i + 1, op["to"])
            print(f"clone {op['from']} -> {op['to']}")
        elif op["op"] == "set":
            j = part(op["name"]); merge(j, op["set"]); writes[os.path.join(pdir, op["name"] + ".json")] = j
            print(f"set {op['name']}: {list(op['set'])}")
        elif op["op"] == "move":
            j = part(op["name"]); shift(j, op["by"], op["name"]); writes[os.path.join(pdir, op["name"] + ".json")] = j
            print(f"move {op['name']} by {op['by']}")
        elif op["op"] == "delete":
            part(op["name"]); writes[os.path.join(pdir, op["name"] + ".json")] = None
            if op["name"] in table["parts"]:
                table["parts"].remove(op["name"])
            print(f"delete {op['name']}")
        else:
            raise SystemExit(f"unknown op {op['op']}")

    spath = os.path.join(a.pack, table.get("vbs_script") or "script.vbs")
    new_embedded = edit_script(read_text(spath), steps, "embedded script.vbs") if steps else None
    new_side = None
    if a.vbs_in:
        new_side = edit_script(read_text(a.vbs_in), steps, os.path.basename(a.vbs_in))
    glbs = {}
    for d in r.get("drawn", []):
        move_drawn(a.pack, d, glbs)

    if a.dry_run:
        print("dry run: all checks passed, nothing written"); return
    for path, g in glbs.items():
        with open(path, "wb") as f:
            f.write(g.bytes())
    for p, j in writes.items():
        if j is None:
            os.remove(p)
        else:
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                json.dump(j, f, indent=2, ensure_ascii=False); f.write("\n")
    with open(tpath, "w", encoding="utf-8", newline="\n") as f:
        json.dump(table, f, indent=2, ensure_ascii=False); f.write("\n")
    if new_embedded is not None:
        write_text(spath, new_embedded); print(f"script edits: {len(steps)} -> {spath}")
    if new_side is not None:
        out = a.vbs_out or a.vbs_in
        write_text(out, new_side); print(f"script edits: {len(steps)} -> {out}")


if __name__ == "__main__":
    sys.exit(main())
