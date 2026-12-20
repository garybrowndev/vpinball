"""Apply an edit recipe (JSON) to an unpacked VPX pack and its sidecar script.

  python -I apply_recipe.py <recipe.json> --pack <pack folder> [--vbs-in <sidecar.vbs> --vbs-out <EDIT.vbs>] [--dry-run]

Recipe format (see references/recipes/*.json):
{
  "parts": [
    {"op": "clone",  "from": "sw62", "to": "ShieldSpinner", "set": {"center": {"x": 702, "y": 1112}, "rotation": 12}},
    {"op": "set",    "name": "sw21", "set": {"enabled": false}},
    {"op": "delete", "name": "OldThing"}
  ],
  "script": [
    {"find": "exact text", "replace": "new text", "count": 1, "why": "..."},
    {"append": "Sub ShieldSpinner_Spin : ... : End Sub", "why": "..."}
  ]
}

Rules it enforces, so a recipe fails loudly instead of half-applying:
- every "find" must occur exactly "count" times (default 1) in each script it edits, or nothing is written;
- "set" keys must already exist in the part (a misspelt key would be silently ignored by VPX's loader);
  prefix a key with "+" to add a key on purpose;
- a cloned name must not exist yet; it is added to table.json "parts" right after its source.
Script edits go to the pack's embedded script.vbs AND to the sidecar copy, so both stay in step
(VPX runs the sidecar when one sits beside the table; the embedded copy is the fallback).
Files are read and written as bytes-through-latin-1, so the original encoding and line endings survive.
"""
import argparse, copy, json, os, sys


def read_text(p):
    with open(p, "rb") as f:
        return f.read().decode("latin-1")


def write_text(p, s):
    with open(p, "wb") as f:
        f.write(s.encode("latin-1"))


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("recipe"); ap.add_argument("--pack", help="omit for a script-only recipe (no parts): only the sidecar is edited")
    ap.add_argument("--vbs-in"); ap.add_argument("--vbs-out"); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    with open(a.recipe, encoding="utf-8") as f:
        r = json.load(f)

    writes = {}  # path -> json object, or None to delete
    if not a.pack:
        if r.get("parts"):
            raise SystemExit("recipe has part edits: --pack is required")
        if not a.vbs_in:
            raise SystemExit("script-only recipe needs --vbs-in")
        new_side = edit_script(read_text(a.vbs_in), r.get("script", []), os.path.basename(a.vbs_in))
        if a.dry_run:
            print("dry run: all checks passed, nothing written"); return
        out = a.vbs_out or a.vbs_in
        write_text(out, new_side); print(f"script edits: {len(r.get('script', []))} -> {out} (no pack)")
        return
    pdir = os.path.join(a.pack, "parts")
    tpath = os.path.join(a.pack, "table.json")
    with open(tpath, encoding="utf-8") as f:
        table = json.load(f)

    def part(name):
        p = os.path.join(pdir, name + ".json")
        if p in writes:
            return writes[p]
        if not os.path.exists(p):
            raise SystemExit(f"part '{name}' not found in {pdir}")
        with open(p, encoding="utf-8") as f:
            return json.load(f)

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
        elif op["op"] == "delete":
            part(op["name"]); writes[os.path.join(pdir, op["name"] + ".json")] = None
            if op["name"] in table["parts"]:
                table["parts"].remove(op["name"])
            print(f"delete {op['name']}")
        else:
            raise SystemExit(f"unknown op {op['op']}")

    steps = r.get("script", [])
    spath = os.path.join(a.pack, table.get("vbs_script") or "script.vbs")
    new_embedded = edit_script(read_text(spath), steps, "embedded script.vbs") if steps else None
    new_side = None
    if a.vbs_in:
        new_side = edit_script(read_text(a.vbs_in), steps, os.path.basename(a.vbs_in))

    if a.dry_run:
        print("dry run: all checks passed, nothing written"); return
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
