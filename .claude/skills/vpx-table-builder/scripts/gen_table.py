"""Turn a table spec (titles/<set>/spec.json) into a VPZ folder pack that VPX's -Convert packs into a .vpx.

    python -I gen_table.py <spec.json> <template pack folder> <out pack folder> <work folder> [--autotest]

Usually run through Build-Table.ps1. --autotest adds templates/autotest.vbs and its AutoTestTimer (test builds only).

The work folder (on SERVER, outside the repo) holds the title's source material: the playfield image the spec names.
Stern's manual art and photos never go into the repo.

The template pack is the repo's src/assets/exampleTable.vpz: every part we write starts as a copy of one of its
parts (so every key the part's loader expects is there), then gets the spec's name, place and settings. VPX ignores
unknown or misspelt keys without a word, so after packing, convert the .vpx back to a pack and diff it with this one
(SKILL.md, step "round trip").

The script is built from templates/spike2-native.vbs: the spec's switches, kickers and coils become the
handlers between the  '#BEGIN GENERATED'  and  '#END GENERATED'  markers.
"""
import copy, json, math, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)

# template part (in exampleTable.vpz/parts) for each spec type
TEMPLATES = {
    'flipper': 'LeftFlipper',
    'wall': 'LeftSlingShot',
    'bumper': 'Bumper1',
    'trigger': 'sw6',
    'kicker': 'Drain',
    'timer': 'RollingTimer',
    'gate': 'Gate',
}
# assets the table keeps from the template (everything else is dropped)
KEEP_IMAGES = ['ball_HDR', 'Scratches', 'environment', 'ColorGradeLUT256x16_ConSat']
GROUP = 'Layout'


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write('\n')


def signed_area(pts):
    return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) / 2


def dragpoints(template_dp, pts, sling=None):
    """Closed wall outline. VPX's own walls wind with a negative signed area (y down); a sling flag on point i makes
    the segment i -> i+1 the kicking face. `sling` is [a, b] in the spec's point order."""
    order = list(range(len(pts)))
    if signed_area(pts) > 0:
        order.reverse()
    out = []
    for k, i in enumerate(order):
        dp = copy.deepcopy(template_dp)
        dp['center'] = {'x': float(pts[i][0]), 'y': float(pts[i][1])}
        dp['smooth'] = False
        nxt = order[(k + 1) % len(order)]
        dp['slingshot'] = bool(sling) and {i, nxt} == set(sling)
        out.append(dp)
    if sling and not any(d['slingshot'] for d in out):
        raise SystemExit(f'sling segment {sling} is not an edge of the outline')
    return out


def make_part(tpl_dir, p):
    t = p['type']
    part = load(os.path.join(tpl_dir, 'parts', TEMPLATES[t] + '.json'))
    part['part_group'] = GROUP
    part['named_layer'] = GROUP
    part['ui_locked'] = False
    if 'center' in part and 'x' in p:
        part['center'] = {'x': float(p['x']), 'y': float(p['y'])}
    if t == 'flipper':
        part['start_angle'] = float(p['start'])
        part['end_angle'] = float(p['end'])
        part['flipper_radius_max'] = float(p['length'])
        part['image'] = ''
        part['material'] = 'Plastic White'
        part['rubber_material'] = 'Red Rubber'
    elif t == 'wall':
        part['dragpoints'] = dragpoints(part['dragpoints'][0], p['points'], p.get('sling'))
        h = float(p.get('height', 50))
        part['height_top'] = h
        part['height_bottom'] = 0.0
        part['visible'] = bool(p.get('visible', True))
        part['side_visible'] = part['visible']
        m = p.get('material', 'Plastic White') if part['visible'] else ''
        part['top_material'] = m
        part['side_material'] = m
        part['hitEvent'] = 'switch' in p or bool(p.get('sling'))
        part['slingshot_animation'] = False
        if not p.get('sling'):
            part['overwrite_physics'] = False
    elif t == 'bumper':
        part['radius'] = float(p.get('radius', 45))
    elif t == 'trigger':
        r = float(p.get('radius', 25))
        part['radius'] = r
        part['shape'] = 1          # a wire rollover; its hit area is the drag-point outline, NOT the radius
        # (only Star and Button shapes use the radius: src/parts/trigger.cpp). The template's outline sits elsewhere
        # on its table, so rebuild it around this trigger, or the trigger never fires (measured 2026-12-20).
        dp0 = part['dragpoints'][0]
        part['dragpoints'] = dragpoints(dp0, [[p['x'] - r, p['y'] - r], [p['x'] + r, p['y'] - r], [p['x'] + r, p['y'] + r], [p['x'] - r, p['y'] + r]])
        part['visible'] = p.get('role') != 'impulse_plunger'
        part['enabled'] = True
    elif t == 'kicker':
        part['radius'] = float(p.get('radius', 25))
        part['type'] = 0           # invisible
        part['orientation'] = float(p.get('kick_angle', 0))
    elif t == 'timer':
        part['timer_interval'] = int(p.get('interval', 10))
        part['timer_enabled'] = bool(p.get('enabled', False))
    elif t == 'gate':
        part['rotation'] = float(p.get('rotation', 0))
        part['length'] = float(p.get('length', 80))
        part['two_way'] = bool(p.get('two_way', False))
    return part


def build_script(spec, autotest=False):
    def L(m):   # a log line in test builds only
        return (' : ATLog "%s"' % m) if autotest else ''
    with open(os.path.join(SKILL, 'templates', 'spike2-native.vbs'), encoding='utf-8') as f:
        tpl = f.read()
    tb = spec['table']
    g = []
    say = g.append
    say("' Built by vpx-table-builder from titles/%s/spec.json. Edit the spec, not these lines." % tb['rom'].split('_')[0])
    tr = spec['trough']
    sws = ','.join(str(s) for s in tr['switches'])
    say('Sub BuilderInit')
    say('\tSet bsTrough = New cvpmBallStack')
    say('\tbsTrough.InitSw 0,%s,%d' % (sws, tr['jam']))
    say('\tbsTrough.Balls = %d' % tr['balls'])
    rel = next(p for p in spec['parts'] if p.get('role') == 'trough_exit')
    say('\tbsTrough.InitKick %s, %s, %s' % (rel['name'], rel.get('kick_angle', 90), rel.get('kick_force', 4)))
    imp = next(p for p in spec['parts'] if p.get('role') == 'impulse_plunger')
    say('\tSet plungerIM = New cvpmImpulseP')
    say('\tplungerIM.InitImpulseP %s, %s, %s' % (imp['name'], imp.get('power', 50), imp.get('time', 0.5)))
    say('\tplungerIM.Random 0.3')
    say('\tplungerIM.InitEntrySnd ""')
    say('\tplungerIM.InitExitSnd "", ""   \' AutoFire plays these: unset, it fails with "Wrong number of arguments"')
    say('\tplungerIM.CreateEvents "plungerIM"')
    slings = [p['name'] for p in spec['parts'] if p.get('sling')]
    pops = [p['name'] for p in spec['parts'] if p['type'] == 'bumper']
    say('\tvpmNudge.TiltObj = Array(%s)' % ', '.join(slings + pops))
    if autotest:
        say('\tAutoTestStart')
    say('End Sub')
    say('')
    say("' the balls' switches again, once the machine runs (VPMU README: set the trough's switches again)")
    say('Sub BldTroughAgain')
    say('\tDim i : For i = 1 To bsTrough.Balls : Controller.Switch(Array(%s)(i - 1)) = True : Next' % sws)
    say('End Sub')
    say('')
    for p in spec['parts']:
        n = p['name']
        if p['type'] == 'trigger' and 'switch' in p:
            say('Sub %s_Hit   : Controller.Switch(%d) = True%s : End Sub  \' %s' % (n, p['switch'], L('sw %d on (%s)' % (p['switch'], n)), p.get('label', '')))
            say('Sub %s_UnHit : Controller.Switch(%d) = False : End Sub' % (n, p['switch']))
        elif p['type'] == 'wall' and 'switch' in p:
            say('Sub %s_Slingshot : vpmTimer.PulseSw %d%s : End Sub' % (n, p['switch'], L('sw %d pulse (%s)' % (p['switch'], n))))
        elif p['type'] == 'bumper':
            say('Sub %s_Hit : vpmTimer.PulseSw %d%s : End Sub' % (n, p['switch'], L('sw %d pulse (%s)' % (p['switch'], n))))
        elif p.get('role') == 'drain':
            say('Sub %s_Hit : bsTrough.AddBall Me%s : End Sub' % (n, L('drained in ' + n)))
    say('')
    c = spec['coils']
    say('SolCallback(%d) = "BldSolTrough"' % tr['coil'])
    say('Sub BldSolTrough(e) : bsTrough.SolOut e%s : End Sub' % L('coil %d trough " & e & "' % tr['coil']))
    say('SolCallback(GameOnSolenoid) = "BldSolGameOn"')
    say('Sub BldSolGameOn(e) : vpmNudge.SolGameOn e%s : End Sub' % L('GAME ON " & e & "'))
    say('SolCallback(%d) = "BldSolAutoPlunger"' % c['auto_plunger'])
    say('Sub BldSolAutoPlunger(e)')
    say('\tIf e Then plungerIM.AutoFire%s' % L('coil %d auto plunger' % c['auto_plunger']))
    say('End Sub')
    eos = spec['flipper_eos']
    for side, flip in (('L', 'LeftFlipper'), ('R', 'RightFlipper')):
        say('Sub BldSol%sFlipper(e)' % side)
        say('\tIf e Then')
        say('\t\t%s.RotateToEnd%s' % (flip, L(flip + ' up')))
        say('\tElse')
        say('\t\t%s.RotateToStart' % flip)
        say('\tEnd If')
        say('\tController.Switch(%d) = CBool(e)   \' EOS follows the coil (the machine\'s follows the bat)' % eos['left' if side == 'L' else 'right'])
        say('End Sub')
    if autotest:
        with open(os.path.join(SKILL, 'templates', 'autotest.vbs'), encoding='utf-8') as f:
            g.append(f.read())
    gen = '\n'.join(g)
    out = tpl.replace("'#GENERATED", gen)
    out = out.replace('%ROM%', tb['rom']).replace('%B2S%', tb.get('b2s_name', tb['rom']))
    return out


def main(spec_path, tpl_dir, out_dir, work_dir, *flags):
    spec = load(spec_path)
    autotest = '--autotest' in flags
    if autotest:   # test builds only: a timer that drives a game, see templates/autotest.vbs
        spec['parts'].append({'type': 'timer', 'name': 'AutoTestTimer', 'interval': 100, 'enabled': False})
    tb = spec['table']
    if os.path.exists(out_dir) and os.listdir(out_dir):
        raise SystemExit(f'{out_dir} is not empty: use a new folder')
    os.makedirs(out_dir, exist_ok=True)

    names = [p['name'] for p in spec['parts']]
    dup = {n for n in names if names.count(n) > 1}
    if dup:
        raise SystemExit(f'duplicate part names: {dup}')

    # parts
    group = load(os.path.join(tpl_dir, 'parts', 'Main_Layout.json'))
    save(os.path.join(out_dir, 'parts', GROUP + '.json'), group)
    for p in spec['parts']:
        save(os.path.join(out_dir, 'parts', p['name'] + '.json'), make_part(tpl_dir, p))

    # materials (all, they are small), render probe
    for d in ('materials', 'renderprobes'):
        shutil.copytree(os.path.join(tpl_dir, d), os.path.join(out_dir, d))

    # images: keep the few the table uses, add the playfield
    os.makedirs(os.path.join(out_dir, 'images'))
    for f in os.listdir(os.path.join(tpl_dir, 'images')):
        if os.path.splitext(f)[0] in KEEP_IMAGES:
            shutil.copy2(os.path.join(tpl_dir, 'images', f), os.path.join(out_dir, 'images', f))
    pf_src = os.path.join(work_dir, tb['playfield_image'])
    from PIL import Image
    img = Image.open(pf_src)
    w, h = img.size[0] // 4 * 4, img.size[1] // 4 * 4   # GPU texture compression wants multiples of 4 (audit warning)
    img.crop((0, 0, w, h)).save(os.path.join(out_dir, 'images', 'Playfield.png'))
    save(os.path.join(out_dir, 'images', 'Playfield.json'),
         {'$type': 'image', 'import_path': os.path.basename(pf_src), 'width': w, 'height': h, 'alpha_test': -1.0, 'opaque': True})

    # table.json
    t = load(os.path.join(tpl_dir, 'table.json'))
    t['right'] = float(tb['width'])
    t['bottom'] = float(tb['height'])
    t['image'] = 'Playfield'
    t['parts'] = [GROUP] + names
    t['materials'] = sorted(os.path.splitext(f)[0] for f in os.listdir(os.path.join(out_dir, 'materials')))
    t['table_name'] = tb['table_name']
    t['author'] = tb['author']
    t['table_version'] = tb['version']
    t['description'] = 'Built from a spec by the vpx-table-builder skill. Personal use only: Stern artwork and code.'
    t['web_site'] = ''
    t['blurb'] = ''
    t['notes_text'] = ''
    t['collections'] = []
    t['ball_spherical_mapping'] = False   # audit: spherical mapping draws the ball as a 2D object
    save(os.path.join(out_dir, 'table.json'), t)

    m = load(os.path.join(tpl_dir, 'manifest.json'))
    m['name'] = tb['table_name']
    m['author'] = tb['author']
    m['version'] = tb['version']
    m['description'] = ''
    save(os.path.join(out_dir, 'manifest.json'), m)

    with open(os.path.join(out_dir, 'script.vbs'), 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(build_script(spec, autotest))
    print('pack written:', out_dir, '-', len(names), 'parts')


if __name__ == '__main__':
    main(*sys.argv[1:])
