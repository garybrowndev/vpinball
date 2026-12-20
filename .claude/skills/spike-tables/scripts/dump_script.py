"""Dump a .vpx table's embedded script to a file (cp1252, newlines kept).

Usage: <venv python> -I dump_script.py <vpmu-patcher source dir> <table.vpx> <out.vbs>

Uses vpmu-patcher's own table reader, so it needs a checkout of github.com/stenou/vpmu-patcher (same version as the
patcher .exe in use) and a Python venv that can import it. Run with -I (downloaded code is untrusted data).
"""
import sys

if len(sys.argv) != 4:
    sys.exit(__doc__)
src, vpx, out = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, src)
sys.path.insert(0, src + r"\vpmu_patcher\upstream")
from vpmu_patcher import table  # noqa: E402

t = table.Table(vpx)
s = t.script if isinstance(getattr(t, "script", None), str) else None
if s is None:
    for name in ("script_text", "text"):
        if isinstance(getattr(t, name, None), str):
            s = getattr(t, name)
            break
if s is None:
    print("attrs:", [a for a in vars(t)])
    sys.exit(1)
with open(out, "w", encoding="cp1252", newline="") as f:
    f.write(s)
print("wrote", len(s), "chars")
