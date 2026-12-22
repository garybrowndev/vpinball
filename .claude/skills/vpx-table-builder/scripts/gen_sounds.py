"""The mechanical sounds of a table: files, collections, script. gen_table.py calls it when the spec has table.sounds.

    snd = gen_sounds.load(<titles/<set> folder>, 'sounds.json')   which part makes which sound + the sound set it names
    spec['parts'] += gen_sounds.parts(snd)                        BldSndTimer
    names = gen_sounds.write(spec, snd, out_dir)                  sounds/, collections/ ; names go into table.json "collections"
    script = gen_sounds.script(spec, snd, script, out_dir)        templates/spike2-sounds.vbs with this table's data, and one call
                                                                  in each coil, flipper and collide sub that is already there

On its own (no gen_table change needed), to look at or try the result:
    python -I gen_sounds.py --coverage <titles/<set> folder>              every part, its sound, and what has none
    python -I gen_sounds.py --patch <titles/<set> folder> <pack> <new pack>   a copy of a built pack with the sounds in it

The template's header says how it works and why walls have no hit event.

Moving parts: name them in sounds.json, nothing else.
    "moves": {"motor": ["CryptScoop"], "motor_small": ["HouseTurret"], "clunk": ["TrunkLid"]}
What moves each one, and where it stands, is looked up: a part of the looks files by its "follow", a part of the spec by "motors" (its actions) or
"mechs" (its coil). A motor hums as long as its part moves; a clunk comes when the part gets to its end. The files are our own, made by
make_motor_sounds.py; sound-sets/made.json adds them to every set that has none.
"""
import json, math, os, re, shutil, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(SKILL, '..', '..', '..'))
CELL = 20      # map cell, VPX units
REACH = 25     # a cell belongs to the nearest wall edge within this distance of its centre
SPLIT = 50     # below: what a ball on the playfield touches (its centre is at 25); above: what a ball on a ramp touches
LETTER = {'metal': 'M', 'plastic': 'P', 'wood': 'W', 'apron': 'A'}
ROLL = {'plastic': 'P', 'metal': 'M'}
# every kind the template names; a set may leave any of them out (silent)
KINDS = ['flipper_up', 'flipper_down', 'flipper_hit', 'bumper', 'slingshot_left', 'slingshot_right', 'trough', 'autoplunger', 'plunger_pull',
         'plunger_release', 'kick', 'hole', 'drain', 'coil_on', 'coil_off', 'target', 'drop_target_down', 'drop_target_up', 'spinner', 'gate',
         'rollover', 'metal', 'plastic', 'wood', 'apron', 'rubber', 'ball_ball', 'ball_drop', 'roll_playfield', 'roll_ramp_plastic', 'roll_ramp_metal',
         'motor_run', 'motor_start', 'motor_stop', 'motor_small_run', 'motor_small_start', 'motor_small_stop', 'clunk_on', 'clunk_off']
MOVES = {'motor': ('motor_run', 'motor_start', 'motor_stop'), 'motor_small': ('motor_small_run', 'motor_small_start', 'motor_small_stop'),
         'clunk': ('clunk_on', 'clunk_off')}      # what "moves" in sounds.json may say, and the kinds it plays
MADE = 'made'  # the set with our own calculated sounds: it fills in the kinds a set leaves out


def _load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write('\n')


def sample_rate(path):
    """Hz, from the file's own header (Ogg Vorbis or WAV): VPX adds PlaySound's pitch to it."""
    with open(path, 'rb') as f:
        b = f.read(4096)
    i = b.find(b'\x01vorbis')
    if b[:4] == b'OggS' and i > 0:
        return struct.unpack('<I', b[i + 12:i + 16])[0]
    i = b.find(b'fmt ')
    if b[:4] == b'RIFF' and i > 0:
        return struct.unpack('<I', b[i + 12:i + 16])[0]
    raise SystemExit(f'{path}: not an Ogg Vorbis or WAV file')


def load(title_dir, name='sounds.json'):
    snd = _load(os.path.join(title_dir, name))
    path = os.path.join(SKILL, 'sound-sets', snd['set'] + '.json')
    snd['_set'] = st = _load(path)
    folder = lambda root: os.path.join(REPO, *root[5:].split('/')) if root.startswith('repo:') else root
    st['_dir'] = {k: folder(st['root']) for k in st['sounds']}
    more = _load(os.path.join(SKILL, 'sound-sets', MADE + '.json'))
    for k, s in more['sounds'].items():
        if k not in st['sounds']:
            st['sounds'][k], st['_dir'][k] = s, folder(more['root'])
    snd['_title'] = title_dir
    unknown = [k for k in list(st['sounds']) + list(snd.get('hits', {})) + [c.get(s) for c in snd.get('coils', {}).values() for s in ('on', 'off')]
               if k and k not in KINDS]
    if unknown:
        raise SystemExit(f'sounds: unknown kind(s) {sorted(set(unknown))}: one of {KINDS}')
    if set(snd.get('moves', {})) - set(MOVES):
        raise SystemExit(f'sounds: "moves" knows {sorted(MOVES)}, not {sorted(set(snd["moves"]) - set(MOVES))}')
    snd['_hz'] = {}
    for k, s in st['sounds'].items():
        for f in s['files']:
            p = os.path.join(st['_dir'][k], f)
            if not os.path.isfile(p):
                raise SystemExit(f'sound set {snd["set"]}: {k}: {p} is missing')
            snd['_hz'][f] = sample_rate(p)
    return snd


def parts(snd):
    return [{'type': 'timer', 'name': 'BldSndTimer', 'interval': 10, 'enabled': False}]   # BldSndInit starts it


def _tag(f):
    return 'Bld_' + re.sub(r'\W', '_', os.path.splitext(f)[0])


def balls(spec):
    return int(spec['trough']['balls'])


# ---- which parts ----
def _by_name(spec):
    return {p['name']: p for p in spec['parts']}


def follows(spec, snd):
    """{part: how it moves} from the title's looks files ("follow") and the spec's motors and mechs."""
    out = {}
    for m in spec.get('mechs', []):
        if m.get('part') and 'coil' in m:
            out[m['part']] = {'coil': m['coil']}
    for m in spec.get('motors', []):
        for act in m.get('actions', []):
            out[act.split(':')[1]] = {'mech': m['mech']}
    lf = spec['table'].get('looks_file')
    for a in _load(os.path.join(snd['_title'], lf)).get('add', []) if lf else []:
        for n, f in a.get('follow', {}).items():
            for w in f if isinstance(f, list) else [f]:
                if 'mech' in w or 'coil' in w:
                    out[n] = w
    return out


def movers(spec, snd):
    """[(kind of "moves", part, how it moves)], in the order of sounds.json."""
    how, out = follows(spec, snd), []
    for kind, names in snd.get('moves', {}).items():
        for n in names:
            if n not in how:
                raise SystemExit(f'sounds: {n} ("moves", {kind}): nothing moves it (no "follow" in the looks files, not in the spec\'s motors or mechs)')
            if ('coil' in how[n]) != (kind == 'clunk'):
                raise SystemExit(f'sounds: {n} is moved by a {"coil: clunk" if "coil" in how[n] else "motor: motor or motor_small"}, not {kind}')
            if 'coil' in how[n] and str(how[n]['coil']) in snd.get('coils', {}):
                raise SystemExit(f'sounds: coil {how[n]["coil"]} has a sound in "coils" and moves {n} ("moves"): one of them')
            out.append((kind, n, how[n]))
    return out


def place(spec, n, pack=None):
    """x, y of a part: from the spec, or, for a part the looks add, from the pack."""
    p = _by_name(spec).get(n)
    if p is None:
        p = _load(os.path.join(pack, 'parts', n + '.json')).get('position')
    return (p['x'], p['y']) if 'x' in p else tuple(sum(a[i] for a in p['points']) / len(p['points']) for i in (0, 1))


def _check_names(spec, snd):
    have = _by_name(spec)
    want = [(k, n) for k, v in snd.get('hits', {}).items() for n in v]
    want += [(k, n) for g in ('walls', 'roll') for k, v in snd.get(g, {}).items() for n in v]
    want += [('coil ' + c, v['at']) for c, v in snd.get('coils', {}).items()]
    bad = [f'{n} ({k})' for k, n in want if n not in have]
    if bad:
        raise SystemExit('sounds.json names parts the spec does not have: ' + ', '.join(bad))


def event_of(p, kind):
    """The event that makes this kind of sound at this part (VPX fires it for the part's collections too)."""
    t = p['type']
    if t == 'wall':
        if not p.get('sling'):
            raise SystemExit(f'{p["name"]}: a wall has no hit event here (see templates/spike2-sounds.vbs): put it under "walls"')
        return 'Slingshot'
    if t == 'droptarget':
        return 'Dropped' if kind == 'drop_target_down' else 'Hit'
    if t == 'spinner':
        return 'Spin'
    if t in ('bumper', 'target', 'gate', 'rubber', 'post', 'trigger', 'kicker'):
        return 'Hit'
    raise SystemExit(f'{p["name"]}: a {t} has no event for a sound')


# ---- the maps ----
def _outline(p):
    if p['type'] == 'post':
        r = float(p['radius'])
        return [(p['x'] + r * math.cos(a * math.pi / 8), p['y'] + r * math.sin(a * math.pi / 8)) for a in range(16)]
    if 'guide' in p:
        import gen_table
        return gen_table.guide_outline(p['guide'], float(p.get('thick', 8)))
    return p['points']


def _ramp_quads(p):
    """The ramp's footprint, one quad per stretch of its centre line: (left0, right0, right1, left1)."""
    q = [(float(a[0]), float(a[1])) for a in p['points']]
    wb = float(p.get('width_bottom', 80)); wt = float(p.get('width_top', wb))
    run = [0.0]
    for a, b in zip(q, q[1:]):
        run.append(run[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    side = []
    for i, (x, y) in enumerate(q):
        a, b = q[max(i - 1, 0)], q[min(i + 1, len(q) - 1)]
        L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
        w = (wb + (wt - wb) * run[i] / (run[-1] or 1)) / 2
        nx, ny = -(b[1] - a[1]) / L * w, (b[0] - a[0]) / L * w
        side.append(((x + nx, y + ny), (x - nx, y - ny)))
    return [(a[0], a[1], b[1], b[0]) for a, b in zip(side, side[1:])]


def _inside(poly, x, y):
    c = False
    for (x1, y1), (x2, y2) in zip(poly, list(poly[1:]) + [poly[0]]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def _dist(a, b, x, y):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / ((dx * dx + dy * dy) or 1)))
    return math.hypot(a[0] + t * dx - x, a[1] + t * dy - y)


def material(p):
    """The sound of a wall sounds.json does not name: from its look."""
    return 'metal' if 'Metal' in p.get('material', '') else 'plastic'


def maps(spec, snd):
    """low, high: the letter of what a ball touches at each cell; ramp: what it rolls on above the playfield. Lists of rows."""
    tb = spec['table']
    cols, rows = int(math.ceil(tb['width'] / CELL)), int(math.ceil(tb['height'] / CELL))
    named = {n: k for k, v in snd.get('walls', {}).items() for n in v}
    rolls = {n: k for k, v in snd.get('roll', {}).items() for n in v}
    heard = {n for v in snd.get('hits', {}).values() for n in v}   # a post with its own event is not a wall for the tick
    low, high = [], []       # (edge start, edge end, letter)
    foot = []                # (quad or outline, letter)
    for p in spec['parts']:
        t = p['type']
        if t in ('wall', 'post') and not p.get('sling') and p['name'] not in heard:
            pts = [(float(a), float(b)) for a, b in _outline(p)]
            c = LETTER[named.get(p['name']) or material(p)]
            edges = [(a, b, c) for a, b in zip(pts, pts[1:] + pts[:1])]
            if float(p.get('height_bottom', 0)) < 35:
                low += edges
            if float(p.get('height', 50)) > SPLIT + 10:      # a 60 high wall does not reach a ball on a ramp, a 62+ one can
                high += edges
            if p['name'] in rolls:
                foot.append((pts, ROLL[rolls[p['name']]]))
        elif t == 'ramp':
            c = ROLL[rolls.get(p['name']) or material(p)]
            quads = _ramp_quads(p)
            foot += [(q, c) for q in quads]
            for l0, r0, r1, l1 in quads:                     # its side walls
                high += [(l0, l1, c), (r0, r1, c)]
    near = lambda edges, x, y: min(((_dist(a, b, x, y), c) for a, b, c in edges), default=(9e9, '.'))
    out = []
    for r in range(rows):
        y = (r + 0.5) * CELL
        rl = rh = rr = ''
        for k in range(cols):
            x = (k + 0.5) * CELL
            d, c = near(low, x, y); rl += c if d <= REACH else '.'
            d, c = near(high, x, y); rh += c if d <= REACH else '.'
            rr += next((c for poly, c in reversed(foot) if _inside(poly, x, y)), '.')
        out.append([rl, rh, rr])
    pl = next((p for p in spec['parts'] if p['type'] == 'plunger'), None)
    im = next((p for p in spec['parts'] if p.get('role') == 'impulse_plunger'), None)
    if pl and im:            # under the ball on the plunger: what pushes it there is the plunger, not a wall
        for r in range(rows):
            for k in range(cols):
                x, y = (k + 0.5) * CELL, (r + 0.5) * CELL
                if abs(x - pl['x']) <= CELL and im['y'] - 10 <= y <= pl['y'] + CELL:
                    out[r][0] = out[r][0][:k] + 'L' + out[r][0][k + 1:]
    return cols, rows, out


# ---- files ----
def write(spec, snd, out_dir):
    """sounds/<name>.<ext> + .json and collections/<name>.json. Returns the collections' names for table.json."""
    _check_names(spec, snd)
    st = snd['_set']
    copies = {}
    used = [kind for kind, _, _ in movers(spec, snd)]
    for k, s in st['sounds'].items():
        fam = next((m for m, ks in MOVES.items() if k in ks), None)
        if fam and fam not in used:
            continue                           # nothing here moves like that
        for f in s['files']:
            p = os.path.join(st['_dir'][k], f)
            if s.get('loop'):                  # VPX plays a loop once per sound (AudioPlayer.cpp PlaySoundInternal): one name per ball, or per motor
                for i in [i for i, m in enumerate(used) if m == fam] if fam else range(balls(spec)):
                    copies[f'{_tag(f)}_{k}_{i}'] = p
            else:
                copies[_tag(f)] = p
    os.makedirs(os.path.join(out_dir, 'sounds'), exist_ok=True)
    for name, f in sorted(copies.items()):
        shutil.copyfile(f, os.path.join(out_dir, 'sounds', name + os.path.splitext(f)[1].lower()))
        _save(os.path.join(out_dir, 'sounds', name + '.json'), {'$type': 'sound', 'import_path': os.path.basename(f), 'output_target': 'playfield',
                                                                'volume_offset': 0, 'left_right_offset': 0, 'rear_front_offset': 0})
    names = []
    for kind, members in snd.get('hits', {}).items():
        if members and kind in st['sounds']:
            names.append('BldSndC_' + kind)
            _save(os.path.join(out_dir, 'collections', names[-1] + '.json'),
                  {'$type': 'collection', 'parts': members, 'fire_events': True, 'stop_single_events': False, 'group_elements': False})
    return names


# ---- script ----
def _num(v):
    return '%g' % round(float(v), 4)


def _kind_vbs(snd, k):
    s = snd['_set']['sounds'].get(k)
    if not s:
        return '\tSet BldSnd_%s = BldSndNew(Array(), Array(), Array(), Array(), 0, 1, 0, False)' % k
    rate = [snd['_hz'][f] for f in s['files']]
    p = float(s.get('pitch', 1)); pf = float(s.get('pitch_full', p)); v = float(s.get('vary', 0))
    arr = lambda vals: 'Array(' + ', '.join(vals) + ')'
    names = ['"%s"' % (_tag(f) + ('_' + k + '_' if s.get('loop') else '')) for f in s['files']]
    return '\tSet BldSnd_%s = BldSndNew(%s, %s, %s, %s, %s, %s, %s, %s)' % (
        k, arr(names), arr([str(round(r * (p - 1))) for r in rate]), arr([str(round(r * (pf - 1))) for r in rate]),
        arr([str(round(r * v)) for r in rate]), _num(s['volume']), _num(s.get('full_at', 1)), _num(s.get('from', 0)), bool(s.get('per_part')))


def event_subs(spec, snd):
    """The collections' subs. A kind with full_at follows the hit and sounds at the ball; the others sound the same each time, at the part."""
    have, st, out, xy = _by_name(spec), snd['_set']['sounds'], [], []
    for kind, members in snd.get('hits', {}).items():
        if not members or kind not in st:
            continue
        for ev in sorted({event_of(have[n], kind) for n in members}):
            sub = 'Sub BldSndC_%s_%s(n)' % (kind, ev)
            if st[kind].get('by') == 'speed':
                out.append('%s : BldSndPass BldSnd_%s, ActiveBall : End Sub' % (sub, kind))
            elif 'full_at' in st[kind]:
                out.append('%s : BldSndHit BldSnd_%s, ActiveBall : End Sub' % (sub, kind))
            elif ev == 'Slingshot':          # a wall has no x and y: at the ball
                out.append('%s : BldSndSlingAt BldSnd_%s : End Sub' % (sub, kind))
            else:
                xy.append(kind)
                keep = {'bumper': ' : BldSndKeep ActiveBall, 2', 'drain': ' : BldSndGoes ActiveBall'}.get(kind, '')
                out.append('%s : If Not BldSndOff Then BldSndPlay BldSnd_%s, n, BldSndXY_%s(2 * n), BldSndXY_%s(2 * n + 1), 1%s' % (sub, kind, kind, kind, keep)
                           + ' : End Sub')
    # block form where a one-line If would swallow the rest of the line
    lines = []
    for l in out:
        m = re.match(r'(Sub \w+\(n\)) : If Not BldSndOff Then (.*?)( : BldSnd\w+ ActiveBall.*?)? : End Sub$', l)
        if m:
            lines += [m[1], '\tIf BldSndOff Then Exit Sub'] + (['\t' + m[3][3:]] if m[3] else []) + ['\t' + m[2], 'End Sub']
        else:
            lines.append(l)
    lines += ['Sub BldSndSlingAt(k)', '\tIf BldSndOff Then Exit Sub', '\tBldSndKeep ActiveBall, 2', '\tBldSndPlay k, 0, ActiveBall.X, ActiveBall.Y, 1', 'End Sub',
              'Sub BldSndGoes(b)   \' into a drain: that sound is enough, no "hole" as well', '\tDim i : i = BldSndSlot(b.ID)', '\tIf i >= 0 Then BldSndLeft(i) = True', 'End Sub']
    return lines, sorted(set(xy))


def _into(text, sub, call, where='sounds'):
    """Put a call in as the first statement of a sub that is already in the script, one-line or block form."""
    pat = re.compile(r'^(Sub %s\([^)\n]*\))([ \t]*)(:|\'[^\n]*|)' % re.escape(sub), re.M)
    if len(pat.findall(text)) != 1:
        raise SystemExit(f'{where}: Sub {sub} is not in the script exactly once')
    return pat.sub(lambda m: (m[1] + ' : ' + call + ' :') if m[3] == ':' else m[0] + '\n\t' + call, text)


def moves_data(spec, snd, pack):
    """The lines of BldSndData and the function that says where each moving part is now; and the coils whose clunk needs no drawn part."""
    data, look, coils = [], [], {}
    for i, (kind, n, w) in enumerate(movers(spec, snd)):
        x, y = place(spec, n, pack)
        k = ', '.join('BldSnd_' + a for a in MOVES[kind])
        if kind != 'clunk':
            drawn = 'stops' in w               # the library passes this motor's places in another order: the drawn part is the one that moves right
            look.append('\t\tCase %d : BldSndMoveAt = %s   \' %s' % (i, '%s.%s' % (n, w['axis']) if drawn else 'BldMechPos(%d)' % w['mech'], n))
            data.append('\tBldSndMotorAt %d, %s, %s, %s, %d, %d   \' %s' % (i, k, _num(x), _num(y), 6 if drawn else 12, round(snd['_hz'][snd['_set']['sounds'][MOVES[kind][0]]['files'][0]] * (0, .03, -.03, .015, -.015)[i % 5]), n))
        elif 'axis' in w:
            look.append('\t\tCase %d : BldSndMoveAt = %s.%s   \' %s' % (i, n, w['axis'], n))
            data.append('\tBldSndLidAt %d, %s, %s, %s, %s, %s   \' %s' % (i, k, _num(x), _num(y), _num(w['on']), _num(w['off']), n))
        else:                                  # a part of the spec: it is there at once, so the coil itself is the moment
            coils[str(w['coil'])] = {'on': 'clunk_on', 'off': 'clunk_off', 'at': n, 'label': n}
    say = ['Function BldSndMoveAt(i)   \' where a moving part is now', '\tSelect Case i'] + look + ['\tEnd Select', 'End Function'] if look else [
        'Function BldSndMoveAt(i) : End Function   \' nothing here moves by a motor']
    return data, say, coils


def script(spec, snd, text, pack=None):
    _check_names(spec, snd)
    mv_data, mv_say, mv_coils = moves_data(spec, snd, pack)
    snd = dict(snd, coils={**snd.get('coils', {}), **mv_coils})
    have, st = _by_name(spec), snd['_set']['sounds']
    cols, rows, grid = maps(spec, snd)
    ev_lines, xy = event_subs(spec, snd)
    data = ['Sub BldSndData   \' generated by gen_sounds.py: edit titles/<set>/sounds.json or the sound set, not these lines']
    data += [_kind_vbs(snd, k) for k in KINDS]
    data += ['\tSet BldSndLoop(1) = BldSnd_roll_playfield : Set BldSndLoop(2) = BldSnd_roll_ramp_plastic : Set BldSndLoop(3) = BldSnd_roll_ramp_metal']
    for kind in xy:
        pts = ', '.join('%s, %s' % (_num(have[n]['x']), _num(have[n]['y'])) for n in snd['hits'][kind])
        data.append('\tBldSndXY_%s = Array(%s)   \' %s' % (kind, pts, ' '.join(snd['hits'][kind])))
    pl = next((p for p in spec['parts'] if p['type'] == 'plunger'), None)
    im = next((p for p in spec['parts'] if p.get('role') == 'impulse_plunger'), None)
    q = im or pl
    data.append('\tBldSndPlX = %s : BldSndPlY = %s' % (_num(q['x']), _num(q['y'])) if q else '\tBldSndPlX = 0 : BldSndPlY = 0')
    data.append('\tDim no : Set no = BldSndNew(Array(), Array(), Array(), Array(), 0, 1, 0, False)')
    for n, c in sorted(snd.get('coils', {}).items(), key=lambda kv: int(kv[0])):
        p = have[c['at']]
        x, y = (p['x'], p['y']) if 'x' in p else [sum(a[i] for a in p['points']) / len(p['points']) for i in (0, 1)]
        data.append('\tBldSndAt %s, %s, %s, %s, %s   \' %s' % (n, _num(x), _num(y), 'BldSnd_' + c['on'] if c.get('on') else 'no',
                                                              'BldSnd_' + c['off'] if c.get('off') else 'no', c.get('label', c['at'])))
    data += mv_data
    data.append('\t\' the maps, a letter per %d units, row by row: M metal, P plastic, W wood, A apron, L plunger' % CELL)
    blank = '.' * cols
    data += ['\tBldSndMap %d, "%s", "%s", "%s"' % (r, *g) for r, g in enumerate(grid) if g != [blank] * 3]
    data.append('End Sub')
    data += mv_say + ev_lines
    with open(os.path.join(SKILL, 'templates', 'spike2-sounds.vbs'), encoding='utf-8') as f:
        tpl = f.read()
    dims = 'Dim ' + ', '.join('BldSnd_' + k for k in KINDS) + '\nDim ' + ', '.join(['BldSndPlX', 'BldSndPlY'] + ['BldSndXY_' + k for k in xy])
    dims += '\nConst BldSndSet = "%s"' % snd['set']
    for a, b in (('%SND_BALLS%', str(balls(spec))), ('%SND_CELL%', str(CELL)), ('%SND_ROWS%', str(rows)), ('%SND_COLS%', str(cols)), ('%SND_MOVES%', str(max(1, len(movers(spec, snd))))),
                 ('%SND_DIMS%', dims), ('%SND_DATA%', '\n'.join(data))):
        tpl = tpl.replace(a, b)

    # the calls. Every one goes into a sub that is there already, as its first line; where the sub is missing (no VPW physics), it is made
    extra = []
    for n in sorted(snd.get('coils', {}), key=int):
        m = re.search(r'^SolCallback\(%s\) = "(\w+)"' % n, text, re.M)
        if not m:
            raise SystemExit(f'sounds: the script has no SolCallback({n}): the table does nothing with that coil yet')
        text = _into(text, m[1], 'BldSndCoil %s, e' % n)
    for side, (sol, flip) in enumerate((('sLLFlipper', 'LeftFlipper'), ('sLRFlipper', 'RightFlipper'))):
        m = re.search(r'^SolCallback\(%s\) = "(\w+)"' % sol, text, re.M)
        text = _into(text, m[1], 'BldSndFlip %d, %s, e' % (side, flip))
        if re.search(r'^Sub %s_Collide\(' % flip, text, re.M):
            text = _into(text, flip + '_Collide', 'BldSndBat parm')
        else:
            extra.append('Sub %s_Collide(parm) : BldSndBat parm : End Sub' % flip)
    if re.search(r'^Sub OnBallBallCollision\(', text, re.M):
        text = _into(text, 'OnBallBallCollision', 'BldSndBallBall ball1, ball2, velocity')
    else:
        extra.append('Sub OnBallBallCollision(ball1, ball2, velocity) : BldSndBallBall ball1, ball2, velocity : End Sub')
    if re.search(r'^Sub Table1_OptionEvent\(', text, re.M):
        text = _into(text, 'Table1_OptionEvent', 'BldSndOptions')
    else:
        extra.append('Sub Table1_OptionEvent(ByVal eventId) : BldSndOptions : End Sub')
    if pl:
        text = _into(text, 'BldPlungerKey', 'BldSndPlunger down')
    # templates/spike2-native.vbs: Table1_Init (its last line: an error in the sounds cannot stop the start) and Table1_Paused
    m = re.search(r'^Sub Table1_Init\n.*?^End Sub', text, re.M | re.S)
    if not m or text.count('Sub Table1_Paused : Controller.Pause = 1 : End Sub') != 1:
        raise SystemExit('sounds: Table1_Init or Table1_Paused is not where templates/spike2-native.vbs has it')
    text = text[:m.end() - len('End Sub')] + "\tBldSndInit   ' mechanical sounds (templates/spike2-sounds.vbs)\nEnd Sub" + text[m.end():]
    text = text.replace('Sub Table1_Paused : Controller.Pause = 1 : End Sub', 'Sub Table1_Paused : Controller.Pause = 1 : BldSndQuiet : End Sub')
    end = "'#END GENERATED"
    if text.count(end) != 1:
        raise SystemExit("sounds: '#END GENERATED is not in the script exactly once")
    return text.replace(end, '\n'.join(extra + [tpl.rstrip('\n'), end]))


# ---- what has no sound ----
def coverage(spec, snd):
    """(part, what it does, its sound or None) for every part a ball can touch or that moves."""
    st = snd['_set']['sounds']
    ev, wall, roll, coil = {}, {}, {}, {}
    for k, v in snd.get('hits', {}).items():
        for n in v:
            ev.setdefault(n, []).append(k)
    for k, v in snd.get('walls', {}).items():
        wall.update({n: k for n in v})
    for k, v in snd.get('roll', {}).items():
        roll.update({n: k for n in v})
    for c, v in snd.get('coils', {}).items():
        coil.setdefault(v['at'], []).append('coil %s: %s' % (c, ' / '.join(x for x in (v.get('on'), v.get('off')) if x)))
    hole = {e['part'] for lk in spec.get('locks', []) for e in lk['entries']}   # the ball is gone there: the tick plays "hole"
    out = []
    for p in spec['parts']:
        t, n = p['type'], p['name']
        s = list(ev.get(n, [])) + coil.get(n, []) + (['hole'] if n in hole else [])
        if t in ('light', 'timer'):
            continue
        if t == 'flipper':
            s += ['flipper_up', 'flipper_down', 'flipper_hit']
        elif t == 'plunger':
            s += ['plunger_pull', 'plunger_release']
        elif t in ('wall', 'post') and not p.get('sling') and n not in ev:
            k = wall.get(n)
            s.append((k or material(p)) + ('' if k else ' (from its material: not in sounds.json)'))
            if n in roll:
                s.append('roll_ramp_' + roll[n])
        elif t == 'ramp':
            k = roll.get(n)
            s.append('roll_ramp_' + (k or material(p)) + ('' if k else ' (from its material: not in sounds.json)'))
        s = [k for k in s if k.split(' ')[0] in st or k.startswith('coil ') or ' (' in k]
        out.append((n, t, s))
    return out


def report(spec, snd):
    cov = coverage(spec, snd)
    none = snd.get('no_sound', {})
    st = snd['_set']['sounds']
    print('%d parts a ball can touch or that move, %d with a sound' % (len(cov), sum(bool(s) for _, _, s in cov)))
    for n, t, s in cov:
        print('  %-24s %-10s %s' % (n, t, ', '.join(s) or '--- ' + none.get(n, 'NO SOUND and no reason in sounds.json')))
    print('kinds the set plays with a stand-in: ' + ', '.join('%s (%s)' % (k, s['stand_in']) for k, s in st.items() if 'stand_in' in s))
    print('moves or is hit, but is no part or has no recording: ')
    for n, why in none.items():
        if n not in {c[0] for c in cov}:
            print('  %-24s %s' % (n, why))
    bare = [n for n, _, s in cov if not s and n not in none]
    mv = movers(spec, snd)
    print('moves by a motor or a coil:')
    for kind, n, w in mv:
        print('  %-24s %-10s %s' % (n, 'coil %d' % w['coil'] if 'coil' in w else 'motor %d' % w['mech'], kind))
    for m in spec.get('motors', []):
        if not any(w.get('mech') == m['mech'] for _, _, w in mv) and not any('(mech %d)' % m['mech'] in n for n in none):
            bare.append('motor %d (%s)' % (m['mech'], m.get('label', '')))
    guess = [n for n, _, s in cov if any('not in sounds.json' in x for x in s)]
    print('no sound and no reason: %s' % (', '.join(bare) or 'none'))
    print('sound guessed from the material: %s' % (', '.join(guess) or 'none'))
    return bare + guess


def spec_parts(title_dir):
    """The spec with the parts gen_table.py builds from it (rings; not the lights, which make no sound)."""
    import gen_table
    spec = _load(os.path.join(title_dir, 'spec.json'))
    spec['parts'] = gen_table.expand_parts(spec['parts'])
    return spec


def patch(title_dir, pack, out):
    """A copy of a built pack with the sounds in it, for a try without changing gen_table.py."""
    import gen_table
    if os.path.exists(out) and os.listdir(out):
        raise SystemExit(f'{out} is not empty: use a new folder')
    spec, snd = spec_parts(title_dir), load(title_dir)
    shutil.copytree(pack, out, dirs_exist_ok=True)
    tpl = os.path.join(REPO, 'src', 'assets', 'exampleTable.vpz')
    t = _load(os.path.join(out, 'table.json'))
    for p in parts(snd):
        _save(os.path.join(out, 'parts', p['name'] + '.json'), gen_table.make_part(tpl, p))
        t['parts'].append(p['name'])
    t['collections'] = t.get('collections', []) + write(spec, snd, out)
    _save(os.path.join(out, 'table.json'), t)
    sp = os.path.join(out, 'script.vbs')
    with open(sp, encoding='utf-8', newline='') as f:
        text = f.read().replace('\r\n', '\n')
    text = script(spec, snd, text, out)
    bad = gen_table.check_callbacks(text)
    if bad:
        raise SystemExit('callback argument mismatch:\n  ' + '\n  '.join(bad))
    with open(sp, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(text)
    print('pack with sounds:', out)


if __name__ == '__main__':
    sys.path.insert(0, HERE)
    if len(sys.argv) == 3 and sys.argv[1] == '--coverage':
        sys.exit(1 if report(spec_parts(sys.argv[2]), load(sys.argv[2])) else 0)
    elif len(sys.argv) == 5 and sys.argv[1] == '--patch':
        patch(*sys.argv[2:])
    else:
        raise SystemExit(__doc__)
