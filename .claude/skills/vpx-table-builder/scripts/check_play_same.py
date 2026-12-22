"""Do the looks leave play alone? Offline, no VPX: a build with looks against the same table generated without them.

    python -X utf8 check_play_same.py <spec.json> <work folder> <build folder> [--px 5] [--against <tested build folder>]

1. The table is generated once more from the build's own spec without "looks_file" (into a temporary folder), then compared part by part:
   - a part both have may differ only in how it looks (visible, materials, image; a light also in place, size and colour: lights have no
     collider in play, light.cpp PhysicSetup. An insert light may stand on another wall if it leaves a stand-in with its outline on the
     playfield, because VPX's Cupped Inserts look for lights there: insert_print.py);
   - a part only the looks build has must be a wall or mesh without collision and hit event, a light, or the looks timer;
   - the scripts must be the same but for the looks block at the end, and that block may only move or light looks parts. Set aside: the lines
     that play the sound of a moving looks part (MOVE_SOUNDS), and the backbox speaker lights: BuilderInit's last line BldBglInit and the block
     behind it, when both are word for word what backglass.py writes for this title now (without_lights). One call more
     is allowed: "Sub X_Slingshot : HwSling_X :", which shows sling X's own rubber kicked (hardware_look.py script()). New lights may
     stand in the Lights(n) lists (the light plan's fills);
   So VPX gets the same colliders. Collider-Picture.ps1 shows it, this proves it.
2. The player's view: the Legacy camera fits the tallest wall (legacy_view.py). The table's corners may move --px pixels at 4K.
3. Plates in a ball's way: a plate whose underside is lower than a ball's top (50), over a spot a ball can roll to.
4. --against: the same part by part comparison with the build that passed the full suite, so that nothing else changed since then either
   (1 compares with the spec of today). Looks parts without collision may come and go. A test build with fixed randomness differs from a -RealRandom one in the parts' scatter, the table's difficulty
   and the lines about chance; those are listed, not failed. The test script itself (AUTOTEST ... REPEATABILITY) is left out: it isn't in the real table.
Exit 1 when one of them fails.
"""
import contextlib
import difflib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import backglass   # noqa: E402
import gen_table as gt   # noqa: E402
import insert_print   # noqa: E402
import looks_build   # noqa: E402

LOOK = {'visible', 'side_visible', 'top_material', 'side_material', 'material', 'image', 'show_bracket'}
# looks of single part types, read in the source: a flipper's collider takes its radii, length and height only (flipper.cpp, HitFlipper), the rubber's
# height and width place the drawn mesh (flipper.cpp:554); a bumper's visible switches are used by its drawing code only (bumper.cpp)
OF_TYPE = {'flipper': {'rubber_material', 'rubber_height', 'rubber_height_legacy', 'rubber_width', 'rubber_width_legacy'},
           'bumper': {'cap_visible', 'base_visible', 'ring_visible', 'skirt_visible', 'cap_material', 'base_material', 'ring_material', 'skirt_material'}}
LIGHT = LOOK | {'center', 'dragpoints', 'radius', 'color', 'color2', 'height', 'bulb_halo_height', 'intensity', 'falloff_power', 'modulate_vs_add', 'transmission_scale', 'shadows',
                'show_reflection_on_ball', 'bulb_light', 'fader', 'light_radius', 'surface', 'depth_bias'}
TABLE = {'parts', 'materials', 'global_emission_scale', 'env_emission_scale', 'tonemapper', 'image_color_grade', 'exposure', 'bloom_strength', 'enable_SSR', 'enable_AO', 'AO_scale',
         'SSR_scale', 'playfield_reflection_strength', 'ball_playfield_reflection_strength', 'env_image'}


CHANCE = {'scatter', 'elasticity_scatter', 'overwrite_global_difficulty', 'global_difficulty', 'default_scatter', 'difficulty'}
TEST_LINE = re.compile(r'^\s*If n = "(?:aim|plunge|drop|flip|shot|phys):')   # the suite's aims and items: test data that sits outside the harness block
CHANCE_LINE = re.compile(r'Randomize|\bRnd\b|\.Random\b|BldRealRandom|[Ss]catter')


def left_playfield(f, was, now, parts):
    """a light that stands on another wall than before, without a stand-in where it was: Cupped Inserts would lose that insert"""
    if was['$type'] != 'light' or was.get('surface') or not now.get('surface'):
        return False
    s = os.path.join(parts, insert_print.STAND_IN + f)
    s = gt.load(s) if os.path.exists(s) else {}
    return any(s.get(k) != v for k, v in (('surface', was.get('surface')), ('dragpoints', now['dragpoints']), ('center', now['center']), ('visible', False)))


# gen_table.py for the table without looks. Motors and lids that a looks part shows have sounds too (sounds.json, "moves"): the same ones here, so that
# the scripts can be compared. Where they are and what moves them comes from the looks file and the looks build's pack
PLAIN = '''import runpy, sys
here, looks, pack = sys.argv[1:4]
sys.path.insert(0, here)
import gen_sounds as g
follows, place = g.follows, g.place
g.follows = lambda spec, snd: follows(dict(spec, table=dict(spec['table'], looks_file=looks)), snd)
g.place = lambda spec, n, p=None: place(spec, n, pack)
sys.argv = [here + '/gen_table.py'] + sys.argv[4:]
runpy.run_path(sys.argv[0], run_name='__main__')
'''


def without_lights(text, conf):
    """The script without the backbox speaker lights, if backglass.py would put exactly these lines back in exactly this place; else unchanged"""
    if not os.path.exists(conf):
        return text
    plain = text.replace('\tBldBglInit\nEnd Sub\n' + backglass.script(backglass.Glass(conf)).rstrip('\n') + '\n', 'End Sub\n', 1)
    if plain == text:
        return text
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            return plain if backglass.wire(conf, plain) == text else text
    except SystemExit as e:                                       # it would not write them: no .directb2s, or another LampCallback
        print(e)
        return text


def changed_light(text, conf):
    """the first line of the speaker lights' block that is not as backglass.py writes it, for the message"""
    want, l = backglass.script(backglass.Glass(conf)).strip('\n').splitlines(), text.splitlines()
    if want[0] not in l:
        return 'their block is not there'
    l = l[l.index(want[0]):] + [''] * len(want)
    return next(('%r instead of %r' % (q[:150], p[:150]) for p, q in zip(want, l) if p != q), 'the block is right, but not its place or the lines around it (BldBglInit has to be the last line of BuilderInit)')


def play_script(path, conf):
    """The table's own script lines: without the test harness, the looks block, the speaker lights, comments and blank lines."""
    keep, off = [], None
    for l in without_lights(open(path, encoding='utf-8').read(), conf).splitlines():
        m = re.match(r"' ---- (end )?(AUTOTEST|PHYSICS TESTS|REPEATABILITY|LOOKS)\b", l)
        if m:
            off = None if m.group(1) else m.group(2)
            continue
        l = re.sub(r"(^|\s)'.*$", '', l).rstrip()
        if off is None and l.strip() and not TEST_LINE.match(l):
            keep.append(l)
    return keep


def against(build, tested, conf, bad, say):
    A, B = os.path.join(tested, 'pack'), os.path.join(build, 'pack')
    old, new = (set(os.listdir(os.path.join(p, 'parts'))) for p in (A, B))
    name = os.path.basename(tested.rstrip('\\/'))
    gone = []
    for f in sorted(old - new):
        p = gt.load(os.path.join(A, 'parts', f))
        if p['$type'] in ('surface', 'primitive') and not p.get('collidable') and not p.get('hitEvent'):    # a looks part of then: no ball could touch it
            gone.append(f[:-5])
        else:
            bad.append('%s is in %s and missing here' % (f[:-5], name))
    if gone:
        say.append('looks parts of %s that are gone, none could touch a ball: %s' % (name, ', '.join(gone)))
    for f in sorted(new - old):
        p = gt.load(os.path.join(B, 'parts', f))
        if not (f[:-5] == looks_build.TIMER or p['$type'] == 'light' or (p['$type'] in ('surface', 'primitive') and not p.get('collidable') and not p.get('hitEvent'))):
            bad.append('%s (%s) is not in %s and can touch a ball' % (f[:-5], p['$type'], name))
    chance = set()
    for f in sorted(old & new):
        x, y = gt.load(os.path.join(A, 'parts', f)), gt.load(os.path.join(B, 'parts', f))
        d = {k for k in set(x) | set(y) if x.get(k) != y.get(k)} - (LIGHT if x['$type'] == 'light' else LOOK | OF_TYPE.get(x['$type'], set()))
        chance |= {f[:-5] for k in d & CHANCE}
        if left_playfield(f, x, y, os.path.join(B, 'parts')):
            bad.append('%s stands on "%s" and left no stand-in on the playfield' % (f[:-5], y.get('surface')))
        if d - CHANCE:
            bad.append('%s (%s) differs from %s in %s' % (f[:-5], x['$type'], name, ', '.join('%s (%s, now %s)' % (k, str(x.get(k))[:60], str(y.get(k))[:60]) for k in sorted(d - CHANCE))))
    x, y = (gt.load(os.path.join(p, 'table.json')) for p in (A, B))
    d = {k for k in set(x) | set(y) if x.get(k) != y.get(k)} - TABLE - {'name', 'table_name', 'version', 'table_version', 'release_date', 'description', 'info', 'custom_info'}
    if d - CHANCE:
        bad.append('table.json differs from %s in %s' % (name, ', '.join('%s (%s, now %s)' % (k, str(x.get(k))[:60], str(y.get(k))[:60]) for k in sorted(d - CHANCE))))
    s1, s2 = (play_script(os.path.join(p, 'script.vbs'), conf) for p in (A, B))
    diff = [l for l in difflib.unified_diff(s1, s2, lineterm='', n=0) if l[:1] in '+-' and l[:3] not in ('+++', '---')]
    luck = [l for l in diff if CHANCE_LINE.search(l)]
    rest = [l for l in diff if not CHANCE_LINE.search(l)]
    for l in rest[:12]:
        bad.append('the script differs from %s: %s' % (name, l[:170]))
    if len(rest) > 12:
        bad.append('... and %d more script lines' % (len(rest) - 12))
    say.append('against %s: %d parts, %d script lines compared; %s' % (name, len(old & new), len(s2), 'only the build\'s randomness differs (%d parts, %d script lines)' % (len(chance), len(luck)) if chance or luck else 'no difference in randomness'))


# what a sound of a moving part adds to the script (gen_sounds.py, sounds.json "moves"): its row, the size of the lists, where the part is now
MOVE_SOUNDS = [re.compile(p) for p in (r'(?m)^\tBldSnd(?:Motor|Lid)At .*\n', r'(?m)^Dim BldSndMv.*\n', r'(?m)^Function BldSndMoveAt\(i\) : End Function.*\n',
                                       r'(?ms)^Function BldSndMoveAt\(i\) .*?^End Function\n')]


def main():
    a = [v for v in sys.argv[1:] if not v.startswith('--')]
    spec_path, work, build = a[:3]
    limit = float(sys.argv[sys.argv.index('--px') + 1]) if '--px' in sys.argv else 5.
    info = gt.load(os.path.join(build, 'build-info.json'))
    here = os.path.dirname(os.path.abspath(spec_path))
    conf = os.path.join(here, 'backglass.json')
    bad, say = [], []
    tmp = tempfile.mkdtemp(prefix='play-same-')
    try:
        title = os.path.join(tmp, os.path.basename(here))
        shutil.copytree(here, title)
        s = gt.load(os.path.join(build, 'spec.json'))             # the spec this build was made from
        if s != gt.load(spec_path):
            bad.append('the spec changed since this build: build again')
        looks = s['table'].pop('looks_file', '')
        snd = os.path.join(title, 'sounds.json')                  # a sound of a looks part that moves needs that part: not in this table
        if os.path.exists(snd):
            d = gt.load(snd)
            d.pop('moves', None)
            gt.save(snd, d)
        gt.save(os.path.join(title, 'spec.json'), s)
        flags = (['--autotest'] if info['autotest'] else []) + (['--real-random'] if info.get('real_random') else [])
        tpl = os.path.join(HERE, *['..'] * 4, 'src', 'assets', 'exampleTable.vpz')
        r = subprocess.run([sys.executable, '-I', '-X', 'utf8', '-c', PLAIN, HERE, looks, os.path.join(build, 'pack'), os.path.join(title, 'spec.json'), tpl, os.path.join(tmp, 'pack'), work] + flags,
                           capture_output=True, text=True, encoding='utf-8')
        if r.returncode:
            raise SystemExit('the table without looks could not be generated:\n' + (r.stdout + r.stderr)[-1500:])
        A, B = (os.path.join(p, 'parts') for p in (os.path.join(tmp, 'pack'), os.path.join(build, 'pack')))
        old, new = set(os.listdir(A)), set(os.listdir(B))
        for f in sorted(old - new):
            bad.append('%s is missing in the looks build' % f[:-5])
        kinds, dressed = {}, []
        for f in sorted(new - old):
            p = gt.load(os.path.join(B, f))
            kinds[p['$type']] = kinds.get(p['$type'], 0) + 1
            if f[:-5] == looks_build.TIMER or p['$type'] == 'light' or (p['$type'] in ('surface', 'primitive') and not p.get('collidable') and not p.get('hitEvent')):
                continue
            bad.append('%s (%s) is new and can touch a ball' % (f[:-5], p['$type']))
        for f in sorted(old & new):
            x, y = gt.load(os.path.join(A, f)), gt.load(os.path.join(B, f))
            d = {k for k in set(x) | set(y) if x.get(k) != y.get(k)}
            if d - (LIGHT if x['$type'] == 'light' else LOOK | OF_TYPE.get(x['$type'], set())):
                bad.append('%s (%s) differs in %s' % (f[:-5], x['$type'], ', '.join(sorted(d - (LIGHT if x['$type'] == 'light' else LOOK | OF_TYPE.get(x['$type'], set()))))))
            elif left_playfield(f, x, y, B):
                bad.append('%s stands on "%s" and left no stand-in on the playfield' % (f[:-5], y.get('surface')))
            elif d and x['$type'] != 'light':
                dressed.append(f[:-5])
        x, y = gt.load(os.path.join(tmp, 'pack', 'table.json')), gt.load(os.path.join(build, 'pack', 'table.json'))
        d = {k for k in set(x) | set(y) if x.get(k) != y.get(k)} - TABLE
        if d:
            bad.append('table.json differs in %s' % ', '.join(sorted(d)))
        s1, s2 = (open(p, encoding='utf-8').read().rstrip() for p in (os.path.join(tmp, 'pack', 'script.vbs'), os.path.join(build, 'pack', 'script.vbs')))
        plain = without_lights(s2, conf)
        lit, s2 = plain != s2, plain
        lamps = {f[:-5] for f in new - old if gt.load(os.path.join(B, f))['$type'] == 'light'}
        s2 = re.sub(r'(?m)^(\s*Set |\s*)?(Lights\(\d+\) = Array\()([^)]*)\)', lambda m: '%s%s%s)' % (m[1] or '', m[2], ', '.join(n for n in re.split(r',\s*', m[3]) if n not in lamps)), s2)
        s2 = re.sub(r'(?m)^(Sub (\w+)_Slingshot : )HwSling_\2 : ', r'\1', s2)      # hardware_look.py script(): a sling's own rubber shows the kick
        for q in MOVE_SOUNDS:                                     # gen_sounds.py: sounds of moving looks parts
            s1, s2 = q.sub('', s1), q.sub('', s2)
        shown = re.compile(r' : (\w+)\.Visible = [^:\n]*?(?= :|\n)')     # hidden parts: looks_build.py takes their Visible lines out
        gone = {m[1] for m in shown.finditer(s1)} - {m[1] for m in shown.finditer(s2)}
        s1 = shown.sub(lambda m: '' if m[1] in gone else m[0], s1)
        extra = s2[len(s1):].strip() if s2.startswith(s1) else None
        if extra is None:
            n = next((i for i, (p, q) in enumerate(zip(s1.splitlines(), s2.splitlines())) if p != q), min(s1.count('\n'), s2.count('\n')))
            bad.append('the script differs before the looks block; first: %r, without looks: %r' % tuple((t.splitlines() + [''])[n][:150] for t in (s2, s1)))
            if 'BldBglInit' in s2:
                bad.append('the speaker lights are not as backglass.py writes them: ' + changed_light(s2, conf))
        elif extra:
            mine = {f[:-5] for f in new - old}
            for n in re.findall(r'(?m)(?:^\s*|: |\bThen |\bElse )(\w+)\.\w+ = ', extra):
                if n not in mine:
                    bad.append('the looks block sets a property of %s' % n)
        if gone:
            say.append('no longer drawn, solid as before: %s' % ', '.join(sorted(gone)))
        say.append('against the table without looks: %d parts the same but for their looks (%d hidden or repainted: %s); %s more, none can touch a ball; script %s' % (
            len(old & new), len(dressed), ', '.join(dressed) or '-', ', '.join('%d %s' % (n, k) for k, n in sorted(kinds.items())) or 'no part', 'differs' if extra is None else 'the same' + (' + the speaker lights as backglass.py writes them' if lit else '') + (' + %d lines that move looks parts' % len(extra.splitlines()) if extra else '')))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if '--against' in sys.argv:
        against(build, sys.argv[sys.argv.index('--against') + 1], conf, bad, say)

    import legacy_view as lv
    import numpy as np
    walls = []
    for f in sorted(new - old):
        p = gt.load(os.path.join(B, f))
        if p['$type'] == 'surface':
            walls.append({'type': 'wall', 'name': f[:-5], 'points': [[q['center']['x'], q['center']['y']] for q in p['dragpoints']], 'height': p['height_top'], 'height_bottom': p['height_bottom']})
    W, H = float(s['table']['width']), float(s['table']['height'])
    pts = [(0, 0, 0), (W, 0, 0), (0, H, 0), (W, H, 0)]
    v1, v2 = lv.View(s), lv.View(dict(s, parts=s['parts'] + walls))
    off = float(np.hypot(*(v1.project(pts) - v2.project(pts))[:, :2].T).max())
    say.append('player\'s view at %dx%d: the table\'s corners move %.1f px (limit %g)' % (*v1.upright_size, off, limit))
    if off > limit:
        bad.append('the view changes by %.1f px: a wall is taller than the table\'s own (%s)' % (off, max(walls, key=lambda p: p['height'])['name']))

    seed = s.get('suite', {}).get('drop', {}).get('seed')
    if seed:
        for l in ([dict(s, parts=[p for p in s['parts']])]):
            ok = gt.reachable(l, seed)
        low = {}
        for w in walls:
            if w['height_bottom'] >= 50 or w['height'] <= 0:       # over the ball, or never above the playfield
                continue
            q = np.array(w['points'])
            for x in range(int(q[:, 0].min()) // 12 * 12, int(q[:, 0].max()) + 12, 12):
                for y in range(int(q[:, 1].min()) // 12 * 12, int(q[:, 1].max()) + 12, 12):
                    c = False
                    for i in range(len(q)):
                        (ax, ay), (bx, by) = q[i - 1], q[i]
                        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
                            c = not c
                    if c and ok(x, y):
                        low.setdefault(w['name'], []).append((x, y))
        say.append('plates lower than a ball\'s top (50) over a spot a ball can reach: %s' % ('none' if not low else ''))
        for n, p in low.items():
            w = next(v for v in walls if v['name'] == n)
            say.append('  %s: underside %g, %d spots of 12x12, e.g. %d,%d' % (n, w['height_bottom'], len(p), *p[len(p) // 2]))
    for b in bad:
        say.append('FAIL ' + b)
    say.append('play: ' + ('FAIL' if bad else 'SAME'))
    print('\n'.join(say))
    with open(os.path.join(build, 'play-same.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(say) + '\n')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
