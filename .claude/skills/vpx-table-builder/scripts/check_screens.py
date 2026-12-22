"""Pictures of Check-Screens.ps1: one sheet per moment, and how much of the playfield changed between them (not run on its own).

    python -X utf8 check_screens.py <result folder>

Prints one line of json: the share of the playfield screen's pixels (in %) that differ between two moments by more than 24 of 255."""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

d = sys.argv[1]
boot = os.path.join(d, 'boot-playfield.png')              # what the table shows before its ROM moves anything: only to look at
if os.path.exists(boot):
    with Image.open(boot) as b:
        b = b.convert('RGB')
        (b.rotate(-90, expand=True) if b.width > b.height else b).save(os.path.join(d, 'boot-upright.png'))
moments = [m for m in ('attract', 'start', 'play', 'play2') if os.path.exists(os.path.join(d, m + '-playfield.png'))]
small = {}
for m in moments:
    im = {s: Image.open(os.path.join(d, '%s-%s.png' % (m, s))).convert('RGB') for s in ('playfield', 'backglass', 'lcd') if os.path.exists(os.path.join(d, '%s-%s.png' % (m, s)))}
    p = im['playfield']
    small[m] = np.asarray(p.resize((p.width // 4, p.height // 4), Image.BOX), int)
    if p.width > p.height:                                    # his playfield screen lies on its side: turned upright
        p = p.rotate(-90, expand=True)
    o = Image.new('RGB', (1720, 1100), (50, 50, 50))
    t = ImageDraw.Draw(o)
    p.thumbnail((620, 1070))
    o.paste(p, (0, 24)), t.text((4, 6), m + ': playfield, turned upright', fill=(255, 255, 0))
    for i, s in enumerate(k for k in ('backglass', 'lcd') if k in im):
        q = im[s]
        q.thumbnail((940, 520))
        o.paste(q, (640, 24 + i * 545)), t.text((644, 6 + i * 545), s, fill=(255, 255, 0))
    o.save(os.path.join(d, 'all-%s.png' % m))
print(json.dumps({'%s to %s' % (a, b): round(float((np.abs(small[a] - small[b]).max(2) > 24).mean() * 100), 2) for a, b in zip(moments, moments[1:])}))
